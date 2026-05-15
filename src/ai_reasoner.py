import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

def analyze_and_filter_tickets(new_ticket: dict, historical_tickets: list[dict]) -> dict:
    """
    Usa el LLM para analizar y filtrar tickets basándose en componentes y tipo de incidencia.
    Retorna un JSON estructurado con los tickets ponderados y una justificación.
    """
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY no configurada.")
        
    model = genai.GenerativeModel(
        model_name="gemini-2.5-flash",
        generation_config={"response_mime_type": "application/json"}
    )
    
    # Reducimos los datos enviados al LLM para optimizar el tiempo de procesamiento
    cleaned_historical = []
    for t in historical_tickets:
        cleaned_historical.append({
            "id_jira": t.get("id_jira"),
            "titulo": t.get("titulo"),
            "tipo_incidencia": t.get("tipo_incidencia"),
            "componentes": t.get("componentes"),
            "story_points": t.get("story_points"),
            "estimacion_ia": t.get("estimacion_ia"),
            "feedback_estimacion_ia": t.get("feedback_estimacion_ia"),
            "descripcion_limpia": str(t.get("descripcion_limpia", ""))[:300] + "..." if t.get("descripcion_limpia") else ""
        })
    
    prompt = f"""
    Eres EstimadorIA, un experto en estimaciones. 
    Tu objetivo es analizar un ticket de Jira NUEVO y compararlo con tickets HISTÓRICOS.
    Debes filtrar los históricos y asignar un peso a cada uno para una simulación de Monte Carlo.
    
    Ticket NUEVO:
    - ID: {new_ticket.get('id_jira')}
    - Título: {new_ticket.get('titulo')}
    - Descripción: {new_ticket.get('descripcion_limpia')}
    - Tipo: {new_ticket.get('tipo_incidencia')}
    - Componentes: {new_ticket.get('componentes')}
    
    Tickets HISTÓRICOS (candidatos recuperados por similitud semántica):
    {json.dumps(cleaned_historical, ensure_ascii=False, indent=2)}
    
    REGLAS ESTRICTAS DE PONDERACIÓN:
    1. Un ticket con el MISMO 'tipo_incidencia' (ej. Historia vs Historia) y el MISMO 'componentes' (ej. Backend API) debe tener un "peso" alto (ej. 1.0 a 2.0).
    2. Un ticket con diferente 'tipo_incidencia' o 'componentes' debe ser penalizado con un "peso" bajo (ej. 0.1 a 0.5) o directamente ignorado (peso 0).
    3. Analiza la 'descripcion_limpia' para validar si la complejidad técnica es genuinamente comparable.
    4. Selecciona un subconjunto de los mejores tickets (los que tienen peso > 0).
    5. APRENDIZAJE CONTINUO: Observa las columnas 'estimacion_ia' y 'feedback_estimacion_ia' en los tickets históricos. Si un ticket tiene feedback humano indicando un error pasado de estimación, asimila esa lección y utilízala para ajustar tu ponderación y razonamiento en el ticket actual.
    
    Devuelve estrictamente un JSON con esta estructura:
    {{
      "justificacion": "Usa FORMATO MARKDOWN ESTRICTO con saltos de línea (\\n\\n). PROHIBIDO usar comillas dobles (\"). El formato OBLIGATORIO es exactamente de 3 bloques principales:\\n\\n- **Similitud:** [Explicación general de similitud]\\n- **Actividades similares:**\\n  * [ID] - [Título]\\n  * [ID] - [Título]\\n- **Lecciones aprendidas:** [Resumen consolidado de todas las lecciones aprendidas. Haz un solo párrafo resumen general, NO repitas por cada card].",
      "tickets_ponderados": [
        {{
          "id_jira": "ID_DEL_TICKET",
          "story_points": 5,
          "peso": 1.5,
          "razon": "Breve razón del peso asignado"
        }}
      ]
    }}
    """
    
    response = model.generate_content(prompt)
    
    try:
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        result_json = json.loads(text, strict=False)
        if isinstance(result_json, list):
            result_json = {
                "justificacion": "EstimadorIA devolvió una lista en lugar de un objeto estructurado.",
                "tickets_ponderados": result_json
            }
        return result_json
    except json.JSONDecodeError as e:
        raise Exception(f"El LLM no devolvió un JSON válido ({str(e)}): {response.text}")
