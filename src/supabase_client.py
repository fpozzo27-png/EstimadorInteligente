import os
import hashlib
from supabase import create_client, Client
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

def get_supabase_client() -> Client:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("Credenciales de Supabase no configuradas.")
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def generate_embedding(text: str) -> list[float]:
    """Genera embeddings usando Google Generative AI (Gemini)"""
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY no configurada.")

    texto_limpio = text[:10000] if text else "Sin descripción"

    result = genai.embed_content(
        model="models/gemini-embedding-2",
        content=texto_limpio,
        task_type="retrieval_query",
        output_dimensionality=768
    )
    return result['embedding']

def search_similar_tickets(texto_busqueda: str, limit: int = 25) -> list[dict]:
    """Busca los tickets más similares en Supabase usando la función RPC vectorial."""
    embedding = generate_embedding(texto_busqueda)
    supabase = get_supabase_client()
    response = supabase.rpc(
        "match_historico_estimaciones",
        {
            "query_embedding": embedding,
            "match_threshold": 0.5,
            "match_count": limit
        }
    ).execute()
    return response.data

# ─────────────────────────────────────────────────────────────────────────────
# Caché de estimaciones
# Lógica: lookup SOLO por id_jira.
# - Si existe  → devolver datos guardados (sin recalcular nada)
# - Si no existe → el caller hace INSERT con save_estimation_to_cache()
# - Si force    → el caller hace UPDATE con update_estimation_in_cache()
# ─────────────────────────────────────────────────────────────────────────────

def get_cached_estimation(id_jira: str) -> dict | None:
    """
    Busca una estimación guardada por id_jira.
    Devuelve el dict completo si existe, None si no.
    """
    supabase = get_supabase_client()
    response = (
        supabase.table("estimaciones_cache")
        .select("*")
        .eq("id_jira", id_jira)
        .limit(1)
        .execute()
    )
    if response.data:
        return response.data[0]
    return None

def save_estimation_to_cache(id_jira: str, simulation_result: dict, ai_result: dict):
    """
    INSERT — Guarda una nueva estimación en caché.
    Llamar solo cuando id_jira NO existe todavía en la tabla.
    """
    supabase = get_supabase_client()
    cache_data = {
        "id_jira":            id_jira,
        "p50":                simulation_result.get("p50", 0),
        "p85":                simulation_result.get("p85", 0),
        "justificacion":      ai_result.get("justificacion", ""),
        "tickets_ponderados": ai_result.get("tickets_ponderados", [])
    }
    supabase.table("estimaciones_cache").insert(cache_data).execute()

def update_estimation_in_cache(id_jira: str, simulation_result: dict, ai_result: dict):
    """
    UPDATE — Reemplaza una estimación existente en caché.
    Llamar cuando el usuario activa 'Forzar re-estimación'.
    """
    supabase = get_supabase_client()
    cache_data = {
        "p50":                simulation_result.get("p50", 0),
        "p85":                simulation_result.get("p85", 0),
        "justificacion":      ai_result.get("justificacion", ""),
        "tickets_ponderados": ai_result.get("tickets_ponderados", [])
    }
    supabase.table("estimaciones_cache").update(cache_data).eq("id_jira", id_jira).execute()
