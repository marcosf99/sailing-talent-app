# Talla de camiseta

El atributo opcional `registro_antropometrico.talla_camiseta` es un `VARCHAR(20)`.
Admite tallas de adulto o infantiles, por ejemplo `M`, `XL` o `12 AÑOS`, sin
imponer equivalencias entre marcas. La aplicación elimina espacios exteriores
y guarda el texto en mayúsculas; un campo vacío se guarda como NULL.

La talla se registra con la fecha de medición y se ve en el historial de
Registros antropométricos y en la ficha individual. No se convierte en un
indicador numérico ni se representa en las gráficas de evolución.
Se puede guardar una talla sin introducir otras medidas. Las comprobaciones
de duplicados incluyen la talla junto con las medidas y la fecha.

Antes de desplegar esta versión, ejecutar en cada base utilizada:

```sql
\i sql/migrations/004_talla_camiseta.sql
```

En el SQL Editor de Supabase se pega y ejecuta el contenido de ese archivo,
sin la orden `\i`. La migración es aditiva y se puede repetir; las filas previas
se conservan con talla NULL. El script de creación de tablas ya incluye el campo.
