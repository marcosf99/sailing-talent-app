# Índice de resultados deportivos

Versión: `regularidad_70_30_top10_v1`, acordada el 15 de diciembre de 2026.

El índice ordena las evidencias deportivas registradas en Sailing Talent. Combina
un resultado destacado con el rendimiento medio y favorece los top 10. No se
construye sumando participaciones y no constituye un modelo validado de talento.
Esta versión sustituye el cálculo anterior limitado a los tres mejores resultados.

## Valor de cada resultado

Para cada competición se utiliza el puesto general publicado:

```text
valor = peso del nivel × coeficiente de clase × refuerzo / raíz cuadrada del puesto
```

| Nivel | Peso |
|---|---:|
| Internacional | 1.000 |
| Nacional | 100 |
| Autonómico | 10 |

| Clase | Coeficiente |
|---|---:|
| Optimist | 1 |
| ILCA 4 | 1,5 |
| 420 y 29er | 2 |
| ILCA 6, ILCA 7, 470, 49er, 49erFX y Nacra 17 | 3 |
| Otras clases sin coeficiente específico | 1 |

Los coeficientes de clase son una decisión inicial del proyecto para dar mayor
peso a etapas posteriores. No se calculan a partir de la edad individual.

El refuerzo es **1,25 para los puestos 1 a 10, ambos incluidos, en nacionales e
internacionales**. En los demás casos es 1, también en los autonómicos. A igual
clase y puesto, el peso internacional es diez veces el nacional. No se utilizan
los puntos netos publicados por distintas regatas como una escala comparable.
Un puesto ausente o no positivo, o un nivel desconocido, no genera puntuación.

## Resultados utilizados y fórmula final

1. Se aplican las clases y el periodo de resultados seleccionados, incluyendo
   las fechas inicial y final del intervalo. Se excluyen eventos posteriores a
   la fecha de consulta. Sin periodo inicial se utiliza todo el historial.
2. Cada competición cuenta una vez por deportista. Si aparece mediante varias
   unidades, se conserva el mejor puesto general de esa competición. En dobles,
   ambos miembros reciben el mismo resultado del equipo.
3. Si hay algún resultado válido nacional o internacional, se utilizan **todos
   los resultados válidos de esos dos niveles** dentro de la selección. Los
   autonómicos siguen visibles en el historial y los recuentos, con aportación cero.
4. Si no hay nacionales o internacionales válidos, se utilizan los autonómicos
   como referencia. Si tampoco hay resultados válidos, el índice es cero.
5. Se calcula:

```text
media = suma de los valores utilizados / número de resultados utilizados
índice = 0,70 × mejor valor utilizado + 0,30 × media
```

Una única participación produce un índice igual al valor de ese resultado.
Varias participaciones de idéntico valor producen el mismo índice. Añadir un
resultado por debajo de la media puede reducirlo; un rendimiento más regular y
alto puede mejorarlo. La media incluye el cuarto resultado y los siguientes,
sin un límite de tres ni una bonificación por cantidad de participaciones.

El número de resultados valorados es un dato de contexto para interpretar la
solidez del historial. Actualmente no se exige una muestra mínima.

## Ejemplo completo

Un regatista tiene estos tres resultados en 420 y en el periodo elegido:

| Resultado | Cálculo del valor | Valor |
|---|---|---:|
| 4.º internacional | 1.000 × 2 × 1,25 / √4 | 1.250 |
| 1.º nacional | 100 × 2 × 1,25 / √1 | 250 |
| 9.º nacional | 100 × 2 × 1,25 / √9 | 83,333333… |

La media es 527,777777… y el índice es:

```text
0,70 × 1.250 + 0,30 × 527,777777… = 1.033,333333…
```

La ficha muestra **1.033,33**. La aportación de cada evento se obtiene sumando:

- Componente de mejor resultado: 70 % de su valor solo para el mejor evento.
- Componente de media: 30 % de su valor dividido entre los tres eventos utilizados.

Las aportaciones del ejemplo son 1.000, 25 y 8,333333…; su suma reproduce el índice.
Se conserva toda la precisión durante el cálculo y se muestran dos decimales.
Por ello, la suma manual de cantidades ya redondeadas puede diferir en un céntimo.

## Presentación, filtros y empates

Las tarjetas muestran el índice. El apartado **Desglose del índice de resultados**
de la ficha explica el mejor valor y la media y muestra cada competición, fecha,
clase, nivel, puesto, peso, coeficiente, refuerzo y aportación. Las filas que no
intervienen se identifican con «En el índice: No» y aportación cero.

El desglose respeta el periodo y las clases de la búsqueda; el resto del historial
individual se conserva completo hasta la fecha de consulta. El filtro multiclase
AND acredita la trayectoria en todas las clases usando todo el historial; es una
comprobación distinta del intervalo empleado para puntuar.

Para ordenar la consulta se compara el índice con precisión completa, después
el mejor valor individual, los mejores puestos internacional, nacional y
autonómico y la fecha más reciente. Un identificador estable resuelve los empates
persistentes sin atribuirles significado deportivo. Dos valores mostrados con dos
decimales pueden diferir en las cifras utilizadas para ordenar.

En propuestas de transición olímpica se usa la misma fórmula dentro de cada
grupo de clase de procedencia y franja de edad. Sus desempates emplean el mejor
valor, la fecha más reciente y el identificador estable. Los grupos se mantienen
separados; la puntuación no decide automáticamente una convocatoria.

## Límites e implementación

El índice no ajusta por edad, sexo, tamaño de flota, calidad de rivales,
antigüedad dentro del intervalo ni oportunidades de competir. Una trayectoria
con muchas pruebas de distinto nivel puede modificar la media: no debe
interpretarse como una medida independiente de su contexto. Los datos ausentes
no se sustituyen por resultados, fechas de nacimiento ni edades inventadas.

Los parámetros y el desglose se concentran en `services/indice_resultados.py`.
`services/seguimiento.py` aplica la fórmula en SQL antes del límite de perfiles;
`services/convocatorias.py` reutiliza el cálculo para las propuestas. El índice
se deriva de los resultados existentes: no requiere una columna ni migración.
La versión del índice forma parte de la clave de las lecturas de exploración
para evitar reutilizar puntuaciones de una fórmula anterior.

Las pruebas `test_indice_resultados.py` y `test_seguimiento.py` comprueban pesos,
top 10, ausencia de premio por acumulación, participación de todos los resultados,
filtros, deduplicación y coincidencia entre SQL, desglose y propuestas.
`test_consulta_interfaz.py` comprueba la presentación de las aportaciones y el periodo.
