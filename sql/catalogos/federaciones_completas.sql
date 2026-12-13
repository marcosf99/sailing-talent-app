-- Directorio territorial: https://rfev.es/autonomicas/ (consultado 13/12/2026).
-- 18 federaciones territoriales y la RFEV. No se inventan contactos ni dirigentes.
-- Mantiene las denominaciones e IDs existentes: identifica también por territorio.
BEGIN;
INSERT INTO public.federacion (nombre, comunidad_autonoma, ambito, siglas)
SELECT v.nombre,v.comunidad,v.ambito,v.siglas
FROM (VALUES
 ('Real Federación Gallega de Vela','Galicia','Autonomico',NULL),
 ('Federación Catalana de Vela','Cataluña','Autonomico',NULL),
 ('Federación Canaria de Vela','Canarias','Autonomico',NULL),
 ('Federación Balear de Vela','Illes Balears','Autonomico',NULL),
 ('Federación de la Comunidad Valenciana de Vela','Comunidad Valenciana','Autonomico',NULL),
 ('Federación Andaluza de Vela','Andalucía','Autonomico',NULL),
 ('Federación Cántabra de Vela','Cantabria','Autonomico',NULL),
 ('Federación Vasca de Vela','País Vasco','Autonomico',NULL),
 ('Federación de Vela de la Región de Murcia','Región de Murcia','Autonomico',NULL),
 ('Federación Madrileña de Vela','Comunidad de Madrid','Autonomico',NULL),
 ('Federación Asturiana de Vela','Principado de Asturias','Autonomico',NULL),
 ('Federación Navarra de Vela','Navarra','Autonomico',NULL),
 ('Federación Melillense de Vela','Melilla','Autonomico',NULL),
 ('Federación Aragonesa de Vela','Aragón','Autonomico',NULL),
 ('Federación de Vela de Castilla-La Mancha','Castilla-La Mancha','Autonomico',NULL),
 ('Federación de Vela de Castilla y León','Castilla y León','Autonomico',NULL),
 ('Federación de Vela de Ceuta','Ceuta','Autonomico',NULL),
 ('Federación Extremeña de Vela','Extremadura','Autonomico',NULL),
 ('Real Federación Española de Vela',NULL,'Nacional','RFEV')
) AS v(nombre,comunidad,ambito,siglas)
WHERE NOT EXISTS (
 SELECT 1 FROM public.federacion f
 WHERE f.nombre=v.nombre
    OR (f.ambito=v.ambito AND v.comunidad IS NOT NULL AND f.comunidad_autonoma=v.comunidad)
    OR (v.siglas='RFEV' AND f.siglas='RFEV')
);
COMMIT;
