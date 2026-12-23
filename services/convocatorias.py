"""Propuestas descriptivas de transición: lectura, trazabilidad y grupos comparables."""
from datetime import date
from math import isfinite
from collections import defaultdict
from sqlalchemy import Date,bindparam,text
from services.indice_resultados import PESOS_NIVEL as PESOS, valor_resultado, desglose
from services.contexto_deportivo import contexto_clase,perfil_altura
from services.progresion import explicar_propuesta

DESTINOS={
 'ILCA 6':dict(sexo='Femenino',doble=False,procedencias=('ILCA 4','ILCA 6')),
 'ILCA 7':dict(sexo='Masculino',doble=False,procedencias=('ILCA 6','ILCA 7')),
 '470':dict(sexo=None,doble=True,procedencias=('420','470')),
 '49er':dict(sexo='Masculino',doble=True,procedencias=('29er','49er')),
 '49erFX':dict(sexo='Femenino',doble=True,procedencias=('29er','49erFX','49er')),
 'Nacra 17':dict(sexo=None,doble=True,procedencias=('Nacra 15','Nacra 17')),
}


def contexto(engine,hasta):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text('''SELECT cl.nombre,MAX(co.fecha_inicio) ultima,
            COUNT(co.id_competicion) regatas FROM public.clase cl
            LEFT JOIN public.competicion co ON co.id_clase=cl.id_clase AND co.fecha_inicio<=:hasta
            GROUP BY cl.id_clase,cl.nombre ORDER BY cl.nombre''').columns(ultima=Date()),dict(hasta=hasta)).mappings()]


def cargar_evidencias(engine,clases,desde,hasta,federacion=None,club=None,*,incluir_sin_resultados=False):
    """Una consulta para resultados, roles y última medición. Sin recorte alfabético."""
    if not isinstance(clases,(list,tuple)) or not clases or any(not isinstance(c,str) or not c.strip() for c in clases):
        raise ValueError('Elige al menos una clase de procedencia.')
    if type(desde) is not date or type(hasta) is not date or desde>hasta:
        raise ValueError('Revisa el periodo deportivo.')
    condiciones=[];parametros=dict(clases=tuple(dict.fromkeys(clases)),desde=desde,hasta=hasta)
    if type(incluir_sin_resultados) is not bool:raise ValueError('Revisa el ámbito de resultados.')
    if not incluir_sin_resultados:condiciones.append('r.id_competicion IS NOT NULL')
    for valor,campo in ((federacion,'federacion'),(club,'club')):
        if valor is not None:
            if type(valor) is not int or valor<=0:raise ValueError('Selecciona un ámbito válido.')
            condiciones.append(('c.id_federacion' if campo=='federacion' else 'd.id_club')+'=:'+campo)
            parametros[campo]=valor
    dialecto=getattr(getattr(engine,'dialect',None),'name','postgresql')
    simulada=('COALESCE(d.fecha_nacimiento_simulada,FALSE)' if dialecto=='sqlite' else
        "COALESCE((to_jsonb(d)->>'fecha_nacimiento_simulada')::boolean,FALSE)")
    consulta=text('''WITH historial AS (
        SELECT fp.dni_deportista,co.id_clase,MIN(co.fecha_inicio) primera_regata_clase,
            MAX(co.fecha_inicio) ultima_regata_clase,
            COUNT(DISTINCT SUBSTR(CAST(co.fecha_inicio AS TEXT),1,4)) temporadas_clase,
            MAX(CASE WHEN fp.rol='Patron' THEN 1 ELSE 0 END) patron_historico,
            MAX(CASE WHEN fp.rol='Tripulante' THEN 1 ELSE 0 END) tripulante_historico
        FROM public.participa_en p JOIN public.forma_parte fp USING(id_unidad)
        JOIN public.competicion co USING(id_competicion) JOIN public.clase cl ON cl.id_clase=co.id_clase
        WHERE cl.nombre IN :clases AND co.fecha_inicio<=:hasta
        GROUP BY fp.dni_deportista,co.id_clase
    ), resultados AS (
        SELECT fp.dni_deportista,co.id_clase,co.id_competicion,co.nombre competicion,
            co.fecha_inicio,MAX(co.fecha_fin) fecha_fin,co.nivel,MIN(p.posicion_general) puesto,
            MAX(CASE WHEN fp.rol='Patron' THEN 1 ELSE 0 END) patron,
            MAX(CASE WHEN fp.rol='Tripulante' THEN 1 ELSE 0 END) tripulante,
            MAX(CASE WHEN fp.rol IN ('Patron','Tripulante') THEN 0 ELSE 1 END) rol_pendiente
        FROM public.participa_en p JOIN public.forma_parte fp USING(id_unidad)
        JOIN public.competicion co USING(id_competicion) JOIN public.clase cl ON cl.id_clase=co.id_clase
        WHERE cl.nombre IN :clases AND co.fecha_inicio BETWEEN :desde AND :hasta
        GROUP BY fp.dni_deportista,co.id_clase,co.id_competicion,co.nombre,co.fecha_inicio,co.nivel
    ), medidas AS (
        SELECT m.*,ROW_NUMBER() OVER(PARTITION BY dni_deportista ORDER BY simulado ASC,fecha DESC,id_registro DESC) orden
        FROM public.registro_antropometrico m WHERE fecha<=:hasta
    ), informes AS (
        SELECT dni_deportista,MAX(fecha) AS fecha_ultimo_informe FROM public.informe
        WHERE fecha<=:hasta GROUP BY dni_deportista
    )
    SELECT d.dni,d.nombre,d.apellidos,d.fecha_nacimiento,'''+simulada+''' AS fecha_nacimiento_simulada,d.sexo,d.id_club,c.nombre club,
        c.id_federacion,f.nombre federacion,cl.nombre clase,cl.numero_tripulantes,r.*,
        h.primera_regata_clase,h.ultima_regata_clase,h.temporadas_clase,
        h.patron_historico,h.tripulante_historico,
        m.fecha fecha_medicion,m.simulado AS medicion_simulada,m.altura,m.peso,m.envergadura,
        i.fecha_ultimo_informe
    FROM historial h JOIN public.deportista d ON d.dni=h.dni_deportista
    LEFT JOIN resultados r ON r.dni_deportista=h.dni_deportista AND r.id_clase=h.id_clase
    JOIN public.clase cl ON cl.id_clase=h.id_clase
    LEFT JOIN public.club c ON c.id_club=d.id_club LEFT JOIN public.federacion f ON f.id_federacion=c.id_federacion
    LEFT JOIN medidas m ON m.dni_deportista=d.dni AND m.orden=1
    LEFT JOIN informes i ON i.dni_deportista=d.dni
    '''+(' WHERE '+' AND '.join(condiciones) if condiciones else '')+'''
    ORDER BY d.dni,cl.nombre,r.fecha_inicio,r.id_competicion''').bindparams(bindparam('clases',expanding=True)).columns(
        fecha_nacimiento=Date(),fecha_inicio=Date(),fecha_fin=Date(),fecha_medicion=Date(),fecha_ultimo_informe=Date(),primera_regata_clase=Date(),ultima_regata_clase=Date())
    with engine.connect() as c:return [dict(r) for r in c.execute(consulta,parametros).mappings()]


