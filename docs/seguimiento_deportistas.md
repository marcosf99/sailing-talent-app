# Bandeja de prioridades y seguimiento

La federación dispone de una página «Prioridades y seguimiento» y de un apartado
en cada ficha. Los usuarios de consulta pueden leerlos; solo los editores pueden
guardar decisiones. No se envían correos ni avisos externos automáticamente.

## Cinco entradas de trabajo

- **Revisiones y acciones:** agenda de los planes vigentes. Primero revisiones
  anteriores a hoy, después prioridad manual y fecha. Filtros de responsable,
  sin asignar, estado y vencimiento aplicados antes de limitar a 100 registros.
  Los cerrados se consultan eligiendo ese estado; por defecto quedan fuera.
- **Resultados destacados:** hasta doce perfiles con top 10 nacional o
  internacional, ordenados por el índice ya documentado. Usa todo el archivo
  hasta la fecha de consulta; varias clases mantienen la exigencia AND histórica.
- **Progresión:** hasta doce perfiles con mejora del puesto medio, incluso sin
  top 10. Compara los dos resultados recientes con los dos anteriores por clase,
  nivel y rol, sin solapar periodos. Se ordena por puestos de mejora y luego por
  índice; no se interpreta como una clasificación de talento entre clases.
- **Completar datos:** top 10 o mejora de puestos, con nacimiento pendiente o
  simulado, medición/altura ausente o informe técnico pendiente. Explica las
  carencias sin convertir una fecha simulada en un nacimiento verificado.
  También admite mediciones o informes con más de 365 días.
- **Posibles tripulantes:** hasta doce perfiles que alcanzan al menos la altura
  mínima de las referencias aportadas, por destino y sexo. Las clases son
  procedencias alternativas. Se reutilizan las franjas y cohortes de las
  propuestas olímpicas; el resultado ordena dentro de grupos físicos comparables.
  Se informa de cuántos perfiles no pueden valorarse por falta de altura o sexo.
  No se puntúan peso ni envergadura. Esta lista no decide una convocatoria.

Las señales se calculan al consultar y no crean planes ni se guardan como
etiquetas permanentes de talento. Las tarjetas muestran si existe un seguimiento.
Cada tarjeta explica sus motivos, los límites de la evidencia y las próximas
comprobaciones sugeridas en «Por qué observar y qué comprobar». La ausencia de
una señal no demuestra falta de potencial. El detalle del cálculo y las advertencias
se documentan en [Exploración deportiva](exploracion_deportiva.md).
Se puede abrir la ficha exacta sin depender de un recorte alfabético de búsqueda.
Desde la ficha se mantienen los accesos a nacimiento, antropometría e informes.

## Plan por regatista

Campos: técnico responsable (opcional), estado, prioridad Alta/Normal/Baja,
motivo y observaciones, próxima acción y fecha de revisión. Los estados son
En observación, Contactar, Evaluación técnica, En pausa y Cerrado. «En pausa»
mantiene una acción y fecha para revisar esa pausa; no equivale a cerrar.

Un plan activo exige motivo, próxima acción y fecha de revisión. Sin técnico
queda explícitamente «Sin asignar». Las fechas pasadas se permiten para reflejar
trabajo vencido. El día de revisión todavía no se considera vencido.
Cerrar exige motivo y elimina acción y fecha pendientes del plan vigente, pero
conserva las versiones anteriores. Se puede reabrir guardando una nueva versión.

La agenda usa el día real, no la fecha histórica del análisis deportivo.
Los planes son decisiones actuales; para ver cómo cambiaron se consulta su
historial. No se reconstruye una agenda histórica a partir del filtro deportivo.

## Persistencia y protección frente a sobrescrituras

Migración `sql/migrations/009_seguimiento_deportista.sql`, incorporada también
al esquema completo. Se añade una sola tabla versionada
`seguimiento_deportista`, con clave `(dni_deportista, version)`. La versión mayor
es el plan vigente; cada guardado con cambios inserta una instantánea completa
con usuario editor y fecha del servidor. Guardar sin cambios no duplica versiones.

El guardado comprueba permisos en el servidor, usa una transacción y bloquea la
ficha del deportista en PostgreSQL. Compara la versión abierta por el editor con
la última existente: si otro editor guardó, rechaza la escritura conservando el
borrador. «Actualizar seguimiento» permite cargar la versión reciente, después
de copiar las anotaciones del borrador que se quieran recuperar.

Las claves externas conservan la asociación al cambiar un documento e impiden
borrar deportistas o técnicos referenciados sin resolver antes sus relaciones.
Una fusión explícita de duplicados conserva las versiones de ambas fichas y la
copia de auditoría previa. Si ambas tienen planes, prevalece como vigente el de
la ficha conservada; se renumeran las versiones trasladadas sin perder su
contenido, fecha ni autoría. Conviene revisar la agenda tras la unión.

La tabla tiene RLS habilitado y acceso revocado a los roles de API pública y de
sesiones Supabase. Se accede desde la conexión de servidor de Streamlit, como el
resto de datos internos. Las lecturas se cachean por sesión durante un máximo de
60 segundos y se invalidan al guardar o pulsar Actualizar seguimiento/datos.
No se añaden políticas públicas ni se modifica el sistema de autenticación.

No se alteran resultados, decisiones de identidad, clubes o federaciones al
instalar esta funcionalidad; tampoco se crean planes ficticios para los atletas.
