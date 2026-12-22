"""Diferencias descriptivas y colores de una selección; no puntúa deportistas."""
from math import isfinite

PALETA=('#0072B2','#D55E00','#009E73')
CAMPOS={'altura':('Altura','cm'),'peso':('Peso','kg'),'envergadura':('Envergadura','cm'),'edad':('Edad','años')}


def etiqueta(p):return p['nombre']+' '+p['apellidos']+' · '+p['dni']


def numero(valor):
    if valor is None or isinstance(valor,bool):return None
    try:valor=float(valor)
    except (ValueError,TypeError):return None
    return valor if isfinite(valor) else None


def diferencia(persona,referencia,campo):
    a,b=numero(persona.get(campo)),numero(referencia.get(campo))
    if a is None:return None,'Dato pendiente'
    if b is None:return None,'La referencia no tiene este dato'
    marca='fecha_nacimiento_simulada' if campo=='edad' else 'medicion_simulada'
    if bool(persona.get(marca))!=bool(referencia.get(marca)):return None,'Orígenes distintos: registrado y simulado'
    if campo=='edad':
        if not persona.get('fecha_nacimiento') or not referencia.get('fecha_nacimiento'):return None,'Nacimiento pendiente de registrar'
    else:
        if not persona.get('fecha_medicion') or not referencia.get('fecha_medicion'):return None,'Fecha de medición pendiente'
    if persona['dni']==referencia['dni']:return 0.,'Referencia'
    if campo!='edad' and persona['fecha_medicion']!=referencia['fecha_medicion']:
        return a-b,f"Fechas distintas: {abs((persona['fecha_medicion']-referencia['fecha_medicion']).days)} días de diferencia"
    return a-b,'Simulación' if persona.get(marca) else 'Datos registrados'


def delta_texto(delta,unidad):
    if delta is None:return None
    if delta==0:return 'Sin diferencia'
    return f'{delta:+g} {unidad}'.replace('.',',')
