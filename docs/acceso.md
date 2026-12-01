# Acceso a Sailing Talent

La aplicación exige usuario y contraseña antes de consultar la base de datos. No hay un modo público ni una contraseña predeterminada. Si falta o es inválida la configuración, el acceso queda bloqueado.

## Preparar las dos cuentas

Desde la raíz del proyecto, ejecutar una sola vez:

```bash
.venv/bin/python tools/configurar_acceso.py
```

Genera dos contraseñas aleatorias diferentes y privadas:

- `consulta`: consulta de regatistas, resultados, informes y comparación. No puede editar ni subir archivos. Las comprobaciones que cierran unidades por edad no se ejecutan con este perfil.
- `editor`: las mismas consultas más gestión de deportistas, mediciones, unidades, informes e importación y revisión de clasificaciones.

Las contraseñas se consultan en `.local/acceso/cuentas.txt`. El bloque de configuración con hashes PBKDF2-SHA256 está en `.local/acceso/secrets_acceso.toml`. Ambos quedan fuera de Git. El generador no sustituye cuentas existentes. Guarda las contraseñas en un gestor y entrégalas solo a las personas que deban tener ese acceso.

## Activar en Streamlit Community Cloud

1. Abrir la configuración de la aplicación y entrar en Secrets.
2. Conservar los valores de base de datos y Storage actuales.
3. Añadir al FINAL el contenido de `.local/acceso/secrets_acceso.toml`. Las credenciales PostgreSQL y Storage deben permanecer antes de las tablas `[acceso.usuarios...]` si son valores TOML de primer nivel.
4. Guardar y esperar a que Streamlit recargue. El código debe estar publicado en la rama desplegada.
5. En una ventana privada, comprobar que no se muestra ningún dato sin iniciar sesión. Entrar con `consulta`, comprobar que solo aparecen dos ventanas y que no hay Editar ficha. Cerrar sesión y entrar con `editor` para comprobar los formularios de gestión.

Para desarrollo local, el generador crea `.streamlit/secrets.toml` solo si no existe; si existe, añadir el bloque manualmente al final. Las credenciales de las bases de datos pueden seguir en `.env`.

## Sesiones y permisos

Cerrar sesión borra búsquedas, fichas y formularios de esa sesión. Las sesiones caducan a las ocho horas, o tras treinta minutos sin interacción con el servidor; se comprueba en la siguiente interacción. Cambiar el hash o rol de una cuenta en Secrets invalida sus sesiones en la siguiente interacción. Recargar completamente la pestaña puede requerir entrar de nuevo.

Los permisos se comprueban en el servidor antes de abrir cualquier pantalla de edición y antes de ejecutar los cierres automáticos por edad. La navegación del perfil de consulta solo registra las páginas de consulta. Sus conexiones de consulta usan transacciones de solo lectura.

Se limitan a cinco los intentos por cuenta en cinco minutos, compartidos entre sesiones del proceso. Ese límite se reinicia cuando se reinicia el servidor y no sustituye una protección externa contra ataques distribuidos. Estas dos cuentas son compartidas por perfil; no permiten atribuir cambios a una persona concreta. Para más usuarios conviene migrar a cuentas personales con un proveedor de identidad.

No publicar contraseñas ni hashes en GitHub. Este control protege la aplicación, no otros accesos directos a PostgreSQL o Storage mediante claves de servidor.
