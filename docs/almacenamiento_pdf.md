# PDF persistentes en Supabase Storage

La base PostgreSQL conserva la referencia y la huella SHA-256 del documento.
El PDF se guarda en un depósito privado. La aplicación sube y lee el archivo
desde el servidor; no utiliza URL públicas ni guarda credenciales en la base.
La selección del almacenamiento es independiente de `DB_PROVIDER`: tanto
Supabase PostgreSQL como Cloud SQL pueden referenciar el mismo depósito.

## Activación

1. Abrir el proyecto de Supabase → **Storage** → crear un bucket con nombre
   `clasificaciones`. Mantener **Public bucket desactivado**. Si se configuran
   restricciones, permitir `application/pdf` y un tamaño máximo de 20 MB.
2. En **Project Settings → API Keys**, obtener una clave de servidor de tipo
   **Secret key** (`sb_secret_…`). Obtener también la **Project URL** del proyecto.
   La contraseña de PostgreSQL y la clave publicable no sirven para este acceso.
   También se admite una clave antigua `service_role` si el proyecto aún la usa.
3. Añadir estas variables al `.env` local, sin reemplazar las credenciales de
   conexión a PostgreSQL:

   ```dotenv
   DOCUMENT_STORAGE=supabase
   SUPABASE_URL=https://TU_PROYECTO.supabase.co
   SUPABASE_STORAGE_BUCKET=clasificaciones
   SUPABASE_STORAGE_KEY=TU_CLAVE_SECRETA_DE_SERVIDOR
   ```

4. Reiniciar Streamlit. Los siguientes borradores guardarán sus PDF en Storage.
   En el alojamiento, añadir los mismos valores como secretos del servidor.
   Para Streamlit Community Cloud se incluye `.streamlit/secrets.toml.example`:
   copiar sus valores a **Advanced settings → Secrets**, sustituyendo los ejemplos.
   Las variables deben estar en la raíz del TOML, junto a las de PostgreSQL.
5. Mantener el acceso a la aplicación restringido a usuarios autorizados antes de
   conectar estas credenciales de servidor al despliegue. Estas credenciales se
   usan únicamente en el servidor y no deben subirse a Git ni enviarse al navegador.

No es necesaria una migración de tablas. Tampoco hay que habilitar la Data API
de PostgreSQL ni crear políticas públicas sobre los documentos. La clave de
servidor tiene acceso elevado: una aplicación pública necesitará autenticar y
autorizar a sus usuarios antes de admitir cargas o consultas.

## Comprobar el guardado

Guardar un borrador de clasificación desde la aplicación. En **Storage →
clasificaciones** aparecerá un PDF cuyo nombre es una huella de 64 caracteres.
El borrador guardará una referencia como
`supabase-storage://clasificaciones/<sha256>.pdf`. Repetir el documento reutiliza
el objeto, comprobando su contenido. No se sobrescribe un objeto existente.

Se comprueba que el depósito sea privado. Si la configuración o la conexión
fallan, el borrador no se crea y no se vuelve silenciosamente al disco local.
Si el PDF se sube pero falla la base, se conserva para reintentar. Storage y
PostgreSQL son servicios separados; el documento nunca se borra como compensación
porque puede estar compartido por otros borradores.

## Trasladar PDF anteriores

Los archivos locales anteriores no se trasladan solo por activar la configuración.
Desde el ordenador que contiene `.local/importaciones`, con el entorno virtual
activo y la configuración anterior cargada, comprobar primero:

```bash
python -m tools.migrar_documentos --db-provider supabase
```

El comando sin `--aplicar` solo lee la base y verifica las copias locales. No
necesita la clave de Storage ni sube archivos. Una vez revisadas sus incidencias:

```bash
python -m tools.migrar_documentos --db-provider supabase --aplicar
```

Si Cloud SQL conserva referencias locales a esos mismos PDF, repetir para esa base
con `--db-provider cloudsql`, con su conexión disponible. No se sincronizan las
bases automáticamente. `--carpeta /ruta/carpeta` permite indicar dónde se encuentran
las fuentes locales referenciadas; solo se admiten archivos dentro de esa carpeta.

El traslado conserva todos los originales locales y actualiza cada referencia
solo después de confirmar la copia remota. Si el borrador ha cambiado en paralelo,
su referencia no se reemplaza. Se puede reintentar: las referencias ya remotas
se omiten y los objetos existentes se verifican. Un PDF ausente o alterado queda
como incidencia; no se inventa ni se reemplaza por otro.

## Desarrollo local

Sin `DOCUMENT_STORAGE` se mantiene el guardado local de desarrollo. Para volver
a usarlo explícitamente, configurar `DOCUMENT_STORAGE=local`. Las referencias
remotas ya guardadas permanecen remotas y necesitan la configuración de Supabase
para descargarse. `leer_fuente` permite leer ambos tipos y verificar su huella.

## Documentación del proveedor

- [Cargas estándar e inmutabilidad](https://supabase.com/docs/guides/storage/uploads/standard-uploads)
- [Depósitos privados](https://supabase.com/docs/guides/storage/buckets/fundamentals)
- [Claves de servidor](https://supabase.com/docs/guides/getting-started/api-keys)
- [Secretos de Streamlit](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
