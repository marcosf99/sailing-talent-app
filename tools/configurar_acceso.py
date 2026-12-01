"""Genera dos cuentas locales y el bloque Secrets para el despliegue. No toca bases de datos."""
import os
from pathlib import Path
import secrets
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from app.acceso import derivar


def main():
    carpeta = RAIZ / '.local' / 'acceso'
    carpeta.mkdir(parents=True, exist_ok=True, mode=0o700)
    destino = carpeta / 'cuentas.txt'
    configuracion = carpeta / 'secrets_acceso.toml'
    if destino.exists() or configuracion.exists():
        raise SystemExit('Las cuentas ya están preparadas en .local/acceso. No se han sustituido.')
    claves = {nombre: secrets.token_urlsafe(24) for nombre in ('consulta', 'editor')}
    bloque = '\n'.join(
        f'[acceso.usuarios.{nombre}]\nrol = "{nombre}"\npassword_hash = "{derivar(clave)}"\n'
        for nombre, clave in claves.items())
    for archivo, texto in ((destino, '\n'.join(f'Usuario: {n}\nContraseña: {c}\n' for n, c in claves.items())),
                           (configuracion, bloque)):
        fd = os.open(archivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(texto)
    local = RAIZ / '.streamlit' / 'secrets.toml'
    local.parent.mkdir(exist_ok=True)
    # No modificar una configuración existente ni duplicar tablas TOML.
    if not local.exists():
        fd = os.open(local, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(bloque)
    print('Cuentas preparadas en .local/acceso/cuentas.txt (no se suben a Git).')
    print('Añade .local/acceso/secrets_acceso.toml al FINAL de Secrets en Streamlit, conservando las credenciales existentes.')


if __name__ == '__main__':
    main()
