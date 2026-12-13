# Modelo federativo y programas de tecnificación

La entidad general `federacion` sustituye a `federacion_autonomica`. Conserva
`id_federacion` y todas sus columnas anteriores y añade `siglas` (opcional) y
`ambito` (`Autonomico` o `Nacional`). No hay jerarquía entre federaciones. La
comunidad autónoma puede ser NULL, como corresponde a la RFEV.

El catálogo `sql/catalogos/federaciones_completas.sql` recoge las 18 territoriales
del [directorio de la RFEV](https://rfev.es/autonomicas/) y la RFEV nacional.
No se añade una federación de La Rioja que no figura en ese directorio. Se
conservan las denominaciones existentes y se evita duplicar por territorio.
No se inventan contactos, dirigentes ni siglas de las territoriales.

`programa_tecnificacion` corresponde a la entidad del JSON entregado:

- `programa_id`: identificador propio.
- `nombre`, `nivel`, `fecha_inicio`, `fecha_fin` opcional y `descripcion` opcional.
- `federacion_id`: FK obligatoria a `federacion.id_federacion`.
- `clase_id`: FK obligatoria a `clase.id_clase`.
- `tecnico_id`: FK obligatoria a `tecnico.dni`, el identificador que ya utiliza la aplicación.

Cada programa tiene una federación, una clase y un responsable. Cada una de esas
entidades puede estar asociada a varios programas. El técnico representa al
responsable actual; no se ha inventado un historial de responsables.

`pertenencia_programa` contiene `pertenencia_id`, las FK obligatorias `programa_id`
y `deportista_id` (a `deportista.dni`), `fecha_inicio`, `fecha_fin` opcional y
`motivo_salida` opcional. Una misma persona puede tener varios periodos en el mismo
programa y pertenecer simultáneamente a programas distintos. La combinación de
persona, programa y fecha de inicio no puede repetirse. Las fechas finales no
pueden preceder a las iniciales. Ambas tablas tienen RLS activado sin políticas
públicas; las operaciones del servidor usan sus credenciales privadas.

## Bases existentes

1. Hacer una copia verificada de datos, catálogos y secuencias.
2. Ejecutar `sql/migrations/005_programas_tecnificacion.sql`.
3. Ejecutar `sql/catalogos/federaciones_completas.sql`.
4. Verificar que todas las filas anteriores se conservan, incluidos IDs y FK.
5. Desplegar la aplicación que consulta `federacion`.

La migración no borra filas. El renombrado actualiza automáticamente las FK
existentes. Una vista `federacion_autonomica` con `security_invoker` mantiene
las consultas de versiones anteriores durante el despliegue; no es una segunda
tabla de federaciones. Requiere PostgreSQL 15 o posterior.

`tools/migrar_programas.py --backup /ruta/copia` comprueba la copia y el estado
actual. Solo añade `--aplicar` para ejecutar la migración en Supabase, dentro de
una transacción, y verificar que se conserva cada columna y fila original.
Se interrumpe si los datos han cambiado desde la copia. No actúa sobre Cloud SQL.

## Base nueva

Ejecutar `sql/create_tables.sql` y el catálogo completo de federaciones antes
de cargar clubes. Si se usa `sql/sample_data.sql` como semilla inicial, ejecutarlo
antes del catálogo completo: incluye siete federaciones, clubes y clases de
ejemplo, y el catálogo completa después las federaciones que faltan. No volver
a ejecutar esa semilla sobre una base ya poblada. Los scripts de catálogo de
clubes y datos de prueba consultan ahora la tabla `federacion`. Las migraciones
históricas no se reescriben.

La migración deja vacías las tablas de programas y pertenencias: no atribuye
programas a deportistas ni crea datos ficticios. Los clubes, alias, resultados
y documentos no se eliminan.

## Pantalla de gestión

Los usuarios con permiso de edición encuentran **Programas de tecnificación**
en **Gestión deportiva**. El perfil de consulta no tiene acceso a esta pantalla.

- **Crear programa**: nombre, federación (incluida la RFEV), clase, técnico
  responsable, nivel, fecha de inicio, cierre opcional y descripción.
- **Gestionar programa → Datos y técnico responsable**: modificar todos esos
  campos o asignar otro responsable existente. Solo hay un responsable por
  programa, tal como establece el modelo; cambiarlo no crea un historial de
  entrenadores ni da de alta una nueva ficha de técnico.
- **Deportistas del programa**: consultar el historial de pertenencias y buscar
  una ficha existente para incorporarla con sus fechas. La persona puede tener
  otros programas simultáneos, pero no periodos solapados dentro del mismo.
- **Editar las fechas de pertenencia**: cerrar un periodo, corregir sus fechas
  o registrar un motivo de salida, conservando el historial de reincorporaciones.

El periodo de pertenencia debe quedar dentro de las fechas del programa y no
puede comenzar antes del nacimiento del deportista. El cierre de un programa no
modifica silenciosamente las pertenencias: hay que marcar **Cerrar también las
pertenencias abiertas** para terminarlas en esa misma fecha. Los periodos ya
cerrados se conservan; si alguno queda fuera de las nuevas fechas, se identifica
al deportista y no se guarda ninguna parte del cambio.

Las escrituras se hacen al pulsar Guardar, en transacciones, con bloqueo del
programa y control de cambios concurrentes. **Recargar programas** descarta la
versión anterior del formulario y permite revisar los datos actualizados.
