# Comparación deportiva

Disponible al comparar hasta tres perfiles, tanto en el comparador general como
en la lista de propuestas olímpicas. Es una lectura descriptiva de resultados:
no crea una puntuación nueva de talento ni modifica el índice existente.

## Lectura visual de las diferencias

La comparación libre y la lista corta olímpica comparten ahora la misma vista.
Cada persona tiene una tarjeta alineada y un identificador A/B/C, con colores
consistentes en los gráficos deportivos, físicos e informes de esa selección.
Los filtros y el catálogo de búsqueda quedan en desplegables al seleccionar
personas. Las tablas completas se conservan como detalle, evitando que el primer
paso sea leer un catálogo grande o una matriz de muchas variables.

El usuario elige un **regatista de referencia**. Las tarjetas muestran edad,
altura, peso y envergadura, con diferencias neutrales respecto a esa referencia.
La Vista general permite elegir una medida física y ver sus diferencias en
un eje común con una línea de cero. No se combinan centímetros y kilogramos en
un radar ni en una puntuación única. Mayor valor no equivale a mayor potencial.

Solo se calcula una diferencia cuando ambos valores existen y son finitos.
Las medidas físicas deben tener fecha; los orígenes registrado/simulado no se
mezclan para calcular diferencias. Si las dos fechas son distintas se indica
el intervalo en días y se advierte que no acredita una diferencia física actual.
No se inventa una tolerancia de antigüedad ni se interpolan datos para hacerlos
coincidir. Dos registros simulados permiten ensayar la vista con su aviso; no
habilitan una conclusión real. Las ausencias quedan pendientes, nunca como cero.

En Resultados las tarjetas muestran mejor puesto y mediana bajo los filtros
deportivos aplicados. La diferencia de mediana usa la referencia elegida;
menor puesto es mejor. El número de participaciones se mantiene como cantidad
de evidencia. En Antropometría se conservan las curvas por fecha o edad, con
origen y fechas de cada punto. En Informes las valoraciones y observaciones
se muestran lado a lado, identificando fecha y autor. No se calcula una nota
global ni diferencias entre informes como si fueran medidas estandarizadas.

Estas vistas son de lectura y no requieren una migración ni guardan decisiones.
El contexto de flota continúa siendo la única edición explícita opcional, con
sus permisos y confirmación existentes. No se añaden consultas por tarjeta.

## Qué se compara

Se elige una clase, un puesto (patrón o tripulante), un nivel de competición y
una franja de dos años **en la fecha de cada regata**. Las edades simuladas
constituyen grupos separados de las fechas registradas. Si falta nacimiento,
se puede consultar el grupo pendiente, sin atribuir equivalencia por edad.
Inicialmente se ofrece la franja que representa a más perfiles seleccionados;
en empate, la de mayor edad y después registrada antes que simulada. No se busca
la franja con resultados más favorables. Los filtros y límites son explícitos.

No se mezclan niveles ni puestos en una comparación. Si no está registrado el
puesto, se indica la carencia. Si un perfil no tiene regatas bajo los criterios
elegidos, se conserva su fila con cero evidencias y puestos vacíos, no con una
puntuación cero ni un último lugar atribuido. Se permite todo el archivo o los
24 meses anteriores a la fecha de consulta; se excluyen resultados futuros.

La tabla muestra número de regatas, mejor puesto y mediana de puesto, más el
rango de tiempo desde la primera regata conocida de la clase hasta los resultados
seleccionados. Esa primera regata puede ser posterior al inicio real y no prueba
actividad continua. No se divide ningún índice por la experiencia registrada.
El número de participaciones expresa cantidad de evidencia y nunca suma un bono.

El gráfico conserva cada resultado y su contexto. El apartado de regatas
compartidas permite consultar puestos de al menos dos seleccionados en el mismo
evento; conserva empates y no infiere enfrentamientos entre pruebas distintas.

## Tamaño de flota: solo nacionales y autonómicos

Con flota total N confirmada y puesto p válido:

`posición relativa = 100 × (p − 1) / (N − 1)`

0 corresponde al primer puesto y 100 al último; **menor es mejor**. Es una
posición escalada, no un porcentaje exacto de rivales superados ni un percentil
empírico, especialmente si hay empates. Un 15.º de 150 equivale a 9,40 en esta
escala; un 15.º de 20 a 73,68. No estima la calidad de rivales, formato o viento.

La flota debe ser el total de **embarcaciones** de la misma clasificación general
que contiene el puesto. No es el total de deportistas en clases dobles ni el
de una categoría de edad o sexo distinta. Las cargas parciales del archivo hacen
incorrecto deducirlo de las fichas importadas, del número de resultados guardados
o del mayor puesto conocido. Nunca se realizan esas inferencias.

Sin total y fuente, con menos de dos barcos o con un puesto incompatible, el
valor relativo queda vacío. Se informa de la cobertura y de cuántos resultados
no pueden representarse así; el detalle conserva sus puestos originales. La
mediana relativa se calcula solo con resultados que tienen flota válida, con su
recuento visible, y puede tener una cobertura distinta de la mediana de puestos.

## Internacionales

**Se excluye el criterio de tamaño de flota.** Se usa el puesto general
publicado, dentro del mismo nivel internacional, clase, puesto y franja de edad.
No se calcula posición relativa, aunque existiera un total almacenado. Tampoco
se muestran columnas, controles, formularios o leyendas de flota para ese nivel.
No se mezclan esos puestos con los valores relativos nacionales/autonómicos.

## Registrar o corregir una flota

La migración `010_contexto_flota.sql` añade a `competicion` dos datos opcionales:
`participantes_flota` y `fuente_flota`. No altera resultados, puestos ni puntos.
Ambos deben estar ausentes o contener total positivo y referencia no vacía.
El esquema completo incluye la misma restricción. No se añade una nueva entidad.

El editor puede completar estos datos desde el desplegable del comparador, tras
comprobar la clasificación oficial y confirmar que es su flota general completa.
Puede retirarlos dejando ambos vacíos. El total no puede ser menor que el mayor
puesto que ya consta para el evento. Esta comprobación detecta incoherencias,
pero no certifica por sí sola que el total esté completo: la fuente es necesaria.

El guardado comprueba permisos en el servidor, usa transacción y compara los
valores abiertos con los vigentes para evitar sobrescribir otra edición.
Solo se permite para nacionales/autonómicos. Si posteriormente cambia el nivel
del evento a internacional, la lectura ignora cualquier flota previa.
Las tablas conservan sus permisos y RLS; no se amplía el acceso por API.

Una única consulta trae resultados y primeras fechas de clase de los perfiles
seleccionados. Se deduplican las unidades de una competición por deportista y
rol, conservando el mejor puesto para ese rol. La comparación no añade consultas
por regatista y las lecturas mantienen la caché por sesión existente.
