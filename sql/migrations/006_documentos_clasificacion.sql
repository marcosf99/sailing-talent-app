BEGIN;
-- Renombrado sin recrear tablas: conserva filas, claves, RLS e índices.
SET LOCAL lock_timeout='10s';
LOCK TABLE public.importacion_clasificacion, public.fila_clasificacion_importada IN ACCESS EXCLUSIVE MODE;
-- Abortar si hay propuestas confirmadas distintas: no descartarlas silenciosamente.
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM public.importacion_clasificacion i JOIN public.competicion c USING(id_competicion)
 WHERE (i.nombre_competicion_propuesto IS NOT NULL AND i.nombre_competicion_propuesto IS DISTINCT FROM c.nombre)
 OR (i.fecha_inicio_propuesta IS NOT NULL AND i.fecha_inicio_propuesta IS DISTINCT FROM c.fecha_inicio)
 OR (i.fecha_fin_propuesta IS NOT NULL AND i.fecha_fin_propuesta IS DISTINCT FROM c.fecha_fin)
 OR (i.localidad_propuesta IS NOT NULL AND i.localidad_propuesta IS DISTINCT FROM c.localidad))
 THEN RAISE EXCEPTION 'Existen propuestas confirmadas distintas; revisar antes de migrar'; END IF;
END $$;
ALTER TABLE public.importacion_clasificacion RENAME TO documento_clasificacion;
ALTER TABLE public.fila_clasificacion_importada RENAME TO fila_clasificacion;
ALTER TABLE public.documento_clasificacion ADD COLUMN datos_regata_propuestos JSONB NOT NULL DEFAULT '{}'::JSONB;
ALTER TABLE public.documento_clasificacion DISABLE TRIGGER trg_importacion_actualizado_en;
UPDATE public.documento_clasificacion SET datos_regata_propuestos=jsonb_strip_nulls(jsonb_build_object(
 'nombre_competicion_propuesto',nombre_competicion_propuesto,
 'fecha_inicio_propuesta',fecha_inicio_propuesta,'fecha_fin_propuesta',fecha_fin_propuesta,
 'localidad_propuesta',localidad_propuesta)) WHERE id_competicion IS NULL;
ALTER TABLE public.documento_clasificacion ENABLE TRIGGER trg_importacion_actualizado_en;
ALTER TABLE public.documento_clasificacion
 DROP COLUMN nombre_competicion_propuesto, DROP COLUMN fecha_inicio_propuesta,
 DROP COLUMN fecha_fin_propuesta, DROP COLUMN localidad_propuesta,
 ADD CONSTRAINT chk_documento_propuesta CHECK (jsonb_typeof(datos_regata_propuestos)='object'),
 ADD CONSTRAINT chk_documento_confirmado_sin_propuesta CHECK (id_competicion IS NULL OR datos_regata_propuestos='{}'::jsonb);
COMMENT ON TABLE public.documento_clasificacion IS 'Documento fuente y seguimiento de su carga. La competición es la fuente de los metadatos confirmados.';
COMMENT ON TABLE public.fila_clasificacion IS 'Fila original de un documento: resultado extraído y vínculo al resultado deportivo confirmado.';
COMMENT ON COLUMN public.documento_clasificacion.datos_regata_propuestos IS 'Propuesta solo mientras no hay competición confirmada; se vacía al vincularla. No duplica metadatos de competición.';
-- Compatibilidad con la aplicación anterior durante el despliegue. No son entidades adicionales.
CREATE VIEW public.importacion_clasificacion WITH (security_invoker=true) AS
SELECT d.id_importacion,
 d.tipo_fuente,
 d.nombre_archivo,
 d.url_origen,
 d.referencia_documento,
 d.huella_documento,
 d.creado_en,
 d.actualizado_en,
 d.estado,
 CASE WHEN d.id_competicion IS NULL THEN d.datos_regata_propuestos->>'nombre_competicion_propuesto' ELSE (SELECT c.nombre FROM public.competicion c WHERE c.id_competicion=d.id_competicion) END AS nombre_competicion_propuesto,
 CASE WHEN d.id_competicion IS NULL THEN (d.datos_regata_propuestos->>'fecha_inicio_propuesta')::date ELSE (SELECT c.fecha_inicio FROM public.competicion c WHERE c.id_competicion=d.id_competicion) END AS fecha_inicio_propuesta,
 CASE WHEN d.id_competicion IS NULL THEN (d.datos_regata_propuestos->>'fecha_fin_propuesta')::date ELSE (SELECT c.fecha_fin FROM public.competicion c WHERE c.id_competicion=d.id_competicion) END AS fecha_fin_propuesta,
 CASE WHEN d.id_competicion IS NULL THEN d.datos_regata_propuestos->>'localidad_propuesta' ELSE (SELECT c.localidad FROM public.competicion c WHERE c.id_competicion=d.id_competicion) END AS localidad_propuesta,
 d.nivel,
 d.id_clase,
 d.tipo_clasificacion,
 d.fecha_actualizacion_fuente,
 d.mapeo_columnas,
 d.criterio_inclusion,
 d.observaciones,
 d.id_competicion FROM public.documento_clasificacion d;
