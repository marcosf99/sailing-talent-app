# Exploración deportiva y señales para observar

La consulta permite empezar por una pregunta deportiva y después afinar clase,
periodo y población. Los filtros adicionales de nombre, club, sexo y nacimiento
se agrupan en un desplegable; los filtros aplicados siguen visibles fuera de él.

## Objetivos

- **Explorar trayectorias:** búsqueda individual y experiencia en todas las
  clases marcadas (AND), como hasta ahora. No abre un listado masivo sin criterio.
- **Resultados destacados:** al menos un top 10 nacional o internacional dentro
  del periodo y de las clases de resultados seleccionadas.
- **Experiencia internacional:** al menos una participación internacional en
  esa selección. Participar no implica por sí mismo mayor talento.
- **Mejora de puestos:** mejora del puesto medio entre las dos regatas más
  recientes y las dos anteriores, siempre de la misma clase, nivel y rol.
  No requiere un top 10 y no utiliza la edad para atribuir la señal.
- **Completar perfiles:** top 10 nacional o internacional o mejora de puestos, con nacimiento ausente
  o simulado, sin medición, con altura ausente en la última medición o sin informe
  técnico, o medición/informe con más de 365 días. Se ordenan por el índice deportivo seleccionado, antes del límite de
  tarjetas. No se considera completa una ficha por tener una fecha ficticia.

Los objetivos se aplican en la base de datos **antes** de ordenar y limitar a
los doce perfiles que se presentan. La consulta continúa siendo una sola
operación, sin consultas individuales por tarjeta. Los objetivos pueden usarse
sin elegir una clase; la selección de varias clases mantiene el AND histórico.

## Cómo se describe la mejora

Se deduplican las unidades de una misma competición por deportista y se conserva
el mejor puesto publicado, igual que en el índice existente. Dentro del periodo
se seleccionan los cuatro resultados más recientes con puesto positivo de cada
combinación deportista, clase, nivel y rol. Los roles ausentes o contradictorios
en una competición impiden usarla para esa comparación, pero no eliminan su resultado
del historial o índice. El inicio de ambas regatas recientes debe ser posterior
al final de ambas anteriores: un orden técnico entre cuatro
resultados del mismo día no constituye una mejora.

`mejora_puestos = media de los dos puestos anteriores − media de los dos recientes`

Un valor positivo indica mejor puesto medio. Si hay varias series comparables
se presenta primero una con mejora; entre ellas, la de fecha más reciente. Si ninguna
mejora, se presenta la más reciente como contexto, sin motivo positivo. En empate,
internacional, nacional y autonómico, y finalmente clase y rol. En la ficha se
pueden consultar todos los bloques, incluidos los que no mejoran. No se recorren
ventanas antiguas de una misma serie para rescatar una mejora pasada: siempre se
usan sus últimas cuatro regatas válidas. Sin cuatro resultados válidos no
se atribuye esta señal, aunque el historial siga siendo consultable.

Este indicador **no modifica el índice de resultados** ni normaliza por tamaño
de flota, nivel de rivales, meteorología o formato de campeonato. Por tanto,
describe puestos y ayuda a elegir qué trayectorias revisar; no demuestra
progresión técnica ni predice talento. Una serie incompleta o con tres resultados
no equivale a falta de potencial.

La primera regata conocida de la clase se obtiene de todo el archivo hasta la
fecha de consulta, aunque el periodo seleccionado empiece después. Se muestra
como contexto de experiencia registrada; no prueba el inicio real, no implica
práctica continua y no divide ni penaliza el índice por años de experiencia.

## Motivos de observación y próximas comprobaciones

Las tarjetas de consulta, la bandeja y las propuestas olímpicas separan:

- **Motivos:** número de top 10 nacionales/internacionales y cambio del puesto
  medio. En las propuestas para patrón se identifica también la competición que
  más aporta al índice; para tripulante se explica primero la franja de altura.
- **Contexto y límites:** clase, nivel, rol, fechas del bloque y número de resultados
  disponibles; evidencia escasa, ausencia de bloque comparable, nacimiento o
  antropometría simulados y limitaciones de comparar puestos absolutos.
