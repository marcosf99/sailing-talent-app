"""Entidades publicadas que no identifican un club: conservar el contexto válido."""
import json
import hashlib
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

RUTA_EXCEPCIONES=Path(__file__).resolve().parents[1]/'sql/catalogos/excepciones_clubes_fuente.json'

def _normalizar(texto):
    limpio=''.join(c for c in unicodedata.normalize('NFKD',texto or '') if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[\W_]+',' ',limpio.casefold()).split())


@lru_cache(maxsize=1)
def _catalogo():
    ruta=Path(__file__).resolve().parents[1]/'sql/catalogos/entidades_sin_club.json'
    return {_normalizar(r['texto']):r for r in json.loads(ruta.read_text(encoding='utf-8'))}


def identificar(texto):
    referencia=_catalogo().get(_normalizar(texto))
    return dict(referencia) if referencia else None


@lru_cache(maxsize=1)
def _leer_excepciones(ruta,version):
    return {(r['huella_documento'],r['huella_nombre'],_normalizar(r['club_en_fuente'])):r['club_confirmado']
            for r in json.loads(ruta.read_text(encoding='utf-8'))}


def _excepciones():
    # Las confirmaciones nuevas se reconocen también en una sesión ya abierta.
    return _leer_excepciones(RUTA_EXCEPCIONES,RUTA_EXCEPCIONES.stat().st_mtime_ns)


def club_confirmado(huella,nombre,texto_club):
    from services.memoria_nombres import clave
    nombre_hash=hashlib.sha256(clave(nombre).encode()).hexdigest()
    return _excepciones().get((huella,nombre_hash,_normalizar(texto_club)))
