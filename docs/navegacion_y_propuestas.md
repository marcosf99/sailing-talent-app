# Navegación por tareas y propuestas olímpicas

## Entradas de la aplicación

- **Inicio:** pantalla inicial con accesos y una explicación breve de cada tarea.
- **Regatistas:** buscar una persona o explorar su trayectoria deportiva.
- **Seguimiento:** revisiones, prioridades y planes con próxima acción.
- **Transición olímpica:** sección propia con Buscar candidatos olímpicos y
  Comparar regatistas. La segunda es comparación libre para quienes ya saben
  a quién estudiar; no se oculta dentro de un selector de modo en otra pantalla.
- **Gestión deportiva y Clasificaciones:** conservan sus tareas y permisos.

La pantalla de autenticación sigue sin navegación de la aplicación. Las cuentas
de consulta acceden a inicio, fichas, seguimiento y transición; las operaciones
de gestión y guardado siguen reservadas a editores. Inicio solo presenta accesos,
sin cargar un listado de regatistas ni nuevas estadísticas.

## Preparar y explorar propuestas

1. Elegir destino mediante seis botones de embarcación y seleccionar el puesto.
2. Revisar fecha y periodo. Procedencias y criterios de edad/experiencia quedan
   en apartados desplegables. Buscar candidatos aplica los criterios y repliega
   la configuración. La fecha inicial corresponde a la fecha de consulta de la
   app, no a una última regata implícita; se usa todo el historial por defecto.
3. Explorar la vista compacta o elegir Tarjetas. El objetivo, sexo, procedencias, fecha, periodo, rango
   de edad y requisito de puesto aplicados permanecen visibles como contexto.

Para 470, 49er y 49erFX se seleccionan por defecto **420 y 29er**, tanto para
patrones como para tripulantes, siempre que figuren en el catálogo. Las clases
olímpicas siguen disponibles para seleccionarlas manualmente; no se incluyen
automáticamente como procedencias de esos tres destinos.

Se mantiene la consulta y el algoritmo de propuestas existentes. Se conserva
el orden dentro de cada grupo comparable y la separación de edades simuladas.
No se construye una clasificación global entre clases, edades o franjas físicas.
Los datos simulados y las necesidades de verificación continúan identificados.

Por defecto se muestran todos los estados, evitando una pestaña aparentemente
vacía cuando casi todos los perfiles necesitan confirmar datos. Se puede filtrar
Para observación o Datos por confirmar y buscar por nombre, apellidos o club.
Se elige un grupo de procedencia/edad para patrones o altura/sexo/edad para
tripulantes. Los contadores distinguen regatistas únicos y perfiles por confirmar:
un patrón puede aparecer en más de una procedencia.

La paginación muestra 3, 6, 9 o 12 perfiles por página y permite recorrer todos
los candidatos de cada grupo, en lugar de ocultar los que excedan un cupo. Las
tarjetas presentan el motivo principal, índice o franja física y datos pendientes.
Ver perfil abre un único detalle bajo la tabla o tarjetas, con experiencia, plazos,
evidencias y accesos a la ficha completa y al seguimiento del regatista.

## Vista compacta

Es la presentación inicial y muestra una fila por candidato del grupo y página
seleccionados. Incluye edad (con aviso de simulación), índice, progresión de puestos,
experiencia registrada, procedencia, club y comprobaciones pendientes. Para tripulantes
sitúa antes del índice la altura, franja de referencia, origen real/simulado y fecha
de medición. La ausencia de medidas o resultados no se presenta como cero.
«Mostrar más datos en la tabla» añade roles registrados, estado, número de regatas
y última regata. No recalcula ni modifica el orden deportivo o las propuestas.

Solo las casillas «Comparar» son editables. Se marcan los candidatos y se pulsa
«Aplicar selección» para actualizar la lista. Las personas de otras páginas o
grupos se conservan; desmarcar retira únicamente las de la página visible. Si el
total supera tres, se explica el límite y no se aplica ninguna parte del cambio.
La identidad se conserva por identificador y procedencia, sin depender del nombre
ni de la posición de la fila. Un mismo deportista no se duplica entre procedencias.

El selector «Perfil para consultar» y «Ver perfil seleccionado» abren las mismas
evidencias, motivos y accesos de la vista de tarjetas, sin cargar comparaciones
hasta que el usuario las solicita. Cambiar de presentación conserva la lista y
los filtros; las casillas se sincronizan con los cambios hechos desde las tarjetas.
Las ediciones sin aplicar no constituyen una selección guardada: se deben aplicar
antes de cambiar de página, grupo, presentación o datos visibles de la tabla.

## Lista para comparar

Cada tarjeta tiene Añadir a comparación o Quitar de comparación; la vista compacta
ofrece casillas y Aplicar selección. Se permiten
hasta tres personas, sin duplicarlas por varias procedencias. La lista se
conserva al cambiar de grupo, estado, búsqueda o página, y al cambiar únicamente
el tamaño de página. Guarda la procedencia desde la que se eligió al regatista.
Aplicar un objetivo o criterios deportivos distintos reinicia la lista; dejar
fuera de la consulta un perfil que ya no existe también lo retira.

La comparación se abre explícitamente con al menos dos seleccionados y presenta
cuatro apartados: Vista general, Resultados, Antropometría e Informes. La vista
general presenta diferencias respecto a un regatista de referencia, compartida
con la comparación libre. No dispara las lecturas de
comparación con cada clic de selección. Sus criterios deportivos, referencias
físicas y reglas de procedencia simulada se mantienen sin cambios.

La lista es temporal, pertenece a la sesión y no equivale a una convocatoria
guardada. Cambiar de proveedor o cerrar sesión retira su estado. Abrir la ficha
o el seguimiento usa la identidad exacta y evita depender de una búsqueda
limitada a los primeros nombres del catálogo. Abrir seguimiento no crea por sí
solo un plan ni guarda ninguna decisión.

No se modifica el esquema ni se escriben datos para esta reorganización visual.