- **Comprobaciones sugeridas:** verificar nacimiento, registrar o completar una
  medición, actualizar mediciones o informes de más de 365 días y valorar
  adaptación al puesto si corresponde. El umbral de 365 días es una alerta de
  actualización de información, no un criterio biológico ni de elegibilidad.

El nacimiento simulado no interviene en la señal de mejora de puestos. Los filtros
y cohortes de edad de las propuestas conservan sus avisos de simulación. La altura
simulada se explica como ensayo; no acredita adecuación física real. La falta de
datos no se convierte en menor talento ni el número de participaciones suma puntos.
Las comprobaciones no crean tareas automáticamente: el técnico decide el plan.

En el historial de resultados hay una tabla con las cuatro regatas de cada bloque,
sus fechas, puestos y pertenencia al par anterior o reciente. Las explicaciones
se recalculan con los filtros y no se guardan como etiquetas permanentes.
No se cambia el índice, no se añaden tablas y no se modifican resultados o decisiones
de identidad. Se mantiene una sola consulta para el listado y otra para cargar
las evidencias de las propuestas; no se consultan fichas individualmente por tarjeta.

## Evidencias en pantalla

La ficha abre con **Resumen de trayectoria**. Las tarjetas por clase muestran
primera y última regata conocida, número de regatas distintas, años naturales
con resultados, puestos registrados y mejores resultados nacionales e
internacionales. Los plazos por límite de clase y categoría Sub seleccionada se
presentan por separado y marcan cuándo utilizan un nacimiento simulado.

La línea temporal sitúa en carriles las primeras regatas, top 10 nacionales e
internacionales, mediciones e informes técnicos. Permite ampliar y desplazar
fechas, filtrar por año/clase/tipo y consultar el detalle de cada hito. Puede
incluir también las restantes regatas. Las mediciones y los informes permanecen
como contexto del deportista al filtrar clases; no se atribuyen a una embarcación
sin evidencia. Las fechas deportivas son las de inicio de la regata.

Una clase sin resultados solo muestra el inicio de su unidad, expresamente
identificado como «sin regatas». No se mezclan las dos referencias para calcular
experiencia. Tampoco se dibujan bandas de actividad continua ni flechas de
abandono: una primera participación en otra clase no demuestra dejar la anterior.
Se deduplican competiciones de varias unidades, conservando el mejor puesto de
la ficha, igual que en el índice. Los registros futuros quedan fuera del resumen.

Este resumen utiliza todo el contenido de la ficha hasta la consulta, con filtros
visuales propios. Los filtros del índice siguen aplicándose a la pestaña de
resultados. El detalle de equipos pasa a un desplegable en el resumen; no se
añade una quinta pestaña. No se crean datos ni nuevas consultas para el gráfico.

Las tarjetas muestran el índice, top 10 y cambios de puesto que respaldan el
seguimiento. La ficha añade un gráfico de puestos por fecha, con una única
clase y nivel a la vez. El primer puesto aparece arriba, los puntos identifican
las regatas registradas y no se suman puntos netos entre eventos.

Las edades simuladas se identifican en las tarjetas y la ficha. Las propuestas
olímpicas las separan de los grupos de edad verificada y recuerdan que requieren
confirmación antes de valorar una convocatoria real. Las edades ficticias solo
sirven para probar el comportamiento de los filtros y visualizaciones.

Esta entrega no crea probabilidades de éxito ni convocatorias automáticas. Para evaluar un detector de talento
harán falta nacimientos y otras observaciones verificadas, historial suficiente
y una validación con resultados posteriores que no se hayan usado al calcular
las señales.

## Completar los perfiles prioritarios

Las tarjetas indican qué datos faltan. Desde la ficha, el editor puede abrir
directamente la edición de datos, un registro antropométrico o un informe técnico
para ese deportista, sin buscarlo de nuevo entre los primeros 500 nombres.
No se escriben datos hasta guardar el formulario correspondiente. Los permisos
de consulta se mantienen sin acceso a esas acciones de edición.

