-- Habilitar pgvector si no existe
CREATE EXTENSION IF NOT EXISTS vector;

-- Agregar columna embedding a la tabla historico_estimaciones si no existe
-- Asumiendo una dimensión de 768 para embeddings de Google (Gemini) u OpenAI (text-embedding-3-small a veces usa 1536)
-- Cambiar el tamaño según el modelo de embeddings a usar. Aquí usaremos 768 por defecto para Google Vertex/Gemini
ALTER TABLE public.historico_estimaciones 
ADD COLUMN IF NOT EXISTS embedding vector(768);

-- Crear función RPC para buscar tickets similares
CREATE OR REPLACE FUNCTION match_historico_estimaciones (
  query_embedding vector(768),
  match_threshold float,
  match_count int
)
RETURNS TABLE (
  id_jira text,
  titulo text,
  descripcion_limpia text,
  story_points numeric,
  tipo_incidencia text,
  prioridad text,
  componentes text,
  fecha_finalizacion timestamptz,
  similarity float
)
LANGUAGE sql STABLE
AS $$
  SELECT
    id_jira,
    titulo,
    descripcion_limpia,
    story_points,
    tipo_incidencia,
    prioridad,
    componentes,
    fecha_finalizacion,
    1 - (historico_estimaciones.embedding <=> query_embedding) AS similarity
  FROM public.historico_estimaciones
  WHERE 1 - (historico_estimaciones.embedding <=> query_embedding) > match_threshold
  ORDER BY similarity DESC
  LIMIT match_count;
$$;
