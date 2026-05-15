import streamlit as st
import streamlit.components.v1 as components
import os
import re
from dotenv import load_dotenv
from src.jira_client import get_jira_issue
from src.supabase_client import search_similar_tickets, get_cached_estimation, save_estimation_to_cache, update_estimation_in_cache
from src.ai_reasoner import analyze_and_filter_tickets
from src.monte_carlo import run_weighted_monte_carlo, calculate_confidence

load_dotenv()
JIRA_SERVER_URL = os.getenv("JIRA_SERVER_URL", "").rstrip("/")

st.set_page_config(page_title="Estimador Inteligente", page_icon="🤖", layout="wide")

# ── Session state ─────────────────────────────────────────────────────────────
for key in ["has_results", "new_ticket", "ai_result", "simulation_result", "jira_url"]:
    if key not in st.session_state:
        st.session_state[key] = None
st.session_state.setdefault("has_results", False)
st.session_state.setdefault("pipeline_log", [])  # pasos ejecutados en la última estimación

app_state = "results" if st.session_state.has_results else "idle"

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .block-container { padding-top: 2rem !important; padding-bottom: 0rem !important; }
    div[data-testid="stVerticalBlock"] > div[data-testid="stHorizontalBlock"]:first-of-type > div[data-testid="column"]:nth-of-type(1) {
        border-right: 1px solid rgba(128, 128, 128, 0.3);
        padding-right: 2rem;
    }
</style>
""", unsafe_allow_html=True)

# ── Hidden state signal (read by the animation JS) ───────────────────────────
st.markdown(
    f'<div id="estimador-state" data-state="{app_state}" style="display:none;"></div>',
    unsafe_allow_html=True,
)

# ── Layout ────────────────────────────────────────────────────────────────────
if st.session_state.has_results:
    dash_left, dash_right = st.columns([0.3, 0.7], gap="large")
else:
    # Native Streamlit centering for the idle state
    _, dash_left, _ = st.columns([1, 2, 1], gap="large")

with dash_left:
    st.markdown("<p style='text-align: center; color: #10b981; font-size: 0.75em; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase; margin-bottom: 0;'>Powered by IA · Monte Carlo · Supabase</p>", unsafe_allow_html=True)
    st.markdown("<h1 style='text-align: center; margin-bottom: 0; margin-top: 0;'>Estimador Inteligente</h1>", unsafe_allow_html=True)
    st.markdown("---")
    st.markdown("<p style='text-align: center; font-size: 0.9em; margin-bottom: 0;'>Ingrese ID o Link de Jira (ej. PROJ-123)</p>", unsafe_allow_html=True)
    issue_input = st.text_input("jira_id", placeholder="https://tu-dominio.atlassian.net/browse/PROJ-123", label_visibility="collapsed")
    force_recalculation = st.toggle("Forzar re-estimación (Ignorar Caché)", value=False)
    submit_btn = st.button("🔍 Analizar y Estimar", type="primary", use_container_width=True)
    left_placeholder = st.container()

    # ── Idle Diagram (shown before rerun) ────────────────────────────────────
    if not st.session_state.has_results:
        st.image("assets/diagram.png", use_column_width=True)
        st.markdown("""
<div style="padding: 1rem 0.5rem 0 0.5rem; display: flex; flex-direction: column; gap: 0.8rem; text-align: center;">
  <p style="margin: 0; font-size: 14px; color: #6b7280; line-height: 1.6; letter-spacing: 0.3px;">
    <span style="color: #9ca3af; font-weight: bold;">*</span>
    Si quieres ver una estimación que ya hayas hecho, vuelve a ingresar el link y la caché la mostrará enseguida.
  </p>
  <p style="margin: 0; font-size: 14px; color: #6b7280; line-height: 1.6; letter-spacing: 0.3px;">
    <span style="color: #9ca3af; font-weight: bold;">**</span>
    Si quieres darle una segunda oportunidad al estimador, activa el switch <i>"Forzar re-estimación (Ignorar caché)"</i>.
  </p>
