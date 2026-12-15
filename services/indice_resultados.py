"""Criterios compartidos del índice descriptivo de resultados."""
from math import sqrt, fsum
from datetime import date

PESO_MEJOR = .7
PESO_MEDIA = .3
REFUERZO_TOP10 = 1.25
VERSION_INDICE = 'regularidad_70_30_top10_v1'

PESOS_NIVEL = {'Internacional': 1000., 'Nacional': 100., 'Autonomico': 10.}
# Configuración inicial acordada; no representa una estimación de talento.
COEFICIENTES_CLASE = {
    'Optimist': 1., 'ILCA 4': 1.5, '420': 2., '29er': 2.,
    'ILCA 6': 3., 'ILCA 7': 3., '470': 3., '49er': 3.,
    '49erFX': 3., 'Nacra 17': 3.,
}


def valor_resultado(nivel, puesto, clase):
    if not puesto or puesto<=0:return 0.
    refuerzo=REFUERZO_TOP10 if nivel in ('Nacional','Internacional') and puesto<=10 else 1.
    return PESOS_NIVEL.get(nivel, 0.) * COEFICIENTES_CLASE.get(clase, 1.) * refuerzo / sqrt(puesto)


def desglose(resultados, fecha, *, desde=None, clases=()):
    """Mismos filtros, deduplicación y desempates que la consulta SQL."""
    eventos={}
    for r in resultados:
        if isinstance(r['fecha_inicio'],str):
            r=dict(r,fecha_inicio=date.fromisoformat(r['fecha_inicio']))
        if r['fecha_inicio']>fecha or desde is not None and r['fecha_inicio']<desde:
            continue
        if clases and r['clase'] not in clases:continue
        clave=r.get('id_competicion') or (r.get('competicion'),r['fecha_inicio'],r['clase'])
        puesto=r.get('puesto',r.get('posicion_general'))
        anterior=eventos.get(clave)
        if anterior is None or puesto is not None and (anterior['puesto'] is None or puesto<anterior['puesto']):
            eventos[clave]=dict(r,puesto=puesto)
    filas=[]
    for r in eventos.values():
        nivel,puesto,clase=r['nivel'],r['puesto'],r['clase']
        filas.append(dict(r,peso_nivel=PESOS_NIVEL.get(nivel,0.),coeficiente=COEFICIENTES_CLASE.get(clase,1.),
            refuerzo=REFUERZO_TOP10 if nivel in ('Nacional','Internacional') and puesto and 0<puesto<=10 else 1.,
            valor=valor_resultado(nivel,puesto,clase)))
    filas.sort(key=lambda r:(-r['valor'],-r['fecha_inicio'].toordinal(),r.get('id_competicion') or 0,r.get('competicion','')))
    hay_superiores=any(r['nivel'] in ('Nacional','Internacional') and r['valor']>0 for r in filas)
    usadas=[r for r in filas if r['valor']>0 and (not hay_superiores or r['nivel'] in ('Nacional','Internacional'))]
    media=fsum(r['valor'] for r in usadas)/len(usadas) if usadas else 0.
    mejor=usadas[0]['valor'] if usadas else 0.
    for r in filas:
        r['incluido']=r['valor']>0 and (not hay_superiores or r['nivel'] in ('Nacional','Internacional'))
        r['aportacion_media']=PESO_MEDIA*r['valor']/len(usadas) if r['incluido'] else 0.
        r['aportacion_mejor']=PESO_MEJOR*r['valor'] if usadas and r is usadas[0] else 0.
        r['aportacion']=r['aportacion_media']+r['aportacion_mejor']
    return dict(indice=PESO_MEJOR*mejor+PESO_MEDIA*media,mejor=mejor,media=media,
                resultados=filas,valorados=len(usadas),solo_autonomicos=bool(usadas) and not hay_superiores)


def coeficiente_sql():
    """Parámetros enlazados para ponderar en SQL antes de ordenar y limitar."""
    parametros, casos = {}, []
    for i, (clase, valor) in enumerate(COEFICIENTES_CLASE.items()):
        parametros['indice_clase_'+str(i)] = clase
        parametros['indice_coef_'+str(i)] = valor
        casos.append(f'WHEN :indice_clase_{i} THEN :indice_coef_{i}')
    return 'CASE cr.nombre '+' '.join(casos)+' ELSE 1.0 END', parametros
