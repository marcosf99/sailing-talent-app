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
  recientes y las dos anteriores, siempre de la misma clase y nivel.

Los objetivos se aplican en la base de datos **antes** de ordenar y limitar a
los doce perfiles que se presentan. La consulta continúa siendo una sola
operación, sin consultas individuales por tarjeta. Los objetivos pueden usarse
sin elegir una clase; la selección de varias clases mantiene el AND histórico.

## Cómo se describe la mejora

Se deduplican las unidades de una misma competición por deportista y se conserva
el mejor puesto publicado, igual que en el índice existente. Dentro del periodo
se seleccionan los cuatro resultados más recientes con puesto positivo de cada
combinación deportista, clase y nivel. Las fechas de las dos regatas recientes
deben ser posteriores a las de las dos anteriores: un orden técnico entre cuatro
resultados del mismo día no constituye una mejora.

`mejora_puestos = media de los dos puestos anteriores − media de los dos recientes`

Un valor positivo indica mejor puesto medio. Si hay varias series comparables
se presenta la de fecha más reciente; en empate, internacional, nacional y
autonómico, y finalmente clase. No se busca retrospectivamente la mayor mejora
para presentar solo una evolución favorable. Sin cuatro resultados válidos no
se atribuye esta señal, aunque el historial siga siendo consultable.

Este indicador **no modifica el índice de resultados** ni normaliza por tamaño
de flota, nivel de rivales, meteorología o formato de campeonato. Por tanto,
describe puestos y ayuda a elegir qué trayectorias revisar; no demuestra
progresión técnica ni predice talento. Una serie incompleta o con tres resultados
no equivale a falta de potencial.

## Evidencias en pantalla

Las tarjetas muestran el índice, top 10 y cambios de puesto que respaldan el
seguimiento. La ficha añade un gráfico de puestos por fecha, con una única
clase y nivel a la vez. El primer puesto aparece arriba, los puntos identifican
las regatas registradas y no se suman puntos netos entre eventos.

Las edades simuladas se identifican en las tarjetas y la ficha. Las propuestas
olímpicas las separan de los grupos de edad verificada y recuerdan que requieren
confirmación antes de valorar una convocatoria real. Las edades ficticias solo
sirven para probar el comportamiento de los filtros y visualizaciones.

Esta entrega no crea probabilidades de éxito, edades ideales, rangos físicos
de selección ni convocatorias automáticas. Para evaluar un detector de talento
harán falta nacimientos y otras observaciones verificadas, historial suficiente
y una validación con resultados posteriores que no se hayan usado al calcular
las señales.
