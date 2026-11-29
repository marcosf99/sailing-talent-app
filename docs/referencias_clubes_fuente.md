# Referencias de clubes, 29 de noviembre de 2026

Aplicado en Supabase y Cloud SQL: 136 clubes, 13 federaciones y 294 equivalencias.
Se añadieron la afiliación conjunta **Club Nàutic Costa Brava - Vela Palamós**,
confirmada por el usuario, y el histórico **Club Marina Sada**. Las dos entidades
existentes de Palamós se conservan. No se fusionaron deportistas ni se cambiaron
sus clubes actuales al resolver referencias de fuente.

## Ámbitos de aplicación

- Las equivalencias generales identifican un club sin depender del documento:
  Código Cero, CN Puerto Shery o Team Balís. RCNA significa en general RCN Arrecife,
  según confirmación del usuario.
- Un contexto `sha256:<huella>` en `alias_club.contexto_fuente` solo se aplica
  al PDF exacto: CN Ràpita en los documentos confirmados del archivo y CNA =
  CN S'Arenal en el Mundial de 420 de 2026. Otro PDF no hereda estas decisiones.
  El contexto documental tiene prioridad sobre una equivalencia general.
- `sql/catalogos/excepciones_clubes_fuente.json` exige documento, nombre y texto
  de club exactos. El usuario confirmó Alicante para dos registros publicados
  como RCNA en el Mundial de 420 de 2024. No cambia el alias general de Arrecife
  ni la identidad o afiliación de otra persona. Documento y nombre se identifican
  por huellas; no se guardan DNI ni nacimiento en ese catálogo.
  El usuario confirmó también RCN Valencia para dos registros con el club
  recortado en el Mundial de 29er de 2022. Se aplican como excepciones personales
  del mismo tipo: «Real» y «Rcnv Re» no son alias generales.

`sql/catalogos/entidades_sin_club.json` contiene referencias exactas a
federaciones, campañas, centros y patrocinadores. Se conserva la federación
cuando está identificada; el club queda sin determinar. No se atribuye un club
por compartir patrocinador. Las celdas originales permanecen en `datos_originales`.
Los textos no reconocidos siguen pendientes. Los borradores ya guardados no se
reescriben automáticamente con estas reglas; se revisan con las nuevas propuestas.

## Extracción y comprobación

Sailti puede dibujar la continuación del último club debajo del borde de la tabla.
Se conserva el flujo completo y se asigna el miembro por su comienzo. No se crean
alias generales para «Real» o «Real Club». Los fragmentos incompletos en el propio
PDF requieren confirmación.

En el recorrido temporal de temporadas con fechas simuladas, las filas pendientes
pasaron de 192 a 144 y los bloqueos por club de 34 a 1, según su motivo principal,
tras confirmar los dos registros de Valencia. El club restante es el «Club de Mar»
publicado para Joan Rodríguez Mas, pendiente de confirmación.
Se comprobaron 4.407 resultados, frente a los 4.359 anteriores, sin errores de
guardado, nacimientos inventados ni personas en dos barcos de la misma regata.
El resto de dudas de identidad no se resolvió por cambiar el umbral de similitud.

## Fuentes

- Confirmaciones expresas del usuario: Sa Ràpita, afiliación conjunta de Palamós,
  CNA = Arenal, RCNA = Arrecife y las dos excepciones personales de Alicante.
- Palamós: https://trainingcamps.costabrava.org/es/instalacion/club-nautic-costa-brava-vela-palamos-2/
- Club de Palamós: https://cncostabrava.com/ca/default/news/agenda/date/44220922
- Balís: https://www.cnelbalis.com/en/club-cn-el-balis/competition/
- Código Cero: https://regatas.rfcvela.com/calendar
- Marina Sada, clasificación del organizador: https://www.mrcyb.es/wp-content/uploads/2018/01/clasificaciones-generales-fil57d266c72ddc0.pdf
- Centro Infanta Cristina: https://estaticocultura.carm.es/car/ficheros/FIC_2933001090267.pdf
- SOMVELA: https://www.fvcv.es/ranking
- LENAM: https://www.lenam.net/contacto/

Para una base nueva, aplicar los catálogos previos, `sample_clubes_archivo.sql` y
`sample_referencias_clubes.sql`. Este último es transaccional, repetible y rechaza
contradicciones con alias existentes. No requiere migración de esquema.
