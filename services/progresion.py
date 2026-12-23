"""Señales descriptivas y explicaciones; no alteran el índice ni crean planes."""
from collections import defaultdict
from datetime import date
from statistics import mean
from services.contexto_deportivo import datos_por_completar

ROLES={'Patron':'Patrón','Tripulante':'Tripulante'}


def _fecha(valor):
    # Las lecturas SQLite sin tipo explícito devuelven fechas ISO como texto.
    return date.fromisoformat(valor) if isinstance(valor,str) else valor


def resumir_resultados(resultados, fecha, *, desde=None, clases=()):
    """Últimas cuatro regatas por clase/nivel/rol; deduplicación por competición.

    La fecha inicial de clase usa el archivo disponible, también fuera del periodo.
    Un rol contradictorio en un evento impide usarlo como evidencia de progresión.
    """
    eventos={};primeros={}
    for r in resultados:
        f=_fecha(r.get('fecha_inicio'))
        if f is None or f>fecha:continue
        clase=r['clase']
        primera=_fecha(r.get('primera_regata_clase')) or f
        primeros[clase]=min(primeros.get(clase,primera),primera)
        if desde is not None and f<desde or clases and clase not in clases:continue
        clave=r.get('id_competicion') or (r.get('competicion'),f,clase,r.get('nivel'))
        roles={r['rol']} if r.get('rol') in ROLES else {
            rol for rol,bandera in (('Patron','patron'),('Tripulante','tripulante')) if r.get(bandera)}
        if not roles:roles={'Sin confirmar'}
        if r.get('rol_pendiente'):roles.add('Sin confirmar')
        puesto=r.get('puesto',r.get('posicion_general'))
        if clave not in eventos:
            eventos[clave]=dict(r,puesto=puesto,_roles=set(),fecha_inicio=f,fecha_fin=_fecha(r.get('fecha_fin')) or f)
        e=eventos[clave];e['_roles'].update(roles)
        if puesto is not None and (e['puesto'] is None or puesto<e['puesto']):e['puesto']=puesto
        e['fecha_fin']=max(e['fecha_fin'],_fecha(r.get('fecha_fin')) or f)
    grupos=defaultdict(list)
    for e in eventos.values():
        if e['puesto'] is None or e['puesto']<=0 or len(e['_roles'])!=1:continue
        rol=next(iter(e['_roles']))
        if rol not in ROLES:continue
        grupos[(e['clase'],e.get('nivel'),rol)].append(e)
    tendencias=[]
    for (clase,nivel,rol),rs in grupos.items():
        rs=sorted(rs,key=lambda r:(r['fecha_inicio'],r.get('id_competicion') or 0),reverse=True)
        cuatro=rs[:4]
        if len(cuatro)<4 or min(r['fecha_inicio'] for r in cuatro[:2])<=max(r['fecha_fin'] for r in cuatro[2:]):continue
        anterior=mean(float(r['puesto']) for r in cuatro[2:]);reciente=mean(float(r['puesto']) for r in cuatro[:2])
        tendencias.append(dict(clase_tendencia=clase,nivel_tendencia=nivel,rol_tendencia=rol,
            media_anterior=anterior,media_reciente=reciente,mejora_puestos=anterior-reciente,
            inicio_tendencia=min(r['fecha_inicio'] for r in cuatro),fin_tendencia=max(r['fecha_inicio'] for r in cuatro),
            primera_clase=primeros[clase],evidencia_grupo=len(rs),
            evidencias_tendencia=[dict(competicion=r.get('competicion'),fecha=r['fecha_inicio'],
                puesto=r['puesto'],bloque='Recientes' if i<2 else 'Anteriores') for i,r in enumerate(cuatro)]))
    tendencias.sort(key=lambda t:(t['mejora_puestos']<=0,-t['fin_tendencia'].toordinal(),
        {'Internacional':0,'Nacional':1,'Autonomico':2}.get(t['nivel_tendencia'],3),t['clase_tendencia'],t['rol_tendencia']))
    resumen=dict(participaciones=len(eventos),
        nacionales=sum(e.get('nivel')=='Nacional' for e in eventos.values()),
        internacionales=sum(e.get('nivel')=='Internacional' for e in eventos.values()),
        **{campo:sum(e.get('nivel')==nivel and e['puesto'] is not None and 0<e['puesto']<=10 for e in eventos.values())
           for campo,nivel in [('top10_nacionales','Nacional'),('top10_internacionales','Internacional')]})
    if tendencias:resumen.update(tendencias[0])
    resumen['tendencias']=tendencias
    return resumen