</div>
""", unsafe_allow_html=True)

    # ── Results (shown after rerun) ───────────────────────────────────────────
    if st.session_state.has_results:
        new_ticket        = st.session_state.new_ticket
        simulation_result = st.session_state.simulation_result
        ai_result         = st.session_state.ai_result
        jira_url = st.session_state.jira_url or ""
        id_link  = (
            f"<a href='{jira_url}' target='_blank' "
            f"style='color:#10b981;text-decoration:none;font-weight:bold;'>"
            f"[{new_ticket['id_jira']}]</a>"
        ) if jira_url else f"<b>[{new_ticket['id_jira']}]</b>"
        
        st.markdown(f"""
        <div style='text-align: center; margin: 1.5rem 0 1rem 0; color: #f3f4f6;'>
            <div style='font-size: 1.05em; font-weight: 500; margin-bottom: 4px;'>
                <span style='color: #9ca3af;'>Ticket analizado:</span> {id_link} {new_ticket['titulo']}
            </div>
            <div style='color: #6b7280; font-size: 0.85em;'>
                Tipo de actividad: {new_ticket['tipo_incidencia']} | Componentes: {new_ticket['componentes']}
            </div>
        </div>
        """, unsafe_allow_html=True)


        if "error" in simulation_result:
            st.error(simulation_result["error"])
        else:
            confianza = calculate_confidence(simulation_result['num_referencias_usadas'])
            veredicto_html = f"""
            <div style='
                background: linear-gradient(145deg, #111827 0%, #064e3b 100%);
                border: 1px solid #10b981;
                border-radius: 12px;
                padding: 1.5rem;
                margin-bottom: 1rem;
                box-shadow: 0 4px 6px rgba(16, 185, 129, 0.1);
            '>
                <h3 style='text-align: center; margin-top: 0; margin-bottom: 1.5rem; color: #f9fafb;'>Veredicto Probabilístico</h3>
                <div style='display: flex; justify-content: space-around; align-items: center;'>
                    <div style='text-align:center;'>
                        <p style='font-size:1.15em;font-weight:600;color:#9ca3af;margin-bottom:0.2rem;text-transform:uppercase;'>P50</p>
                        <h2 style='margin-top:0; margin-bottom:0; color:#f9fafb;'>{simulation_result['p50']} Días</h2>
                    </div>
                    <div style='text-align:center;'>
                        <p style='font-size:1.15em;font-weight:600;color:#9ca3af;margin-bottom:0.2rem;text-transform:uppercase;'>P85</p>
                        <h2 style='margin-top:0; margin-bottom:0; color:#f9fafb;'>{simulation_result['p85']} Días</h2>
                    </div>
                    <div style='text-align:center;'>
                        <p style='font-size:1.15em;font-weight:600;color:#9ca3af;margin-bottom:0.2rem;text-transform:uppercase;'>Confianza</p>
                        <h2 style='margin-top:0; margin-bottom:0; color:#f9fafb;'>{confianza}</h2>
                    </div>
                </div>
            </div>
            """
            st.markdown(veredicto_html, unsafe_allow_html=True)



        # ── Pipeline log persistente ─────────────────────────────────────────
        if st.session_state.pipeline_log:
            steps = st.session_state.pipeline_log
            rows_html = "".join(
                f"<div style='display:flex;align-items:center;gap:0.5rem;padding:0.3rem 0;border-bottom:1px solid #1f2937;'>"
                f"<span style='color:#10b981;font-size:0.85em;flex-shrink:0;'>✓</span>"
                f"<span style='font-size:0.82em;color:#9ca3af;'>{s}</span>"
                f"</div>"
                for s in steps
            )
            st.markdown(
                f"""
<div style='
  margin-top:1rem;
  background:#111827;
  border:1px solid #1f2937;
  border-radius:10px;
  padding:0.75rem 1rem;
  font-family:monospace;
'>
  <p style='margin:0 0 0.5rem 0;font-size:0.7em;font-weight:700;color:#4b5563;
     text-transform:uppercase;letter-spacing:0.1em;'>Pipeline ejecutado</p>
  {rows_html}
</div>""",
                unsafe_allow_html=True
            )

# ── Right panel ───────────────────────────────────────────────────────────────
if st.session_state.has_results:
    with dash_right:
        st.markdown("### Justificación de la estimación")
        justificacion = st.session_state.ai_result.get("justificacion", "Sin justificación provista.")
        
        if JIRA_SERVER_URL:
            # Encuentra IDs de Jira (ej. PCF-123, PCF 123, [PCF-123])
            # Y los convierte en enlaces Markdown, evitando los que ya son enlaces
            justificacion = re.sub(
                r'(?<![a-zA-Z0-9])\[?([A-Z]+)[-\s](\d+)\]?(?!\()',
                rf'[\1-\2]({JIRA_SERVER_URL}/browse/\1-\2)',
                justificacion
            )
            
        with st.container(height=750, border=True):
            st.markdown(justificacion)

# ── Submit handler ────────────────────────────────────────────────────────────
# Reglas de negocio:
#   1. Extraer datos del ticket de Jira
#   2. Buscar en estimaciones_cache por id_jira
#   3. Si existe y NO force → cargar desde caché (sin recalcular)
#   4. Si NO existe         → calcular + INSERT en caché
#   5. Si force toggle ON   → calcular + UPDATE en caché
if submit_btn:
    if not issue_input:
        left_placeholder.warning("Por favor, ingrese un ID o Link de Jira.")
    else:
        try:
            with left_placeholder:
                with st.status("🧠 Procesando estimación...", expanded=True) as status:

                    log = []  # acumula pasos para persistir en session_state

                    # Paso 1: Datos de Jira
                    st.write("Extrayendo datos de Jira...")
                    new_ticket = get_jira_issue(issue_input)
                    jira_url = f"{JIRA_SERVER_URL}/browse/{new_ticket['id_jira']}" if JIRA_SERVER_URL else ""
                    id_link = f"<a href='{jira_url}' target='_blank' style='color:#10b981;text-decoration:none;'>{new_ticket['id_jira']}</a>" if jira_url else new_ticket['id_jira']
                    log.append(f"Datos extraídos de Jira: {id_link}")

                    # Paso 2: Buscar en caché
                    st.write("Buscando en caché...")
                    cached_data = get_cached_estimation(new_ticket['id_jira'])

                    # Paso 3: Caché encontrada y no se fuerza recálculo → solo mostrar
                    if cached_data and not force_recalculation:
                        st.write("⚡ Estimación encontrada en caché, cargando...")
                        log.append("⚡ Caché HIT — se cargó la estimación guardada (sin recalcular)")
                        ai_result = {
                            "justificacion":     cached_data.get("justificacion", ""),
                            "tickets_ponderados": cached_data.get("tickets_ponderados", [])
                        }
                        simulation_result = {
                            "p50": float(cached_data.get("p50", 0)),
                            "p85": float(cached_data.get("p85", 0)),
                            "num_referencias_usadas": len(ai_result["tickets_ponderados"])
                        }
                        status.update(label="Estimación cargada desde caché ⚡", state="complete", expanded=False)

                    # Pasos 4 y 5: No existe o se fuerza → calcular
                    else:
                        log.append("Caché MISS — no había estimación guardada" if not cached_data else "🔄 Forzar re-estimación activado")

                        st.write("Buscando tickets históricos similares...")
                        historical_tickets = search_similar_tickets(new_ticket['descripcion_limpia'], limit=10)

                        if not historical_tickets:
                            status.update(label="No se encontraron tickets históricos similares.", state="error")
                            st.stop()

                        log.append(f"Vector search: {len(historical_tickets)} tickets similares encontrados")

                        st.write("Analizando similitud técnica con EstimadorIA...")
                        ai_result = analyze_and_filter_tickets(new_ticket, historical_tickets)
                        log.append(f"IA: {len(ai_result.get('tickets_ponderados', []))} tickets ponderados")

                        st.write("Ejecutando Simulación de Monte Carlo (10,000 iteraciones)...")
                        simulation_result = run_weighted_monte_carlo(ai_result.get("tickets_ponderados", []))
                        log.append("Monte Carlo: 10,000 iteraciones ejecutadas")

                        if force_recalculation and cached_data:
                            # Paso 5: UPDATE — ya existía, se fuerza re-estimación
                            st.write("Actualizando estimación en caché...")
                            update_estimation_in_cache(new_ticket['id_jira'], simulation_result, ai_result)
                            log.append("Caché actualizada (UPDATE)")
                        else:
                            # Paso 4: INSERT — primera vez que se estima este ticket
                            st.write("Guardando nueva estimación en caché...")
                            save_estimation_to_cache(new_ticket['id_jira'], simulation_result, ai_result)
                            log.append("Nueva estimación guardada en caché (INSERT)")

                        status.update(label="Estimación completada", state="complete", expanded=False)

            # Guardar en session_state y rerun para render limpio
            st.session_state.has_results      = True
            st.session_state.new_ticket        = new_ticket
            st.session_state.ai_result         = ai_result
            st.session_state.simulation_result = simulation_result
            st.session_state.pipeline_log      = log
            st.session_state.jira_url          = jira_url
            st.rerun()

        except Exception as e:
            left_placeholder.error(f"Se produjo un error: {str(e)}")

# ── Animation controller (always rendered last) ───────────────────────────────
# Uses window.parent to reach the Streamlit DOM from inside the iframe.
# In idle state: calculates padding-top to vertically center the left column content.
# On button click: immediately starts the CSS transition UP before Streamlit rerenders.
# In results state: resets padding-top to 2rem (Streamlit default).
components.html(f"""
<script>
(function() {{
  var STATE = "{app_state}";
  var TRANSITION = "padding-top 0.45s cubic-bezier(0.4, 0, 0.2, 1)";
  var CONTENT_HEIGHT = 230; // approx px of title+input+toggle+button

  function getLeftCol(doc) {{
    var btns = doc.querySelectorAll('button[kind="primary"]');
    if (btns.length > 0) {{
      return btns[0].closest('[data-testid="column"]');
    }}
    return null;
  }}

  function applyIdle(col, win) {{
    var vh = win.innerHeight;
    var pt = Math.max(0, Math.floor(vh * 0.02)); // Minimal padding to keep it high
    col.style.transition = TRANSITION;
    col.style.paddingTop  = pt + "px";
  }}

  function applyResults(col) {{
    col.style.transition = TRANSITION;
    col.style.paddingTop  = "2rem";
  }}

  function bindClick(col) {{
    var btn = col.querySelector('button[kind="primary"]');
    if (btn && !btn.dataset.animBound) {{
      btn.dataset.animBound = "1";
      btn.addEventListener("click", function() {{
        col.style.transition = TRANSITION;
        col.style.paddingTop  = "2rem";
      }});
    }}
  }}

  function setup() {{
    var win = window.parent;
    var doc = win.document;
    var col = getLeftCol(doc);
    if (!col) {{ win.requestAnimationFrame(setup); return; }}

    if (STATE === "idle") {{
      applyIdle(col, win);
      bindClick(col);
    }} else {{
      applyResults(col);
    }}
  }}

  setTimeout(setup, 60);
}})();
</script>
""", height=0)
