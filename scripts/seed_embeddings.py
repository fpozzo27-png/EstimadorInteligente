import os
import time
import sys

# Agregar el directorio raíz al path para poder importar desde src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.supabase_client import get_supabase_client, generate_embedding
from dotenv import load_dotenv

load_dotenv()

def main():
    print("Iniciando proceso de generación de embeddings...")
    supabase = get_supabase_client()
    
    try:
        # Obtenemos los tickets donde la columna 'embedding' es nula
        response = supabase.table("historico_estimaciones").select("id_jira, descripcion_limpia").is_("embedding", "null").execute()
        tickets = response.data
    except Exception as e:
        print(f"Error al conectar o consultar Supabase: {e}")
        return

    if not tickets:
        print("No se encontraron tickets sin embedding. ¡Todo está actualizado!")
        return
        
    print(f"Se encontraron {len(tickets)} tickets históricos para procesar.\n")
    
    procesados = 0
    errores = 0
    
    for ticket in tickets:
        id_jira = ticket.get("id_jira")
        descripcion = ticket.get("descripcion_limpia", "")
        
        if not descripcion:
            print(f"[{id_jira}] [OMITIDO] No tiene descripción limpia.")
            continue
            
        print(f"[{id_jira}] Generando embedding...", end=" ", flush=True)
        
        try:
            # Generamos el vector usando Gemini (reutilizando el cliente)
            embedding = generate_embedding(descripcion)
            
            # Actualizamos el registro en la base de datos
            supabase.table("historico_estimaciones").update({"embedding": embedding}).eq("id_jira", id_jira).execute()
            
            procesados += 1
            print("[OK]")
            
            # Pausa de 1 segundo para evitar saturar la API de Gemini (Rate Limits)
            time.sleep(1)
            
        except Exception as e:
            errores += 1
            print(f"[ERROR] Error: {str(e)}")
            
    print("\n--- Resumen de Operación ---")
    print(f"Total a procesar: {len(tickets)}")
    print(f"Actualizados exitosamente: {procesados}")
    print(f"Errores: {errores}")

if __name__ == "__main__":
    main()
