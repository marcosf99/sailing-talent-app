-- Talla opcional de cada registro fechado; las mediciones previas quedan con NULL.
-- Ejecutar antes de desplegar el formulario actualizado. Supabase y Cloud SQL.
BEGIN;

ALTER TABLE public.registro_antropometrico
    ADD COLUMN IF NOT EXISTS talla_camiseta VARCHAR(20)
    CONSTRAINT chk_talla_camiseta CHECK (talla_camiseta IS NULL OR length(trim(talla_camiseta)) > 0);

COMMIT;
