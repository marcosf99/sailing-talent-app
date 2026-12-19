# Datos de importación: responsabilidades y conservación

La migración `007_simplificar_importaciones.sql` reduce los datos intermedios sin
eliminar resultados, participantes pendientes ni decisiones confirmadas. El PDF
sigue en el almacenamiento privado de Supabase Storage; su referencia y huella
permanecen en el documento. No se guarda el archivo binario en una tabla SQL.

## Qué se conserva

| Parte | Responsabilidad |
| --- | --- |
| `competicion` y `participa_en` | Evento confirmado, equipo, puestos y puntos definitivos. |
| `documento_clasificacion` | Identificar la fuente, recuperar una revisión, conservar el criterio y los contextos originales. Los datos de regata propuestos solo se usan mientras no hay competición confirmada. |
| `fila_clasificacion` | Valores originales, posición dentro del documento, vela, categoría, correcciones y referencias al resultado incorporado. Una fila representa una embarcación. |
| `participante_importado` | Nombre publicado y propuestas corregibles por persona, club identificado, rol, estado e identidad confirmada. En dobles hay dos participantes por fila. |
| `decision_identidad` | Identidades aceptadas o rechazadas, motivo y fecha de revisión. No contiene similitudes ni propuestas sin revisar. |
| Variantes, descartes de nombres y alias de clubes | Memoria confirmada reutilizable en otras clasificaciones. |

Los datos originales pueden contener resultados por manga y penalizaciones si
el extractor los obtuvo; esta migración no añade un modelo de mangas ni garantiza
que todos los formatos las extraigan. Tampoco elimina el PDF: permite comprobar
errores de extracción y contrastar información que todavía no se ha estructurado.

## Qué se calcula y qué se compacta

| Antes | Después |
| --- | --- |
| Lista persistente de candidatos y `indice_similitud` | Se calcula al abrir la revisión con las fichas y la memoria actuales. Solo una decisión confirmada se guarda. |
| `codigo_pais_vela`, `cumple_criterio`, `motivo_seleccion` | Se reconstruyen a partir de vela, puesto, nivel y criterio guardado. Un país en otra columna nunca sustituye al código de la vela. |
| `incidencias`, estados `lista` y `requiere_correccion` de una fila | Se reconstruyen comprobando puesto, puntos, identidades y roles. Se guardan únicamente `pendiente`, `importada` o `excluida`; las exclusiones explícitas se conservan. |
| `columnas` y `cabecera_original` repetidas en `datos_originales` | Cada contexto distinto se guarda una vez en `estructura_fuente.contextos`; la fila contiene `_contexto_fuente`. Se admiten varias secciones con cabeceras distintas. |
| Columnas `mapeo_columnas` y `fecha_actualizacion_fuente` del documento | Si existen, se conservan dentro de `estructura_fuente`; dejan de ser columnas independientes. |

La API reconstruye el objeto original completo para el extractor, las pantallas
de revisión y el análisis del sexo publicado. Si falta un contexto referenciado,
falla explícitamente; no lo sustituye por datos inventados. Las correcciones del
usuario permanecen separadas de los valores originales.

Un participante marcado `descartado` porque el nombre publicado es incorrecto
permanece en el documento como evidencia, pero no genera propuestas automáticas
de vinculación ni de alta. Su embarcación queda pendiente hasta identificar al
miembro correcto mediante una revisión explícita.

`criterio_inclusion` conserva versión y parámetros. La reconstrucción utiliza
ese corte guardado, no uno nuevo por defecto. Actualmente se reconocen las
versiones 1 y 2, con código ESP. Una versión desconocida exige adaptar la aplicación
antes de revisar el documento. Los vínculos a resultados ya importados permanecen
intactos. Las propuestas recalculadas de identidad pueden cambiar cuando cambien
las fichas o el algoritmo; las decisiones aceptadas y rechazadas no se recalculan.

## Despliegue en una base existente

1. Partir del esquema con las migraciones 001–006 aplicadas. No ejecutar el
   esquema completo sobre una base existente.
2. Crear y verificar una copia recuperable de todas las tablas, secuencias y DDL.
3. Ensayar la migración con esa copia en PostgreSQL aislado. Contrastar fuentes
   reconstituidas, decisiones, pendientes y huellas de las tablas protegidas.
4. Publicar primero la aplicación adaptada. Detecta el formato por transacción y
   funciona tanto antes como después de la migración. Evitar importaciones durante
   el cambio y comprobar que el servidor ha cargado la versión compatible.
5. Aplicar una sola vez `sql/migrations/007_simplificar_importaciones.sql`. Es una
   transacción: si falla, no se confirman cambios parciales. Conserva las fechas
   de los documentos para no invalidar revisiones por la compactación.
6. Volver a contrastar datos protegidos, fuentes, decisiones y pendientes.

La vista antigua `coincidencia_propuesta` es de solo lectura y usa
`security_invoker`. No admite las escrituras de versiones anteriores de la app.
Las vistas heredadas `importacion_clasificacion` y
`fila_clasificacion_importada` desaparecen; las herramientas externas deben usar
los nombres actuales. Se mantiene RLS en la tabla de decisiones y no se conceden
permisos a los roles anónimo o autenticado del cliente.

## Verificación

Las pruebas cubren reconstrucción exacta de contextos con varias cabeceras,
candidatos efímeros, cambios de identidad, cortes guardados y evidencias del sexo.
La batería existente comprueba también revisión individual, lotes, dobles,
reversión transaccional, fusiones de fichas y límites de consultas.

El ensayo con la copia completa conserva 92 documentos, 8.551 filas, 10.608
participantes, 2.334 decisiones revisadas y las huellas de todas las tablas
deportivas y catálogos ajenas a la compactación. Estos conteos describen la copia
del ensayo, no límites del sistema.
