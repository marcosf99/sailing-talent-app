-- Migración sin borrados. Conserva IDs y referencias de federaciones y clubes.
BEGIN;
SET LOCAL search_path TO public, pg_catalog;
SET LOCAL lock_timeout = '10s';

DO $$
BEGIN
    IF to_regclass('public.federacion') IS NULL THEN
        ALTER TABLE public.federacion_autonomica RENAME TO federacion;
    ELSIF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                  WHERE n.nspname='public' AND c.relname='federacion_autonomica' AND c.relkind='r') THEN
        RAISE EXCEPTION 'Existen dos tablas de federaciones; revisar antes de migrar';
    END IF;
END $$;

ALTER TABLE public.federacion ADD COLUMN IF NOT EXISTS siglas VARCHAR(20);
ALTER TABLE public.federacion ADD COLUMN IF NOT EXISTS ambito VARCHAR(20) NOT NULL DEFAULT 'Autonomico';
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='public.federacion'::regclass AND conname='chk_federacion_ambito') THEN
        ALTER TABLE public.federacion ADD CONSTRAINT chk_federacion_ambito CHECK (ambito IN ('Autonomico','Nacional'));
    END IF;
END $$;

-- Compatibilidad con la aplicación anterior durante el despliegue.
-- security_invoker impide que la vista eluda los permisos/RLS de la tabla.
CREATE OR REPLACE VIEW public.federacion_autonomica WITH (security_invoker = true) AS
SELECT id_federacion,nombre,comunidad_autonoma,director_tecnico,direccion,telefono,correo_electronico
FROM public.federacion;

CREATE TABLE IF NOT EXISTS public.programa_tecnificacion (
    programa_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL CHECK (BTRIM(nombre) <> ''),
    federacion_id INTEGER NOT NULL REFERENCES public.federacion(id_federacion) ON UPDATE CASCADE ON DELETE RESTRICT,
    clase_id INTEGER NOT NULL REFERENCES public.clase(id_clase) ON UPDATE CASCADE ON DELETE RESTRICT,
    tecnico_id VARCHAR(20) NOT NULL REFERENCES public.tecnico(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    nivel VARCHAR(100) NOT NULL CHECK (BTRIM(nivel) <> ''),
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE,
    descripcion TEXT,
    CONSTRAINT chk_programa_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio)
);
CREATE INDEX IF NOT EXISTS idx_programa_federacion ON public.programa_tecnificacion(federacion_id);
CREATE INDEX IF NOT EXISTS idx_programa_clase ON public.programa_tecnificacion(clase_id);
CREATE INDEX IF NOT EXISTS idx_programa_tecnico ON public.programa_tecnificacion(tecnico_id);
ALTER TABLE public.programa_tecnificacion ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.pertenencia_programa (
    pertenencia_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    programa_id INTEGER NOT NULL REFERENCES public.programa_tecnificacion(programa_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    deportista_id VARCHAR(20) NOT NULL REFERENCES public.deportista(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE,
    motivo_salida VARCHAR(250),
    CONSTRAINT chk_pertenencia_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio),
    CONSTRAINT uq_pertenencia_periodo UNIQUE (programa_id,deportista_id,fecha_inicio)
);
CREATE INDEX IF NOT EXISTS idx_pertenencia_deportista ON public.pertenencia_programa(deportista_id);
ALTER TABLE public.pertenencia_programa ENABLE ROW LEVEL SECURITY;

COMMIT;