La medición utilizada prioriza registros no simulados y, dentro del mismo origen,
la última por fecha e identificador hasta la fecha de consulta. Si esa medición no tiene altura, no se toma silenciosamente una altura
de un registro anterior. Los informes futuros tampoco completan una ficha en una
consulta histórica. Tener un informe o medición no garantiza su calidad o vigencia:
el técnico debe revisar sus fechas y contenido.
La [antropometría ficticia de prueba](antropometria_simulada.md) se identifica
expresamente y mantiene pendiente la obtención de medidas reales.

## Propuestas de patrones y tripulantes

Para patrones se mantiene el índice de resultados como criterio principal, por
clase de procedencia y cohorte de dos años. No se cambia su fórmula ni se divide
por los años de experiencia observada.

Para tripulantes se utiliza exclusivamente la altura de las filas T de la tabla
aportada por el responsable del proyecto:

| Embarcación | Sexo | Mínima cm | Recomendada cm | Altura que suma cm |
| --- | --- | ---: | ---: | ---: |
| 49er | Masculino | 178 | >182 | >186 |
| 49erFX | Femenino | 170 | >174 | >178 |
| 470 | Masculino | 177 | >181 | >184 |
| 470 | Femenino | 174 | >177 | >180 |
| Nacra 17 | Masculino | 176 | >180 | >185 |
| Nacra 17 | Femenino | 174 | >177 | >180 |

La mínima es inclusiva. Los dos umbrales con `>` son estrictos: exactamente
182 cm en 49er masculino corresponde a mínima, y exactamente 186 a recomendada.
El orden prioriza altura que suma, recomendada y mínima; dentro de cada franja,
sexo y cohorte se utiliza el índice de resultados. No se puntúan centímetros
adicionales dentro de una franja. No se utilizan pesos, envergadura ni alturas
de patrones de esa tabla. Es una referencia del proyecto, no una regla oficial
de elegibilidad ni una predicción validada de talento.

Cada tripulante aparece una vez, reuniendo las clases de procedencia elegidas.
Por defecto se permiten posibles cambios de puesto; el técnico puede exigir
experiencia registrada como tripulante. También se permiten perfiles sin
resultados en el periodo si tienen resultados históricos en esas clases, con
el índice mostrado como «Sin resultados». No se inventan participaciones. Las
personas que nunca tienen resultados en las clases seleccionadas no entran en
esta búsqueda basada en el archivo deportivo.

Sin altura o sexo no se atribuye una franja física; el perfil queda pendiente.
Estar por debajo de la mínima requiere revisión y no supone una exclusión
definitiva. Las edades simuladas siguen agrupadas por separado y requieren
verificación antes de tomar una decisión real. En 470 y Nacra 17 se estudian
puestos individuales para eventos mixtos, sin formar parejas automáticamente.

## Experiencia y tiempo restante

La ficha y las propuestas muestran la primera y última regata conocida por
clase y el tiempo desde el primer registro. La ficha incluye también el número
de años naturales distintos con resultados. El primer registro es un mínimo
documentado de experiencia, no la fecha real de inicio ni una prueba de actividad
continua. Las propuestas consultan todo el historial anterior a su fecha de
evaluación para este contexto, aunque el índice se limite a un periodo menor.

Se muestran por separado:

- **Límite de clase configurado:** Optimist, 31 de diciembre del año que cumple
  15; ILCA 4, 31 de diciembre del año que cumple 17. El rango habitual 15–18
  de 420 no genera un cierre obligatorio. Sin límite definido no se inventa uno.
- **Categoría Sub elegida:** final del año anterior a cumplir N para SubN,
  con opciones Sub17, Sub19, Sub21 y Sub23. Es una convención de año natural
  para la exploración, que debe contrastarse con el anuncio de cada convocatoria.

Los años naturales restantes incluyen el actual; cero indica plazo finalizado.
En propuestas se filtran quienes ya terminaron la categoría Sub elegida; sin
nacimiento permanecen pendientes. Con nacimiento simulado los plazos y filtros
son de ensayo, no una comprobación de elegibilidad real. Sin nacimiento no se
calculan fechas límite. Esta consulta no modifica ni cierra unidades competitivas.
