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

## Criterios de la versión actual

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
  29er 12–20; ILCA 6 13–25; ILCA 7 15–35; 470 y 49er 16–35.
  Cuando hay trayectoria en **420**, se prioriza el rango habitual **15–18 años
  durante esa etapa**, tomando la primera y última regata de 420 como referencias.
  La fecha no se elige únicamente a partir de una aparición anterior en Optimist.
  **Estos intervalos no son reglas de elegibilidad ni edades ideales.**
- Si la evidencia exige ampliar ese supuesto práctico se conserva la evidencia:
  las edades máster mantienen su intervalo publicado y una aparición juvenil
  temprana amplía lo mínimo necesario el rango de edad. Una trayectoria larga en
  420 puede contener participaciones fuera de 15–18: se registra la excepción,
  no se convierte ese rango habitual en una prohibición real de competir.
- La fecha dentro del intervalo se obtiene de una semilla reproducible de la
  versión y del identificador de ficha. No intervienen el nombre, sexo, club,
  nivel deportivo, puntos ni puestos. Cambiar el orden de las regatas no cambia
  la fecha. Una contradicción entre límites explícitos detiene esa asignación.
- Una edad aportada por el usuario se utiliza con su fecha de referencia para
  acotar el nacimiento. Conocer la edad no identifica el día y mes reales:
  la fecha completa obtenida sigue marcada como simulada.

La versión inicial usaba 12–20 años para una primera clase 420 y podía elegir
la fecha solo a partir de Optimist. La versión `nacimientos_sinteticos_v2_420`
corrige ese criterio. Al revisar los datos existentes se conservan las fechas
verificadas y las simuladas que ya encajan en el intervalo corregido; no se
vuelve a sortear la fecha de todos los regatistas.

## Aplicación y conservación

El ensayo se hace en PostgreSQL temporal a partir de una copia completa. La
escritura real es atómica, comprueba que la base no haya cambiado y conserva
clubes, federaciones, resultados, identidades y revisiones. Solo se modifican
las fechas, sus marcas y los cierres vencidos de Optimist e ILCA 4 que permite
el servicio existente de límites de edad. No se cierran unidades con resultados
posteriores a su límite.

La copia previa, el plan por ficha con intervalos y evidencias, los cierres y
las verificaciones se guardan fuera de Git en `.local/nacimientos_simulados/`.
La revisión de 420 conserva su propia copia y plan en
`.local/nacimientos_420_v2/`. Antes de recalcular cierres, solo se revierten los
producidos por la simulación anterior si sus fechas, composición y demás datos
siguen coincidiendo con el registro de esa operación. Los cierres modificados
posteriormente por el usuario se conservan.
No se ejecuta una restauración automática. Para retirar la simulación deben
comprobarse las fechas vigentes y los cierres antes de restaurar los anteriores,
sin sobrescribir correcciones reales posteriores.

## Alcance de las pruebas

Sirve para probar filtros por edad, cohortes, gráficas, cierres y propuestas de
transición. **No valida la capacidad predictiva de un detector de talento** ni
permite sacar conclusiones sobre el desarrollo real de los regatistas. Las
comparaciones por edad y maduración requieren nacimientos verificados. Las
fechas ficticias tampoco deben tratarse como evidencia para resolver identidades.
