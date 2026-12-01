"""PDF privados por HTTP, sin SDK ni credenciales en las referencias guardadas."""
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from services.deportistas import ValidacionError
from services.extraccion_clasificaciones import MAX_BYTES, validar_pdf
from services.importaciones import calcular_huella


class ErrorAlmacenamiento(OSError):
    """Mensaje seguro para mostrar sin respuestas del servidor ni claves."""


class _SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class AlmacenSupabase:
    def __init__(self):
        self.url = os.getenv('SUPABASE_URL', '').strip().rstrip('/')
        self.clave = os.getenv('SUPABASE_STORAGE_KEY', '').strip()
        self.bucket = os.getenv('SUPABASE_STORAGE_BUCKET', 'clasificaciones').strip()
        try:
            partes = urlsplit(self.url)
            partes.port
        except ValueError:
            raise ValidacionError('Configura SUPABASE_URL con la URL HTTPS del proyecto de Supabase.') from None
        if (partes.scheme != 'https' or not partes.hostname or partes.username or partes.password
                or partes.path or partes.query or partes.fragment):
            raise ValidacionError('Configura SUPABASE_URL con la URL HTTPS del proyecto de Supabase.')
        if not self.clave or any(c.isspace() for c in self.clave):
            raise ValidacionError('Configura SUPABASE_STORAGE_KEY en el entorno del servidor.')
        if self.clave.startswith('sb_publishable_'):
            raise ValidacionError('Storage necesita una clave secreta de servidor, no la clave publicable.')
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,62}', self.bucket):
            raise ValidacionError('SUPABASE_STORAGE_BUCKET debe ser el nombre del depósito privado.')
        self._opener = build_opener(_SinRedirecciones())

    def _peticion(self, metodo, ruta, contenido=None, tipo=None):
        headers = {'apikey': self.clave}
        # Las claves nuevas sb_secret_ van solo en apikey. Las antiguas son JWT.
        if self.clave.startswith('eyJ'):
            headers['Authorization'] = 'Bearer '+self.clave
        if tipo:headers['Content-Type'] = tipo
        if metodo == 'POST':headers['x-upsert'] = 'false'
        solicitud = Request(self.url+'/storage/v1/'+ruta, data=contenido, headers=headers, method=metodo)
        try:
            with self._opener.open(solicitud, timeout=60) as respuesta:
                datos = respuesta.read(MAX_BYTES+1)
                if len(datos) > MAX_BYTES:
                    raise ErrorAlmacenamiento('El documento remoto supera el límite de 20 MB.')
                return respuesta.status, datos
        except HTTPError as error:
            try:
                datos = error.read(4096)
            finally:
                error.close()
            return error.code, datos
        except ErrorAlmacenamiento:
            raise
        except (URLError, TimeoutError, OSError):
            raise ErrorAlmacenamiento('No se pudo conectar con el almacenamiento de PDF. Reintenta cuando haya conexión.') from None

    def _comprobar_bucket(self):
        estado, datos = self._peticion('GET', 'bucket/'+self.bucket)
        self._exigir(estado)
        try:info = json.loads(datos)
        except (ValueError, UnicodeError):
            raise ErrorAlmacenamiento('Supabase no devolvió una configuración válida del depósito.') from None
        if not isinstance(info, dict) or info.get('public') is not False:
            raise ValidacionError('El depósito de clasificaciones debe ser privado. Desactiva Public bucket en Supabase.')

    @staticmethod
    def _exigir(estado):
        if 200 <= estado < 300:return
        if estado in (401, 403):
            raise ErrorAlmacenamiento('Supabase ha rechazado el acceso a Storage. Revisa la clave y sus permisos.')
        if estado == 404:
            raise ErrorAlmacenamiento('No existe el depósito o el PDF en Supabase Storage. Revisa su configuración.')
        raise ErrorAlmacenamiento('No se pudo confirmar la operación en Supabase Storage. Comprueba la configuración y reintenta.')

    def referencia(self, huella):
        if not isinstance(huella, str) or not re.fullmatch(r'[0-9a-f]{64}', huella):
            raise ValidacionError('La huella del PDF no es válida.')
        return 'supabase-storage://'+self.bucket+'/'+huella+'.pdf'

    def _ruta(self, referencia):
        patron = r'supabase-storage://'+re.escape(self.bucket)+r'/([0-9a-f]{64})\.pdf'
        coincidencia = re.fullmatch(patron, referencia)
        if coincidencia is None:
            raise ValidacionError('La referencia del PDF no pertenece al depósito configurado.')
        return coincidencia[1], self.bucket+'/'+coincidencia[1]+'.pdf'

    def descargar(self, referencia):
        huella, ruta = self._ruta(referencia)
        self._comprobar_bucket()
        estado, datos = self._peticion('GET', 'object/authenticated/'+ruta)
        self._exigir(estado)
        validar_pdf(datos)
        if calcular_huella(datos) != huella:
            raise ValidacionError('La copia remota del PDF no coincide con su huella. No se modificó el documento.')
        return datos

    def guardar(self, contenido):
        validar_pdf(contenido)
        referencia = self.referencia(calcular_huella(contenido))
        _, ruta = self._ruta(referencia)
        self._comprobar_bucket()
        estado, datos = self._peticion('POST', 'object/'+ruta, contenido, 'application/pdf')
        if not 200 <= estado < 300:
            # Supabase devuelve 400 o 409 al reutilizar un objeto sin upsert.
            try:codigo = json.loads(datos).get('error')
            except (ValueError, UnicodeError, AttributeError):codigo = None
            try:estado_cuerpo = str(json.loads(datos).get('statusCode', ''))
            except (ValueError, UnicodeError, AttributeError):estado_cuerpo = ''
            if estado == 409 or (estado == 400 and (codigo in ('Duplicate','AssetAlreadyExists') or estado_cuerpo == '409')):
                # La existencia no basta: comprobar contenido antes de reutilizarlo.
                self.descargar(referencia)
            else:self._exigir(estado)
        return referencia