def explicar_seguimiento(persona, fecha=None):
    """Motivos, límites y acciones separados para evitar confundir interés y certeza."""
    motivos=[];limites=[]
    for campo,etiqueta in [('top10_internacionales','internacionales'),('top10_nacionales','nacionales')]:
        n=persona.get(campo) or 0
        if n:motivos.append(f'{n} resultados entre los top 10 {etiqueta} en la selección.')
    mejora=persona.get('mejora_puestos')
    if mejora is not None:
        antes=float(persona['media_anterior']);ahora=float(persona['media_reciente'])
        grupo=' · '.join(str(v) for v in (persona.get('clase_tendencia'),persona.get('nivel_tendencia'),ROLES.get(persona.get('rol_tendencia'))) if v)
        if mejora>0:
            motivos.append(f'Mejora de puestos: {grupo}, media {antes:g} → {ahora:g} ({float(mejora):g} puestos), dos regatas recientes frente a las dos anteriores.')
        else:
            limites.append(f'{grupo}: media {antes:g} → {ahora:g}; sin mejora de puestos en este bloque.')
        if persona.get('inicio_tendencia') and persona.get('fin_tendencia'):
            limites.append(f"Bloque de cuatro regatas: {persona['inicio_tendencia']:%d/%m/%Y}–{persona['fin_tendencia']:%d/%m/%Y}. Hay {persona.get('evidencia_grupo',4)} resultados comparables en la selección.")
        if persona.get('primera_clase'):
            limites.append(f"Primer resultado registrado de {persona['clase_tendencia']}: {persona['primera_clase']:%d/%m/%Y}; no acredita el inicio real ni la continuidad en la clase.")
    else:
        limites.append('Sin bloque comparable: hacen falta cuatro puestos válidos de la misma clase, nivel y rol, con periodos sin solapamiento.')
    deportiva=bool(motivos)
    if not motivos:
        motivos.append('Trayectoria para revisar, sin señal de top 10 nacional/internacional o mejora comparable en esta selección.' if persona.get('participaciones') else 'Sin resultados en el periodo: no hay señal deportiva para valorar.')
    if (persona.get('participaciones') or 0)<4:
        limites.append('Evidencia escasa: menos de cuatro regatas en la selección; un buen resultado aislado necesita contexto técnico.')
    limites.append('Los puestos no corrigen diferencias de flota, rivales o condiciones. La señal no demuestra talento ni garantiza progresión futura.')
    if persona.get('fecha_nacimiento_simulada') or persona.get('edad_simulada'):
        limites.append('Nacimiento simulado: no acredita edad ni elegibilidad. Los puestos y su evolución no usan esa fecha.')
    if persona.get('medicion_simulada'):
        limites.append('Antropometría simulada: no describe el perfil físico real.')
    normalizada=dict(persona)
    if persona.get('edad_simulada'):normalizada['fecha_nacimiento_simulada']=True
    if 'fecha_ultima_medicion' not in normalizada:normalizada['fecha_ultima_medicion']=persona.get('fecha_medicion')
    acciones=datos_por_completar(normalizada)
    for campo,etiqueta in [('fecha_ultima_medicion','Actualizar medición antropométrica'),('fecha_ultimo_informe','Actualizar informe técnico')]:
        f=normalizada.get(campo)
        if fecha and f and (fecha-f).days>365:acciones.append(etiqueta+' (más de 365 días)')
    return dict(motivos=motivos,limites=limites,acciones=acciones,
        destacada=deportiva,etiqueta='Mejora de puestos' if mejora is not None and mejora>0 else 'Resultados destacados' if deportiva else 'Contexto pendiente')


def explicar_propuesta(persona, resultados, fecha):
    resumen=resumir_resultados(resultados,fecha)
    salida=explicar_seguimiento(dict(persona,**resumen),fecha)
    if persona.get('puesto_objetivo')=='Tripulante':
        origen='simulada; verificar con una medición real' if persona.get('medicion_simulada') else 'registrada'
        salida['motivos'].insert(0,f"Referencia para {persona['destino']} · Tripulante: {persona.get('franja_altura','Altura pendiente')} ({persona.get('altura') or 'sin medir'} cm; altura {origen}).")
        salida['limites'].append('La altura agrupa los perfiles; los resultados ordenan dentro de franjas, sexo y cohortes comparables. No es una regla de elegibilidad.')
    elif persona.get('mejor'):
        r=persona['mejor']
        salida['motivos'].insert(0,f"Resultado que más aporta al índice: {r['puesto']}.º en {r.get('competicion') or 'regata sin nombre'} · {r['clase']} · {r['nivel']} · {r['fecha_inicio']:%d/%m/%Y}.")
    if persona.get('adaptacion'):salida['acciones'].append('Valorar adaptación al puesto solicitado')
    salida['tendencias']=resumen['tendencias']
    return salida
