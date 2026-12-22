"""Datos de demostración reproducibles; no es un modelo de crecimiento humano."""
from datetime import date,timedelta
from hashlib import sha256
from decimal import Decimal

VERSION='antropometria_demo_v1'


def generar(personas,primeras,registros,hasta):
    if type(hasta) is not date:raise ValueError('Indica una fecha de referencia válida.')
    existentes={r['dni_deportista'] for r in registros}
    salida=[]
    for p in sorted(personas,key=lambda p:p['dni']):
        if p['dni'] in existentes:continue
        nacimiento=p.get('fecha_nacimiento')
        inicio=primeras.get(p['dni']) or hasta-timedelta(days=730)
        if nacimiento:inicio=max(inicio,nacimiento)
        if inicio>hasta:continue
        datos=sha256((VERSION+':'+p['dni']).encode()).digest()
        u=lambda i:int.from_bytes(datos[i:i+2],'big')/65535
        lo,hi=(166,198) if p.get('sexo')=='Masculino' else (154,184) if p.get('sexo')=='Femenino' else (158,196)
        altura_final=lo+(hi-lo)*u(0)
        peso_final=(55+35*u(2)) if p.get('sexo')=='Masculino' else (48+30*u(2)) if p.get('sexo')=='Femenino' else (50+38*u(2))
        fechas=sorted({inicio+timedelta(days=(hasta-inicio).days*i//4) for i in range(5)})
        def redondear(x):return Decimal(str(round(x,2))).quantize(Decimal('.01'))
        for f in fechas:
            edad=(f-nacimiento).days/365.2425 if nacimiento else 19
            progreso=max(0.,min(1.,(edad-8)/11))
            factor=.75+.25*progreso
            altura=altura_final*factor
            talla='XS' if altura<155 else 'S' if altura<165 else 'M' if altura<180 else 'L' if altura<190 else 'XL'
            salida.append(dict(dni_deportista=p['dni'],fecha=f,altura=redondear(altura),
                peso=redondear(peso_final*(.45+.55*progreso)),
                envergadura=redondear(altura+(-4+12*u(4))*factor),
                porcentaje_graso=redondear(8+17*u(6)),talla_camiseta=talla,simulado=True))
    return salida
