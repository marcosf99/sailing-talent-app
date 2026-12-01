"""Fuentes PDF por SHA-256: disco local o depósito privado de Supabase."""
from pathlib import Path
import os
import tempfile

from services import importaciones
from services.deportistas import ValidacionError
from services.extraccion_clasificaciones import validar_pdf
from services.almacenamiento_supabase import ErrorAlmacenamiento


CARPETA_DOCUMENTOS = Path(__file__).resolve().parents[1] / '.local' / 'importaciones'


def _remoto(carpeta=None):
    modo = 'local' if carpeta is not None else os.getenv('DOCUMENT_STORAGE', 'local').strip().lower()
    if modo == 'local':return None
    if modo == 'supabase':
        from services.almacenamiento_supabase import AlmacenSupabase
        return AlmacenSupabase()
    raise ValidacionError('DOCUMENT_STORAGE debe ser local o supabase. No se ha guardado el PDF.')


def referencia_fuente(contenido, carpeta=None):
    validar_pdf(contenido)
    huella = importaciones.calcular_huella(contenido)
    remoto = _remoto(carpeta)
    if remoto is not None:return remoto.referencia(huella)
    raiz = Path(carpeta) if carpeta is not None else CARPETA_DOCUMENTOS
    return str((raiz / (huella+'.pdf')).resolve())


def guardar_fuente(contenido, carpeta=None):
    validar_pdf(contenido)
    remoto = _remoto(carpeta)
    if remoto is not None:return remoto.guardar(contenido)
    huella = importaciones.calcular_huella(contenido)
    raiz = Path(carpeta) if carpeta is not None else CARPETA_DOCUMENTOS
    raiz.mkdir(parents=True, exist_ok=True, mode=0o700)
    destino = raiz / (huella + '.pdf')
    if destino.is_symlink():
        raise ValidacionError('La referencia local del documento no es válida.')
    if destino.exists():
        if importaciones.calcular_huella(destino.read_bytes()) != huella:
            raise ValidacionError('La copia almacenada del documento no coincide con su huella.')
        return destino.resolve()
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(dir=raiz, suffix='.tmp', delete=False) as salida:
            temporal = Path(salida.name)
            salida.write(contenido)
            salida.flush()
            os.fsync(salida.fileno())
        # El archivo temporal tiene permisos privados; replace evita copias incompletas.
        os.replace(str(temporal), str(destino))
    finally:
        if temporal is not None and temporal.exists():
            temporal.unlink()
    return destino.resolve()


def leer_fuente(referencia, huella, carpeta=None):
    """Lee fuentes antiguas y remotas verificando siempre el contenido original."""
    if referencia.startswith('supabase-storage://'):
        from services.almacenamiento_supabase import AlmacenSupabase
        contenido = AlmacenSupabase().descargar(referencia)
    else:
        raiz = (Path(carpeta) if carpeta is not None else CARPETA_DOCUMENTOS).resolve()
        ruta = Path(referencia)
        if ruta.is_symlink() or ruta.resolve().parent != raiz:
            raise ValidacionError('El PDF local no pertenece a la carpeta de importaciones.')
        contenido = ruta.read_bytes()
    validar_pdf(contenido)
    if importaciones.calcular_huella(contenido) != huella:
        raise ValidacionError('El PDF no coincide con la huella de la clasificación.')
    return contenido


def guardar_borrador_pdf(engine, contenido, campos, filas, carpeta=None):
    """Guarda la fuente inmutable y el borrador, sin crear resultados oficiales.

    Si la base rechaza el guardado, se conserva la fuente para reintentar. Nunca se
    elimina un archivo compartido por otras importaciones del mismo documento.
    """
    validar_pdf(contenido)
    huella = importaciones.calcular_huella(contenido)
    referencia = referencia_fuente(contenido, carpeta)
    metadatos = {**campos, 'tipo_fuente': 'pdf', 'huella_documento': huella,
                 'referencia_documento': referencia}
    importaciones.validar_importacion(metadatos)
    guardar_fuente(contenido, carpeta)
    return importaciones.crear_borrador(engine, metadatos, filas)


def guardar_en_proveedor(proveedor, contenido, campos, filas):
    from database.database import crear_engine
    motor = crear_engine(proveedor)
    try:
        return guardar_borrador_pdf(motor, contenido, campos, filas)
    finally:
        motor.dispose()
