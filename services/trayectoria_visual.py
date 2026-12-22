"""Hitos de trayectoria a partir de registros existentes; no predice transiciones."""
from datetime import date
from collections import defaultdict
from services.contexto_deportivo import contexto_clase

TIPOS=('Primera regata','Inicio de unidad','Top 10','Regata','Medición','Informe')


def edad(nacimiento,fecha,simulada=False):
    if nacimiento is None or nacimiento>fecha:return 'Sin edad disponible'
    anos=fecha.year-nacimiento.year-((fecha.month,fecha.day)<(nacimiento.month,nacimiento.day))
    return f'{anos} años'+(' · simulada' if simulada else '')


def preparar(contenido,fecha,*,simulada=False,sub=None):
    if type(fecha) is not date:raise ValueError('Indica una fecha de consulta válida.')
    persona=contenido['ficha'];nacimiento=persona.get('fecha_nacimiento')
    eventos=[];por_clase=defaultdict(list);unidades=defaultdict(list)
    def agregar(clave,dia,tipo,clase,titulo,detalle,registro):
        eventos.append(dict(clave=clave,fecha=dia,tipo=tipo,clase=clase,
            titulo=titulo,detalle=detalle,edad=edad(nacimiento,dia,simulada),registro=registro))
    # La misma competición puede estar asociada a más de una unidad del atleta.
    vistos={}
    for r in contenido.get('resultados',[]):
        dia=r.get('fecha_inicio')
        if not dia or dia>fecha:continue
        clave=('id',r['id_competicion']) if r.get('id_competicion') is not None else ('fuente',dia,r['clase'],r['competicion'],r.get('nivel'))
        anterior=vistos.get(clave)
        if anterior is None or r.get('posicion_general') is not None and (anterior.get('posicion_general') is None or r['posicion_general']<anterior['posicion_general']):vistos[clave]=r
    for clave,r in vistos.items():
        por_clase[r['clase']].append(r)
        puesto=r.get('posicion_general')
        top=puesto is not None and 0<puesto<=10 and r.get('nivel') in ('Nacional','Internacional')
        titulo=(str(puesto)+'.º · ' if puesto is not None else '')+r['competicion']
        detalle=(r.get('nivel') or 'Nivel pendiente')+' · '+r['clase']
        agregar('regata:'+repr(clave),r['fecha_inicio'],'Top 10' if top else 'Regata',r['clase'],titulo,detalle,r)
    for u in contenido.get('trayectoria',[]):
        if u.get('fecha_inicio') and u['fecha_inicio']<=fecha:unidades[u['clase']].append(u)
    etapas=[]
    for clase in sorted(set(por_clase)|set(unidades)):
        resultados=por_clase[clase]
        primera=min((r['fecha_inicio'] for r in resultados),default=None)
        ultima=max((r['fecha_inicio'] for r in resultados),default=None)
        inicio_unidad=min((u['fecha_inicio'] for u in unidades[clase]),default=None)
        c=contexto_clase(clase,primera,ultima,fecha,nacimiento,simulada,sub,len({r['fecha_inicio'].year for r in resultados}))
        roles=sorted({r['rol'] for r in resultados if r.get('rol')}|{u['rol'] for u in unidades[clase] if u.get('rol') and u.get('dni_miembro')==persona.get('dni')})
        etapas.append(dict(c,regatas=len(resultados),inicio_unidad=inicio_unidad,roles=roles,
            mejor_nacional=min((r['posicion_general'] for r in resultados if r.get('nivel')=='Nacional' and r.get('posicion_general') and r['posicion_general']>0),default=None),
            mejor_internacional=min((r['posicion_general'] for r in resultados if r.get('nivel')=='Internacional' and r.get('posicion_general') and r['posicion_general']>0),default=None)))
        if primera:
            agregar('clase:'+clase,primera,'Primera regata',clase,'Primera regata conocida · '+clase,'Primera evidencia de competición en el archivo; no es necesariamente el inicio real en la clase.',None)
        elif inicio_unidad:
            agregar('clase:'+clase,inicio_unidad,'Inicio de unidad',clase,'Unidad registrada · '+clase,'Sin regatas que acrediten esta clase en el archivo hasta la consulta.',None)
    for i,m in enumerate(contenido.get('mediciones',[])):
        if not m.get('fecha') or m['fecha']>fecha:continue
        detalle=' · '.join(f'{etiqueta}: {m[k]} {unidad}' for k,etiqueta,unidad in [('altura','Altura','cm'),('peso','Peso','kg'),('envergadura','Envergadura','cm'),('porcentaje_graso','Grasa corporal','%'),('talla_camiseta','Camiseta','')] if m.get(k) is not None)
        agregar('medicion:'+str(m.get('id_registro',i)),m['fecha'],'Medición',None,'Registro antropométrico'+(' · simulado' if m.get('simulado') else ''),detalle or 'Sin medidas registradas',m)
    for i,r in enumerate(contenido.get('informes',[])):
        if not r.get('fecha') or r['fecha']>fecha:continue
        tecnico=' '.join(r.get(k) or '' for k in ('nombre_tecnico','apellidos_tecnico')).strip()
        agregar('informe:'+str(r.get('id_informe',i)),r['fecha'],'Informe',None,'Informe técnico',tecnico or 'Técnico sin identificar',r)
    etapas.sort(key=lambda c:(c['primera'] or c['inicio_unidad'],c['clase']))
    eventos.sort(key=lambda e:(e['fecha'],TIPOS.index(e['tipo']),e['clave']))
    return dict(eventos=eventos,etapas=etapas)


def filtrar(eventos,*,tipos=None,clases=None,anio=None,todas_regatas=False):
    tipos=set(tipos) if tipos is not None else {'Clases','Resultados','Mediciones','Informes'}
    grupos={'Primera regata':'Clases','Inicio de unidad':'Clases','Top 10':'Resultados','Regata':'Resultados','Medición':'Mediciones','Informe':'Informes'}
    return [e for e in eventos if grupos[e['tipo']] in tipos
        and (todas_regatas or e['tipo']!='Regata')
        and (not clases or e['clase'] is None or e['clase'] in clases)
        and (anio is None or e['fecha'].year==anio)]
