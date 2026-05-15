-- 1. Agregar las nuevas columnas a la tabla
ALTER TABLE public.historico_estimaciones 
ADD COLUMN IF NOT EXISTS estimacion_ia numeric,
ADD COLUMN IF NOT EXISTS feedback_estimacion_ia text;

-- 2. Actualizar la función RPC para que devuelva estas nuevas columnas a la aplicación
-- IMPORTANTE: PostgreSQL requiere eliminar la función primero si cambiamos las columnas de retorno (RETURNS TABLE)
DROP FUNCTION IF EXISTS match_historico_estimaciones(vector(768), float, int);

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
  estimacion_ia numeric,               -- Nueva columna
  feedback_estimacion_ia text,         -- Nueva columna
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
    estimacion_ia,                     -- Nueva columna
    feedback_estimacion_ia,            -- Nueva columna
    1 - (historico_estimaciones.embedding <=> query_embedding) AS similarity
  FROM public.historico_estimaciones
  WHERE 1 - (historico_estimaciones.embedding <=> query_embedding) > match_threshold
  ORDER BY similarity DESC
  LIMIT match_count;
$$;
