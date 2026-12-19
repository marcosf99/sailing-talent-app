# Comprobación del archivo de clasificaciones

La auditoría del 28 de noviembre de 2026 utiliza los PDF originales del archivo
del proyecto. Los documentos y los informes con nombres se conservan fuera de
Git. No se ha vaciado ni modificado Supabase o Cloud SQL durante esta auditoría.

## Repetir la lectura sin conexión a una base

Desde la raíz del repositorio:

```bash
python -m tools.auditar_clasificaciones "/ruta/Clasificaciones" --salida .local/auditoria.json
```

El comando recorre los PDF, reconoce sus columnas y aplica el criterio de selección
cuando el directorio identifica el nivel. Si el nivel no aparece en la ruta, lo
deja pendiente; `--nivel` solo debe usarse con una carpeta de nivel homogéneo.
El informe contiene rutas, huellas y recuentos, sin nombres de deportistas.
Que un documento sea legible no confirma sus identidades ni demuestra por sí solo
que todos sus datos sean correctos: deben comprobarse las advertencias y la vista previa.

Las exportaciones Sailwave con un guion en la cabecera de país se reconocen
únicamente si la columna situada entre puesto y vela contiene códigos publicados
de tres letras. Nunca se deduce el país del nombre ni del identificador World Sailing.
Un carácter NUL extraído de un PDF se conserva como texto visible `\u0000` en
la evidencia; esa fila no propone identidades automáticas y requiere revisión.
Esto permite guardar el resto del documento en PostgreSQL sin inventar el carácter.
Cuando el archivo solo contiene una flota —por ejemplo, oro— se conserva ese
alcance y sus puestos publicados; no se presenta como si contuviera la flota completa.

## Ensayo con datos deportivos vacíos

Se probaron los servicios de creación de borradores, identificación y guardado
contra PostgreSQL temporal en memoria (PGlite), con el esquema completo y los
catálogos iniciales. Esta prueba no usa credenciales ni red. Complementa las pruebas
locales de SQLite; no comprueba RLS, permisos de los proveedores ni concurrencia.

Hay dos recorridos separados: uno con las fechas inequívocas publicadas y otro
con fechas de ensayo dentro de cada temporada, autorizado solo para la base
temporal. Las fechas de ensayo no son datos válidos para una importación real.
El nivel en el ensayo procede de la organización de las carpetas; los archivos
sin subcarpeta de nivel se ensayaron como nacionales, salvo los mundiales
identificados. El usuario debe confirmar el nivel y las fechas al importar.

Resultado de los recorridos: 124 PDF, con 127 unidades de análisis al separar
divisiones independientes. El recorrido con fechas publicadas creó 64 borradores,
1.362 fichas y 2.827 resultados comprobados. El recorrido con fechas de ensayo
creó 126 borradores, 1.595 fichas y 4.359 resultados comprobados. No se contaron
como resultados incorporados las 192 filas seleccionadas pendientes de revisión.
El documento de Castro Urdiales sin ESP en la vela necesita confirmar el país
antes de seleccionar participantes; no se atribuye nacionalidad por el club.
Ambos recorridos terminaron
sin errores de guardado o de comprobación, con cero nacimientos inventados y
cero personas en varios barcos de una misma competición. Los identificadores
provisionales son TEMP-, no DNIs inventados.

Se comprueban los puestos y puntos guardados contra las filas normalizadas,
el tamaño de cada equipo, el criterio ESP, la repetición sin duplicar resultados,
la ausencia de fechas de nacimiento inventadas y que una persona no figure en
dos barcos de una misma competición. Esto no sustituye contrastar la extracción
con el documento publicado, especialmente en textos recortados o superpuestos.

## Decisiones de incorporación

- Conservar empates tal como los publica el organizador, distinguiendo equipos.
- Permitir fichas sin club cuando la fuente no lo aporta; conservar los datos
  originales. «IND»/«Independiente» no son clubes. Una federación conocida en la
  columna de club se conserva como federación, sin crear un club ficticio.
- Un texto de club no reconocido sigue pendiente de confirmación.
- El orden primero patrón, segundo tripulante se confirmó para este archivo;
  no se impone automáticamente a cualquier PDF futuro.
- En los documentos baleares, el usuario confirmó «CN Ràpita» como Sa Ràpita.
  No se registra esa abreviatura como alias universal.
- Las parejas consultadas al usuario que no se pudieron confirmar permanecen
  pendientes. No se aplica la confirmación inicial, corregida posteriormente.

## Límites encontrados

El archivo incluye un PDF escaneado de ILCA 4 de 2023: necesita OCR y verificación
antes de importar. El PDF de ILCA 6 Youth/Men 2024 tiene tablas sin columna visible
de puntuación final; no se suman pruebas ni se inventan puntos para completarla.
Sailwave puede reunir divisiones independientes y flotas sucesivas: se conserva
la sección, la flota y el puesto de origen, además del puesto general calculado
para flotas ordenadas. Las divisiones independientes se guardan por separado.

Siglas ambiguas, textos cortados, patrocinadores y denominaciones conjuntas no
se convierten en equivalencias globales por similitud. Las identidades con datos
insuficientes se mantienen pendientes, en lugar de forzar la carga completa.