CREATE VIEW public.fila_clasificacion_importada WITH (security_invoker=true) AS SELECT * FROM public.fila_clasificacion;
CREATE FUNCTION public.compatibilidad_documento_clasificacion() RETURNS trigger LANGUAGE plpgsql
SECURITY INVOKER SET search_path=pg_catalog,public AS $$
BEGIN
 IF TG_OP='DELETE' THEN
  DELETE FROM public.documento_clasificacion WHERE id_importacion=OLD.id_importacion;
  RETURN OLD;
 ELSIF TG_OP='INSERT' THEN
  INSERT INTO public.documento_clasificacion (tipo_fuente,nombre_archivo,url_origen,referencia_documento,huella_documento,creado_en,actualizado_en,estado,nivel,id_clase,tipo_clasificacion,fecha_actualizacion_fuente,mapeo_columnas,criterio_inclusion,observaciones,id_competicion,datos_regata_propuestos)
  VALUES (NEW.tipo_fuente,
 NEW.nombre_archivo,
 NEW.url_origen,
 NEW.referencia_documento,
 NEW.huella_documento,
 COALESCE(NEW.creado_en,CURRENT_TIMESTAMP),
 COALESCE(NEW.actualizado_en,CURRENT_TIMESTAMP),
 COALESCE(NEW.estado,'recibida'),
 NEW.nivel,
 NEW.id_clase,
 COALESCE(NEW.tipo_clasificacion,'sin_confirmar'),
 NEW.fecha_actualizacion_fuente,
 COALESCE(NEW.mapeo_columnas,'{}'::jsonb),
 NEW.criterio_inclusion,
 NEW.observaciones,
 NEW.id_competicion,
 CASE WHEN NEW.id_competicion IS NOT NULL THEN '{}'::jsonb ELSE jsonb_strip_nulls(jsonb_build_object('nombre_competicion_propuesto',NEW.nombre_competicion_propuesto, 'fecha_inicio_propuesta',NEW.fecha_inicio_propuesta, 'fecha_fin_propuesta',NEW.fecha_fin_propuesta, 'localidad_propuesta',NEW.localidad_propuesta)) END) RETURNING id_importacion INTO NEW.id_importacion;
 ELSE
  IF NEW.id_importacion IS DISTINCT FROM OLD.id_importacion THEN RAISE EXCEPTION 'No se permite cambiar el identificador'; END IF;
  UPDATE public.documento_clasificacion SET tipo_fuente=NEW.tipo_fuente,
 nombre_archivo=NEW.nombre_archivo,
 url_origen=NEW.url_origen,
 referencia_documento=NEW.referencia_documento,
 huella_documento=NEW.huella_documento,
 creado_en=COALESCE(NEW.creado_en,CURRENT_TIMESTAMP),
 actualizado_en=COALESCE(NEW.actualizado_en,CURRENT_TIMESTAMP),
 estado=COALESCE(NEW.estado,'recibida'),
 nivel=NEW.nivel,
 id_clase=NEW.id_clase,
 tipo_clasificacion=COALESCE(NEW.tipo_clasificacion,'sin_confirmar'),
 fecha_actualizacion_fuente=NEW.fecha_actualizacion_fuente,
 mapeo_columnas=COALESCE(NEW.mapeo_columnas,'{}'::jsonb),
 criterio_inclusion=NEW.criterio_inclusion,
 observaciones=NEW.observaciones,
 id_competicion=NEW.id_competicion,
 datos_regata_propuestos=CASE WHEN NEW.id_competicion IS NOT NULL THEN '{}'::jsonb ELSE jsonb_strip_nulls(jsonb_build_object('nombre_competicion_propuesto',NEW.nombre_competicion_propuesto, 'fecha_inicio_propuesta',NEW.fecha_inicio_propuesta, 'fecha_fin_propuesta',NEW.fecha_fin_propuesta, 'localidad_propuesta',NEW.localidad_propuesta)) END
  WHERE id_importacion=OLD.id_importacion;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER compatibilidad_documento INSTEAD OF INSERT OR UPDATE OR DELETE ON public.importacion_clasificacion
FOR EACH ROW EXECUTE FUNCTION public.compatibilidad_documento_clasificacion();
REVOKE ALL ON public.importacion_clasificacion,public.fila_clasificacion_importada FROM PUBLIC;
REVOKE ALL ON FUNCTION public.compatibilidad_documento_clasificacion() FROM PUBLIC;
-- Cloud SQL no tiene los roles propios de Supabase.
DO $$ DECLARE rol text; BEGIN
 FOR rol IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated') LOOP
  EXECUTE format('REVOKE ALL ON public.importacion_clasificacion,public.fila_clasificacion_importada FROM %I',rol);
  EXECUTE format('REVOKE ALL ON FUNCTION public.compatibilidad_documento_clasificacion() FROM %I',rol);
 END LOOP;
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='service_role') THEN
  GRANT SELECT,INSERT,UPDATE,DELETE ON public.importacion_clasificacion,public.fila_clasificacion_importada TO service_role;
 END IF;
END $$;
ALTER FUNCTION public.actualizar_fecha_importacion_clasificacion() SET search_path=pg_catalog,public;
NOTIFY pgrst,'reload schema';
COMMIT;
