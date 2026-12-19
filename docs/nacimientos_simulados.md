# Nacimientos simulados para pruebas

La asignación autorizada tras la carga de 25/26 completa las fechas ausentes
con datos ficticios. **No son fechas verificadas ni estimaciones de las edades
reales de estas personas.** Los meses y días se generan, no se deducen del PDF.

Cada ficha afectada tiene `deportista.fecha_nacimiento_simulada = TRUE`.
La interfaz muestra un aviso común cuando hay fechas simuladas. El cotejo
automático de identidades ignora esas fechas como evidencia de coincidencia.
Las altas normales conservan el valor `FALSE`. La migración 008 añade la marca
y un disparador: al cambiar posteriormente la fecha de nacimiento se elimina
automáticamente su marca de simulación. Para confirmar una fecha real que
casualmente sea idéntica a la simulada hay que desmarcarla expresamente.

## Criterios de la versión 1

- Se conservan las fechas ya registradas. En esta primera ejecución las 1.538
  fichas estaban sin fecha y todas disponían de resultados.
- Se calcula una única fecha compatible con toda la trayectoria confirmada.
  Se usan las categorías numéricas explícitas `U`, `Sub`, `Sots`, `S`, `Under`
  y los títulos con edad explícita. Las etiquetas recortadas o sin significado
  inequívoco no aportan una edad.
- Una categoría sub-N exige un año de nacimiento posterior al año de la regata
  menos N. Las pruebas dobles aplican el límite a los dos miembros.
- Se respetan los límites del proyecto: Optimist hasta el 31 de diciembre del
  año de los 15 e ILCA 4 hasta el del año de los 17. Las fechas nunca son futuras
  ni posteriores a la primera regata.
- Se distinguen las categorías ILCA Master (45–54) y Grand Master (55–64), por
  edad al inicio, del conjunto juvenil. Referencia:
  https://events.ilcasailing.org/public/site/faq/sailor
- Dentro de los límites anteriores, la primera clase sirve de supuesto práctico
  para construir un conjunto de pruebas: Optimist 8–15 años; ILCA 4 11–17;
  420 y 29er 12–20; ILCA 6 13–25; ILCA 7 15–35; 470 y 49er 16–35.
  **Estos intervalos no son reglas de elegibilidad ni edades ideales.**
- Si la evidencia exige ampliar ese supuesto práctico se conserva la evidencia:
  las edades máster mantienen su intervalo publicado y una aparición juvenil
  temprana amplía lo mínimo necesario el rango de edad. Diez fichas necesitaron
  esta ampliación: siete máster y tres apariciones tempranas.
- La fecha dentro del intervalo se obtiene de una semilla reproducible de la
  versión y del identificador de ficha. No intervienen el nombre, sexo, club,
  nivel deportivo, puntos ni puestos. Cambiar el orden de las regatas no cambia
  la fecha. Una contradicción entre límites explícitos detiene esa asignación.

## Aplicación y conservación

El ensayo se hace en PostgreSQL temporal a partir de una copia completa. La
escritura real es atómica, comprueba que la base no haya cambiado y conserva
clubes, federaciones, resultados, identidades y revisiones. Solo se modifican
las fechas, sus marcas y los cierres vencidos de Optimist e ILCA 4 que permite
el servicio existente de límites de edad. No se cierran unidades con resultados
posteriores a su límite.

La copia previa, el plan por ficha con intervalos y evidencias, los cierres y
las verificaciones se guardan fuera de Git en `.local/nacimientos_simulados/`.
No se ejecuta una restauración automática. Para retirar la simulación deben
comprobarse las fechas vigentes y los cierres antes de restaurar los anteriores,
sin sobrescribir correcciones reales posteriores.

## Alcance de las pruebas

Sirve para probar filtros por edad, cohortes, gráficas, cierres y propuestas de
transición. **No valida la capacidad predictiva de un detector de talento** ni
permite sacar conclusiones sobre el desarrollo real de los regatistas. Las
comparaciones por edad y maduración requieren nacimientos verificados. Las
fechas ficticias tampoco deben tratarse como evidencia para resolver identidades.
