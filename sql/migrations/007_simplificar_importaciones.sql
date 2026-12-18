BEGIN;
SET LOCAL lock_timeout='10s';
LOCK TABLE public.documento_clasificacion, public.fila_clasificacion,
 public.participante_importado, public.coincidencia_propuesta IN ACCESS EXCLUSIVE MODE;

-- Únicamente las sugerencias sin revisar son efímeras. Las decisiones se conservan.
DELETE FROM public.coincidencia_propuesta WHERE estado_revision='pendiente';
ALTER TABLE public.coincidencia_propuesta RENAME TO decision_identidad;
ALTER TABLE public.decision_identidad
 DROP CONSTRAINT chk_coincidencia_indice,
 DROP CONSTRAINT chk_coincidencia_estado,
 DROP CONSTRAINT chk_coincidencia_revision,
 DROP COLUMN indice_similitud,
 ALTER COLUMN estado_revision DROP DEFAULT,
 ALTER COLUMN revisado_en SET NOT NULL,
 ALTER COLUMN revisado_en SET DEFAULT CURRENT_TIMESTAMP,
 ADD CONSTRAINT chk_decision_estado CHECK (estado_revision IN ('aceptada','rechazada'));
COMMENT ON TABLE public.decision_identidad IS
 'Decisiones persistentes de identidad. Las sugerencias y similitudes se calculan al revisar; no se almacenan.';

-- Un documento puede contener varias estructuras o secciones: cada contexto distinto se guarda una vez.
ALTER TABLE public.documento_clasificacion ADD COLUMN estructura_fuente JSONB NOT NULL DEFAULT '{}'::JSONB;
CREATE TEMP TABLE contextos_importacion_007 ON COMMIT DROP AS
 SELECT id_fila,id_importacion,
   (CASE WHEN datos_originales ? 'columnas' THEN jsonb_build_object('columnas',datos_originales->'columnas') ELSE '{}'::jsonb END)
   || (CASE WHEN datos_originales ? 'cabecera_original' THEN jsonb_build_object('cabecera_original',datos_originales->'cabecera_original') ELSE '{}'::jsonb END) AS contexto
 FROM public.fila_clasificacion;
ALTER TABLE public.documento_clasificacion DISABLE TRIGGER trg_importacion_actualizado_en;
UPDATE public.documento_clasificacion d SET estructura_fuente=
 (CASE WHEN d.mapeo_columnas<>'{}'::jsonb THEN jsonb_build_object('mapeo_columnas',d.mapeo_columnas) ELSE '{}'::jsonb END)
 || (CASE WHEN d.fecha_actualizacion_fuente IS NOT NULL THEN jsonb_build_object('fecha_actualizacion_fuente',d.fecha_actualizacion_fuente) ELSE '{}'::jsonb END)
 || COALESCE((SELECT jsonb_build_object('contextos',jsonb_object_agg(md5(c.contexto::text),c.contexto))
     FROM contextos_importacion_007 c WHERE c.id_importacion=d.id_importacion AND c.contexto<>'{}'::jsonb),'{}'::jsonb);
UPDATE public.fila_clasificacion f SET datos_originales=
 (f.datos_originales-'columnas'-'cabecera_original')||jsonb_build_object('_contexto_fuente',md5(c.contexto::text))
 FROM contextos_importacion_007 c WHERE c.id_fila=f.id_fila AND c.contexto<>'{}'::jsonb;

-- Vistas de una versión anterior: se sustituyen por lecturas compactas al final.
DROP VIEW IF EXISTS public.importacion_clasificacion;
DROP VIEW IF EXISTS public.fila_clasificacion_importada;
DROP FUNCTION IF EXISTS public.compatibilidad_documento_clasificacion();
ALTER TABLE public.documento_clasificacion
 DROP COLUMN fecha_actualizacion_fuente,
 DROP COLUMN mapeo_columnas,
 ADD CONSTRAINT chk_documento_estructura CHECK (jsonb_typeof(estructura_fuente)='object');
ALTER TABLE public.documento_clasificacion ENABLE TRIGGER trg_importacion_actualizado_en;

-- Los estados de trabajo, errores y criterios se reconstruyen; se conservan exclusiones y resultados.
ALTER TABLE public.fila_clasificacion
 DROP CONSTRAINT chk_fila_importada,
 DROP CONSTRAINT chk_fila_estado;
UPDATE public.fila_clasificacion SET estado='pendiente' WHERE estado IN ('lista','requiere_correccion');
ALTER TABLE public.fila_clasificacion
 DROP COLUMN codigo_pais_vela,
 DROP COLUMN cumple_criterio,
 DROP COLUMN motivo_seleccion,
 DROP COLUMN incidencias,
 ADD CONSTRAINT chk_fila_estado CHECK (estado IN ('pendiente','importada','excluida')),
 ADD CONSTRAINT chk_fila_importada CHECK (estado<>'importada' OR
   (id_unidad_confirmada IS NOT NULL AND id_competicion_confirmada IS NOT NULL
    AND posicion_general IS NOT NULL AND puntos IS NOT NULL));
COMMENT ON COLUMN public.documento_clasificacion.estructura_fuente IS
 'Contextos originales únicos (columnas y cabeceras) y configuración de extracción, conservados una vez por documento.';
COMMENT ON COLUMN public.fila_clasificacion.datos_originales IS
 'Valores originales de la fila. _contexto_fuente referencia el contexto compartido de su documento.';

-- Compatibilidad de lectura para informes y herramientas anteriores. No se almacenan propuestas.
CREATE VIEW public.coincidencia_propuesta WITH (security_invoker=true) AS
 SELECT id_participante_importado,dni_deportista,NULL::numeric(6,5) AS indice_similitud,
 motivos,estado_revision,revisado_en FROM public.decision_identidad;
REVOKE ALL ON public.coincidencia_propuesta FROM PUBLIC;
DO $$ DECLARE rol text; BEGIN
 FOR rol IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
  EXECUTE format('REVOKE ALL ON public.coincidencia_propuesta FROM %I',rol);
 END LOOP;
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='service_role') THEN
  GRANT SELECT ON public.coincidencia_propuesta TO service_role;
 END IF;
END $$;
NOTIFY pgrst,'reload schema';
COMMIT;
