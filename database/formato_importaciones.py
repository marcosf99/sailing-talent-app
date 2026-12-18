"""Formato compacto y compatibilidad durante el despliegue de la migración 007."""
import hashlib
import json
from sqlalchemy import text


def simplificado(conexion):
    # La caché dura una transacción: una aplicación ya abierta detecta la migración.
    transaccion=conexion.get_transaction() if hasattr(conexion,'get_transaction') else None
    info=getattr(conexion,'info',{})
    cache=info.get('importacion_formato')
    if transaccion is not None and cache and cache[0] is transaccion:return cache[1]
    dialecto=getattr(getattr(conexion,'dialect',None),'name','postgresql')
    sql=("SELECT COUNT(*) FROM pragma_table_info('documento_clasificacion') WHERE name='estructura_fuente'"
        if dialecto=='sqlite' else "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema='public' AND table_name='documento_clasificacion' AND column_name='estructura_fuente'")
    valor=bool(conexion.execute(text(sql)).scalar_one())
    if transaccion is not None:info['importacion_formato']=(transaccion,valor)
    return valor


def recordar_formato(conexion,valor):
    if hasattr(conexion,'get_transaction'):
        conexion.info['importacion_formato']=(conexion.get_transaction(),valor)


def objeto(valor):
    return json.loads(valor) if isinstance(valor,str) else (valor or {})


def compactar(original,estructura):
    original=dict(original)
    comun={k:original.pop(k) for k in ('columnas','cabecera_original') if k in original}
    if comun:
        contextos=estructura.setdefault('contextos',{})
        clave=next((k for k,v in contextos.items() if v==comun),None)
        if clave is None:
            clave=hashlib.sha256(json.dumps(comun,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            contextos[clave]=comun
        original['_contexto_fuente']=clave
    return original


def expandir(original,estructura):
    original=dict(objeto(original))
    clave=original.pop('_contexto_fuente',None)
    if clave is not None:
        contextos=objeto(estructura).get('contextos',{})
        if clave not in contextos:raise ValueError('Falta el contexto original de una fila de clasificación.')
        original={**contextos[clave],**original}
    return original


def estado_persistente(estado):
    return estado if estado in ('importada','excluida') else 'pendiente'