def proponer(evidencias,*,destino,fecha,rol='Patron',sexo=None,edad_min=None,edad_max=None,
             exigir_rol=True,altura_min=None,altura_max=None,peso_min=None,peso_max=None,categoria_sub=None):
    if destino not in DESTINOS or type(fecha) is not date or rol not in ('Patron','Tripulante'):
        raise ValueError('Selecciona una embarcación y un puesto válidos.')
    if not DESTINOS[destino]['doble'] and rol!='Patron':raise ValueError('La embarcación es individual.')
    if sexo not in (None,'Femenino','Masculino'):raise ValueError('Selecciona un sexo válido.')
    if DESTINOS[destino]['sexo'] and sexo not in (None,DESTINOS[destino]['sexo']):
        raise ValueError('El sexo del puesto no coincide con el evento seleccionado.')
    if type(exigir_rol) is not bool:raise ValueError('Revisa el criterio de experiencia.')
    if categoria_sub is not None and (type(categoria_sub) is not int or not 1<=categoria_sub<=120):
        raise ValueError('Selecciona una categoría de edad válida.')
    if any(v is not None and type(v) is not int for v in (edad_min,edad_max)):
        raise ValueError('La edad se expresa en años completos.')
    for minimo,maximo in ((edad_min,edad_max),(altura_min,altura_max),(peso_min,peso_max)):
        if any(v is not None and (isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<0) for v in (minimo,maximo)) or (minimo is not None and maximo is not None and minimo>maximo):
            raise ValueError('Revisa los rangos de edad y medidas.')
    sexo=DESTINOS[destino]['sexo'] or sexo
    grupos=defaultdict(list)
    for r in evidencias:
        if r.get('fecha_inicio') and r['fecha_inicio']>fecha:continue
        if r.get('primera_regata_clase') and r['primera_regata_clase']>fecha:continue
        clave=(r['dni'],None if rol=='Tripulante' else r['clase'])
        grupos[clave].append(r)
    propuestas=[];excluidos=0
    for apariciones in grupos.values():
        eventos={}
        for r in apariciones:
            if not r.get('id_competicion') or not r.get('fecha_inicio'):continue
            anterior=eventos.get(r['id_competicion'])
            if anterior is None or r.get('puesto') is not None and (anterior.get('puesto') is None or r['puesto']<anterior['puesto']):eventos[r['id_competicion']]=r
        resultados=list(eventos.values());p=dict(apariciones[0]);pendientes=[]
        nacimiento=p.get('fecha_nacimiento')
        edad=fecha.year-nacimiento.year-((fecha.month,fecha.day)<(nacimiento.month,nacimiento.day)) if nacimiento else None
        if nacimiento and (nacimiento>fecha or edad_min is not None and edad<edad_min or edad_max is not None and edad>edad_max):
            excluidos+=1;continue
        if sexo and p.get('sexo') and p['sexo']!=sexo:excluidos+=1;continue
        if edad is None:pendientes.append('Confirmar fecha de nacimiento')
        if not p.get('sexo'):pendientes.append('Confirmar sexo del puesto')
        roles={r for e in apariciones for r,k in (('Patron','patron'),('Tripulante','tripulante')) if e.get(k) or e.get(k+'_historico')}
        if DESTINOS[destino]['doble'] and rol not in roles and exigir_rol:
            if roles:excluidos+=1;continue
            pendientes.append('Confirmar experiencia en el puesto')
        fuera=False
        for campo,minimo,maximo in (('altura',altura_min,altura_max),('peso',peso_min,peso_max)):
            if minimo is None and maximo is None:continue
            valor=p.get(campo)
            if valor is None:pendientes.append('Completar '+campo)
            elif minimo is not None and valor<minimo or maximo is not None and valor>maximo:fuera=True
        if fuera:excluidos+=1;continue
        fisico=perfil_altura(destino,p.get('sexo'),p.get('altura')) if rol=='Tripulante' else {}
        if rol=='Tripulante' and (fisico['nivel_altura'] is None or fisico['nivel_altura']==0):
            pendientes.append(fisico['franja_altura'])
        if p.get('medicion_simulada'):pendientes.append('Verificar antropometría simulada')
        calculo=desglose(resultados,fecha)
        valorados=[r for r in calculo['resultados'] if r['incluido']]
        if not valorados and rol!='Tripulante':excluidos+=1;continue
        indice=calculo['indice']
        mejores={nivel:min((r['puesto'] for r in valorados if r['nivel']==nivel),default=None) for nivel in PESOS}
        edad_grupo=f'{edad//2*2}–{edad//2*2+1} años' if edad is not None else 'Nacimiento pendiente'
        simulada=bool(nacimiento and p.get('fecha_nacimiento_simulada'))
        if simulada:edad_grupo+=' · simulada'
        experiencias=[]
        for clase in sorted({r['clase'] for r in apariciones}):
            rs=[r for r in apariciones if r['clase']==clase]
            primera=min((r.get('primera_regata_clase') or r.get('fecha_inicio') for r in rs if r.get('primera_regata_clase') or r.get('fecha_inicio')),default=None)
            ultima=max((r.get('ultima_regata_clase') or r.get('fecha_inicio') for r in rs if r.get('ultima_regata_clase') or r.get('fecha_inicio')),default=None)
            experiencias.append(contexto_clase(clase,primera,ultima,fecha,nacimiento,simulada,categoria_sub,rs[0].get('temporadas_clase')))
        if categoria_sub and experiencias and experiencias[0]['limite_categoria'] and experiencias[0]['limite_categoria']['finalizada']:
            excluidos+=1;continue
        if rol=='Tripulante':p['clase']=' / '.join(x['clase'] for x in experiencias)
        propuestas.append(dict(p,destino=destino,puesto_objetivo=rol,edad=edad,grupo_edad=edad_grupo,
            edad_simulada=simulada,experiencias=experiencias,**fisico,
            estado='Por confirmar' if pendientes else 'Para observación',pendientes=pendientes,
            indice=indice,regatas=len(resultados),mejores=mejores,ultima=max((r['fecha_inicio'] for r in resultados),default=None),
            roles=sorted(roles),adaptacion=DESTINOS[destino]['doble'] and rol not in roles,evidencias=valorados,
            mejor=valorados[0] if valorados else None))
        propuestas[-1]['explicacion']=explicar_propuesta(propuestas[-1],apariciones,fecha)
    if rol=='Tripulante':
        propuestas.sort(key=lambda p:(-(p['nivel_altura'] if p['nivel_altura'] is not None else -1),p.get('sexo') or 'Sin registrar',p['edad'] is None,
            p['edad']//2 if p['edad'] is not None else 0,-p['indice'],p['dni']))
    else:
        propuestas.sort(key=lambda p:(p['clase'],p['edad'] is None,(p['edad']//2 if p['edad'] is not None else 0),
            -p['indice'],-valor_resultado(p['mejor']['nivel'],p['mejor']['puesto'],p['mejor']['clase']),-p['ultima'].toordinal(),p['dni']))
    return dict(propuestas=propuestas,excluidos=excluidos)
