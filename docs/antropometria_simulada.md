# Antropometría ficticia para pruebas

La carga autorizada del 22/12/2026 añade **7.685 registros** a **1.537 regatistas**,
cinco por persona entre su primera regata conocida y la fecha del ensayo.
Se conserva el único registro previo: las 1.538 fichas tienen ahora al menos una
medición. No cambia ninguno de los 4.700 resultados ni las identidades,
programas, seguimientos, clubes o federaciones. La aplicación comprueba esos
datos contra la copia previa antes y después de la carga.

**Ningún valor generado describe el físico real de la persona ni permite una
decisión deportiva real.** El crecimiento y los rangos que se usan a continuación
son convenciones artificiales para probar pantallas, filtros y gráficos. No son
curvas fisiológicas, estimaciones clínicas ni medidas ideales de selección.

## Generación

`services/antropometria_simulada.py`, versión `antropometria_demo_v1`, utiliza
una semilla estable por identificador. No utiliza nombre, club, clase, resultados,
puestos ni el índice deportivo para asignar el físico. Usa el sexo que ya consta
en la ficha, sin inferirlo cuando falta. Los rangos finales del ensayo son
166–198 cm para masculino, 154–184 para femenino y 158–196 cuando falta sexo.
Son rangos de demostración, no criterios de inclusión.

La altura ficticia se aproxima progresivamente al valor final con un factor
entre 0,75 y 1 en las edades de ensayo 8–19; a partir de ahí queda estable. El
peso usa otro valor final independiente y un factor 0,45–1. La envergadura guarda
una diferencia fija escalada con la altura. El porcentaje graso ficticio es
constante por persona y la talla de camiseta es un ejemplo derivado de altura.
No se busca mejorar las cifras de quienes tienen buenos resultados ni garantizar
que alcancen una referencia de tripulante.

Las fechas no son futuras ni anteriores al nacimiento registrado. Sin primera
regata se usan dos años de ensayo; sin nacimiento, valores adultos constantes
sin atribuir una edad. Periodos inferiores a cinco días producen menos de cinco
registros, sin repetir fechas. La carga actual tiene registros desde 05/02/2022
hasta 22/12/2026. Se omite por completo cualquier ficha que ya tenga mediciones,
sean simuladas o no, para conservar los historiales existentes.

## Marca y uso en la aplicación

La migración 011 añade `registro_antropometrico.simulado`, por defecto FALSE.
Cada inserción del generador lleva TRUE. Las altas normales siguen creando
registros sin marca, aunque coincidan sus valores con una medición simulada.

- Tablas, fichas, curvas físicas, comparación y línea temporal identifican las
  mediciones ficticias. Los gráficos indican el origen en el detalle del punto.
- En las cifras resumidas y las propuestas se prefiere una medición no simulada,
  aunque haya una simulada posterior. Entre registros del mismo origen se usa
  la fecha y después el identificador, sin rellenar valores parciales ausentes.
- En curvas del mismo día/indicador se prefiere el registro no simulado y después
  el último identificador; el historial completo conserva todos los registros.
- Una altura simulada permite ensayar franjas de tripulantes, pero deja la
  propuesta «Por confirmar». No completa la prioridad de conseguir antropometría
  real en las fichas con resultados interesantes.
- Una medición sin marca significa que fue registrada por el usuario; no prueba
  que se haya auditado su exactitud, antigüedad o procedencia.

## Copia, plan y repetición segura

`tools/simular_antropometria.py` guarda antes una copia comprimida de las tablas
públicas, sus huellas y el plan en `.local/antropometria_demo_v1/`. Esa carpeta es
privada, está fuera de Git y no contiene las contraseñas de configuración.
`aplicado.json` contiene los identificadores exactos creados para poder revisar
una retirada futura limitada a esos registros y a su marca de simulación.

Sin `--aplicar`, el comando solo prepara y valida el plan. Con `--aplicar`, usa
una transacción, comprueba que la copia siga vigente, conserva registros previos
y verifica que todas las demás tablas queden idénticas. Si cambia la base desde
la planificación, aborta sin guardar. Las inserciones se agrupan en lotes de 500.
Repetir el comando sobre un plan ya aplicado no vuelve a insertar sus registros.
El generador puro también omite cualquier ficha con historial previo.

No se han creado informes técnicos ficticios ni decisiones de convocatoria.
