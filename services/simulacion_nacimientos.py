"""Fechas SINTÉTICAS para ensayos; no estima ni verifica edades reales.

No usa sexo, nombres, clubes ni puestos. La clave estable solo sirve de semilla.
Las categorías numéricas y los límites del proyecto acotan el intervalo. Los
rangos prácticos son supuestos de simulación, no reglas de elegibilidad.
"""
import hashlib
import re
from datetime import date,timedelta

VERSION='nacimientos_sinteticos_v2_420'
RANGOS={'Optimist':(8,15),'ILCA 4':(11,17),'420':(15,18),'29er':(12,20),
        'ILCA 6':(13,25),'ILCA 7':(15,35),'470':(16,35),'49er':(16,35)}

def anterior(fecha,anios):
    try:return fecha.replace(year=fecha.year-anios)
    except ValueError:return fecha.replace(year=fecha.year-anios,day=28)

def restricciones(ap):
    desde,hasta=date(1900,1,1),ap['inicio']-timedelta(days=1)
    motivos=[]
    edad={'Optimist':15,'ILCA 4':17}.get(ap['clase'])
    if edad:
        desde=max(desde,date(ap['fin'].year-edad,1,1))
        motivos.append('límite del proyecto '+ap['clase'])
    cat=re.sub(r'\s+','',ap.get('categoria') or '').upper()
    m=re.fullmatch(r'(?:SUB|SOTS|UNDER|U|S)(11|13|15|16|17|18|19|21|22)(?:[MFWX]|WOM)*',cat)
    edades=[int(m.group(1))] if m else []
    # Solo títulos con edad explícita; "juvenil" no determina una edad.
    edades.extend(int(x) for x in re.findall(r'(?i)\b(?:sub|under|u)[ -]?(11|13|15|16|17|18|19|21|22)\b',ap.get('competicion','')))
    for n in edades:
        desde=max(desde,date(ap['fin'].year-n+1,1,1));motivos.append('sub'+str(n))
    # Intervalos máster: edad al inicio, no edad de calendario.
    master={'GM':(55,64),'GMM':(55,64),'MASTER':(45,54)}.get(cat) if ap['clase'].startswith('ILCA') else None
    if master:
        menor,mayor=master
        desde=max(desde,anterior(ap['inicio'],mayor+1)+timedelta(days=1))
        hasta=min(hasta,anterior(ap['inicio'],menor));motivos.append('máster '+cat)
    return desde,hasta,motivos

def generar(clave,apariciones,hoy=None,*,edad_conocida=None,fecha_edad=None):
    hoy=hoy or date.today()
    if not apariciones:raise ValueError('Falta trayectoria para simular una fecha coherente.')
    apariciones=sorted(apariciones,key=lambda a:(a['inicio'],a['fin'],a['clase']))
    inferior,superior=date(1900,1,1),hoy
    evidencia=[]
    for a in apariciones:
        lo,hi,motivos=restricciones(a);inferior=max(inferior,lo);superior=min(superior,hi)
        if motivos:evidencia.append(dict(competicion=a.get('id_competicion'),categoria=a.get('categoria'),desde=lo.isoformat(),hasta=hi.isoformat(),motivos=motivos))
    if edad_conocida is not None:
        referencia=fecha_edad or hoy
        if type(edad_conocida) is not int or not 0<=edad_conocida<=120 or type(referencia) is not date or referencia>hoy:
            raise ValueError('Revisa la edad aportada y su fecha de referencia.')
        inferior=max(inferior,anterior(referencia,edad_conocida+1)+timedelta(days=1))
        superior=min(superior,anterior(referencia,edad_conocida))
        evidencia.append(dict(edad_aportada=edad_conocida,fecha_referencia=referencia.isoformat(),
            motivos=['Edad aportada; no confirma el día y mes de nacimiento.']))
    if inferior>superior:raise ValueError('Las categorías o la trayectoria se contradicen: no existe fecha compatible.')
    primera=apariciones[0]
    en_420=[a for a in apariciones if a['clase']=='420']
    # La clase inicial (p. ej. Optimist) no debe permitir que toda la etapa de
    # 420 quede a edades inverosímiles. El rango habitual es una preferencia,
    # nunca una prohibición de competir antes de 15 o después de 18.
    ancla=en_420[0] if en_420 else primera
    menor,mayor=RANGOS.get(ancla['clase'],(10,30))
    fin_edad=max(a['fin'] for a in en_420) if en_420 else ancla['inicio']
    lo=max(inferior,anterior(fin_edad,mayor+1)+timedelta(days=1))
    hi=min(superior,anterior(ancla['inicio'],menor))
    ampliado=False
    if lo>hi:
        # No borrar evidencia para satisfacer una preferencia de simulación.
        ampliado=True
        if superior<lo:
            # Categoría máster: la evidencia permite una edad mayor al rango
            # práctico juvenil. Conservar su intervalo publicado completo.
            lo,hi=inferior,superior
        else:
            # Una primera aparición precoz no justifica asignar un nacimiento
            # casi contemporáneo a la regata: ampliar lo mínimo necesario.
            for minimo in range(menor-1,0,-1):
                hi=min(superior,anterior(ancla['inicio'],minimo))
                if lo<=hi:break
            if lo>hi:raise ValueError('No hay intervalo de simulación razonable para la primera regata.')
    semilla=int.from_bytes(hashlib.sha256((VERSION+'|'+clave).encode()).digest(),'big')
    nacimiento=lo+timedelta(days=semilla%((hi-lo).days+1))
    return dict(fecha=nacimiento,version=VERSION,intervalo=[lo.isoformat(),hi.isoformat()],
        intervalo_evidencias=[inferior.isoformat(),superior.isoformat()],rango_habitual_referencia=[menor,mayor],
        clase_referencia=ancla['clase'],inicio_referencia=ancla['inicio'].isoformat(),fin_referencia=fin_edad.isoformat(),
        rango_ampliado=ampliado,evidencias=evidencia)
