-- Procedencia de los nacimientos del conjunto de pruebas.
-- No asigna fechas por sí misma. Una edición posterior de la fecha elimina
-- automáticamente la marca; el generador la aplica al terminar su transacción.
BEGIN;
ALTER TABLE public.deportista ADD COLUMN IF NOT EXISTS fecha_nacimiento_simulada
    BOOLEAN NOT NULL DEFAULT FALSE;
COMMENT ON COLUMN public.deportista.fecha_nacimiento_simulada IS
    'TRUE: fecha ficticia para ensayos; no es una fecha verificada ni estimación de la edad real.';
CREATE OR REPLACE FUNCTION public.desmarcar_nacimiento_simulado()
RETURNS TRIGGER LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
    IF NEW.fecha_nacimiento IS DISTINCT FROM OLD.fecha_nacimiento THEN
        NEW.fecha_nacimiento_simulada := FALSE;
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.desmarcar_nacimiento_simulado() FROM PUBLIC;
DROP TRIGGER IF EXISTS trg_desmarcar_nacimiento_simulado ON public.deportista;
CREATE TRIGGER trg_desmarcar_nacimiento_simulado
    BEFORE UPDATE OF fecha_nacimiento ON public.deportista
    FOR EACH ROW EXECUTE FUNCTION public.desmarcar_nacimiento_simulado();
COMMIT;
