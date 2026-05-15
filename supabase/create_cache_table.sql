-- Crea la tabla para almacenar la caché de estimaciones
CREATE TABLE public.estimaciones_cache (
    id_jira TEXT PRIMARY KEY,
    ticket_hash TEXT NOT NULL,
    p50 NUMERIC NOT NULL,
    p85 NUMERIC NOT NULL,
    confianza TEXT NOT NULL,
    justificacion TEXT NOT NULL,
    tickets_ponderados JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Políticas de RLS (Row Level Security) - Opcional pero recomendado si habilitas RLS
ALTER TABLE public.estimaciones_cache ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Permitir lectura publica a cache"
ON public.estimaciones_cache
FOR SELECT
USING (true);

CREATE POLICY "Permitir insercion/actualizacion publica a cache"
ON public.estimaciones_cache
FOR ALL
USING (true)
WITH CHECK (true);
