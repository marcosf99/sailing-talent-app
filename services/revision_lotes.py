"""Revisión explícita por lotes: propuestas de lectura y escrituras atómicas."""
from difflib import SequenceMatcher
from contextlib import contextmanager
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import hashlib
import json

from sqlalchemy.exc import IntegrityError

from database import importaciones as datos
from services import importaciones as base
from services import revision_participantes as revision
from services import resultados_importados as resultados
from services.deportistas import ValidacionError, ConflictoError, documento_provisional_lote


def _huella(valor):
    return hashlib.sha256(json.dumps(valor, sort_keys=True, default=str).encode()).hexdigest()


def _contenido(c, identificador, bloquear=False):
    imp = base._editable(c, identificador) if bloquear else datos.obtener_importacion(c, identificador)
    if imp is None:
        raise ValidacionError('El borrador ya no existe.')
    participantes=datos.listar_participantes(c, identificador)
    return {'importacion': imp, 'filas': datos.listar_filas(c, identificador,importacion=imp,participantes=participantes),
            'participantes': participantes}


def _pendientes(contenido):
    filas = {f['id_fila']: f for f in contenido['filas']
             if f['cumple_criterio'] is True and f['estado'] not in ('importada', 'excluida')
             and base.evaluar_seleccion(contenido['importacion']['nivel'], f['posicion_general'],
                                       f['numero_vela_original'])['cumple_criterio'] is True}
    return [{**p, 'fila': filas[p['id_fila']]} for p in contenido['participantes']
            if p['id_fila'] in filas and not p['dni_deportista_confirmado']
            and p.get('estado') != 'descartado']


def _grupos(contenido):
    grupos = {}
    for p in _pendientes(contenido):
        if p['id_club_identificado'] is not None:
            continue  # Una decisión ya confirmada no vuelve a ser tarea pendiente.
        normal = revision.normalizar(p.get('club_original'))
        if not normal:
            continue  # La ausencia de texto no identifica un club compartido.
        grupo = grupos.setdefault(normal, {'normalizado': normal, 'textos': set(), 'participantes': []})
        grupo['textos'].add(p['club_original'])
        grupo['participantes'].append(p)
    for grupo in grupos.values():
        grupo['textos'] = sorted(grupo['textos'])
        grupo['version'] = _huella([grupo['normalizado'], grupo['textos'],
            [(p['id_participante_importado'], revision.version_participante(p)) for p in grupo['participantes']]])
    return list(grupos.values())


def _sugerir_club(grupo, clubes, aliases):
    conocidos = {p['id_club_identificado'] for p in grupo['participantes']}
    if len(conocidos) == 1 and None not in conocidos:
        return next(iter(conocidos)), 'Identificado en esta revisión'
    if len(conocidos) > 1:
        return None, 'Hay decisiones distintas: revisar individualmente'
    alias = {a['id_club'] for a in aliases if a['texto_normalizado'] == grupo['normalizado']}
    if len(alias) == 1:
        return next(iter(alias)), 'Equivalencia confirmada anteriormente'
    if alias:
        return None, 'Equivalencia ambigua'
    exactos = [c for c in clubes if revision.normalizar(c['nombre']) == grupo['normalizado']
               or revision._club_normalizado(c['nombre']) == revision._club_normalizado(grupo['textos'][0])]
    if len(exactos) == 1:
        return exactos[0]['id_club'], 'Coincide el nombre o su abreviatura'
    if exactos:
        return None, 'Varios clubes coinciden con el texto'
    ordenados = sorted(((SequenceMatcher(None, revision._club_normalizado(grupo['textos'][0]),
                                        revision._club_normalizado(c['nombre'])).ratio(), c['id_club'])
                        for c in clubes), reverse=True)
    if ordenados and ordenados[0][0] >= .7 and (len(ordenados) == 1 or ordenados[0][0]-ordenados[1][0] >= .08):
        return ordenados[0][1], 'Sugerencia por texto: comprobar'
    return None, 'Seleccionar un club o dejar pendiente'


def _version_ficha(ficha):
    return _huella({k: ficha.get(k) for k in ('dni', 'nombre', 'apellidos', 'fecha_nacimiento', 'sexo', 'id_club', 'memoria_nombres')})


def validar_umbral_altas(valor):
    if isinstance(valor,bool):
        raise ValidacionError('El umbral debe estar entre 0,65 y 0,85.')
    try:umbral=Decimal(str(valor))
    except (InvalidOperation,ValueError,TypeError):raise ValidacionError('El umbral debe estar entre 0,65 y 0,85.') from None
    if not umbral.is_finite() or not Decimal('.65')<=umbral<=Decimal('.85'):
        raise ValidacionError('El umbral debe estar entre 0,65 y 0,85.')
    return umbral


def plan_altas_automaticas(contenido, propuestas, umbral='.75'):
    """Plan sin escrituras; solo identidades débiles y equipos completos."""
    umbral=validar_umbral_altas(umbral)
    decisiones,pendientes=[],[]
    maximas={}
    for r in propuestas:
        p=r['participante'];candidatos=r.get('candidatos',[])
        nombre,apellidos=revision.nombre_inicial(p)
        motivo=None
        if any('indice_similitud' not in x for x in candidatos) or (r['coincidencias'] and not candidatos):
            motivo='Falta actualizar las similitudes.'
        else:
            maxima=max((Decimal(str(x['indice_similitud'])) for x in candidatos),default=Decimal(0))
            maximas[p['id_participante_importado']]=maxima
            if maxima>=umbral:motivo='Coincidencia igual o superior al umbral: revisar identidad.'
            elif any(x.get('nombre_abreviado') for x in candidatos):
                motivo='Nombre compatible con una abreviatura o un apellido omitido: revisar identidad.'
        if motivo is None and (not nombre.strip() or not apellidos.strip()):
            motivo='Falta confirmar nombre y apellidos.'
        if motivo is None and not any(p not in {'de','del','la','las','los','y','da','do','dos','das'}
                for p in revision.normalizar(apellidos).split()):
            motivo='El apellido está incompleto en la clasificación: confirma la identidad antes de crear la ficha.'
        if motivo is None and p['id_club_identificado'] is None and (p.get('club_original') or '').strip():
            motivo='Falta identificar el club.'
        if motivo is None and p['fila'].get('datos_originales',{}).get('avisos_extraccion'):
            motivo='La extracción de nombres tiene avisos pendientes.'
        if motivo:
            pendientes.append(dict(participante=p['id_participante_importado'],puesto=p['fila']['posicion_general'],nombre=p['nombre_original'],motivo=motivo))
            continue
        campos=dict(
            nombre=nombre,apellidos=apellidos,
            fecha_nacimiento=p['fecha_nacimiento_propuesta'],sexo=p['sexo_propuesto'],
            id_club=p['id_club_identificado'],rol_propuesto=('Patron' if contenido['importacion']['numero_tripulantes']==1 else p['rol_propuesto']),
            recordar_nombre=p['id_club_identificado'] is not None,
            observaciones_revision=f'Alta automática: similitud máxima {maximas[p["id_participante_importado"]]} inferior al umbral {umbral}; identificador TEMP- pendiente de DNI.')
        try:
            revision._validar_campos({**campos,'dni':'TEMP-VALIDACION'},completo=True)
            fecha=contenido['importacion'].get('fecha_inicio_propuesta')
            if campos['fecha_nacimiento'] and fecha and campos['fecha_nacimiento']>fecha:
                raise ValidacionError('El nacimiento es posterior a la regata.')
        except ValidacionError as error:
            pendientes.append(dict(participante=p['id_participante_importado'],puesto=p['fila']['posicion_general'],nombre=p['nombre_original'],motivo=str(error)))
            continue
        decisiones.append(dict(participante=p['id_participante_importado'],version=r['version'],campos=campos))
    # Comparar también las identidades nuevas entre sí, en ambas direcciones.
    personas={r['participante']['id_participante_importado']:r['participante'] for r in propuestas}
    fichas=[dict(d['campos'],dni='ALTA-'+str(d['participante']),club=None,federacion=None) for d in decisiones]
    ids_por_dni={f['dni']:d['participante'] for f,d in zip(fichas,decisiones)}
    dudosas=set()
    for d,f in zip(decisiones,fichas):
        p=personas[d['participante']]
        candidatos=revision._candidatos(None,p,fichas=[otra for otra in fichas if otra['dni']!=f['dni']],aliases=[])
        for otra in candidatos:
            if otra['indice_similitud']>=umbral or otra.get('nombre_abreviado'):
                dudosas.update((d['participante'],ids_por_dni[otra['dni']]))
    faltas=incidencias_altas(contenido,[d for d in decisiones if d['participante'] not in dudosas])
    preparadas=[]
    for d in decisiones:
        p=personas[d['participante']]
        motivo=('Se parece a otra alta del mismo documento: revisar ambas identidades.' if d['participante'] in dudosas
                else faltas.get(p['id_fila']))
        if motivo:pendientes.append(dict(participante=d['participante'],puesto=p['fila']['posicion_general'],nombre=p['nombre_original'],motivo=motivo))
        else:preparadas.append(d)
    return dict(decisiones=preparadas,pendientes=pendientes,maximas=maximas,umbral=str(umbral))


def _propuestas(c, contenido, fichas, aliases):
    salida = []
    for p in _pendientes(contenido):
        candidatos = revision._candidatos(c, p, limite=5, fichas=fichas, aliases=aliases)
        propuesta, motivo = None, 'Sin coincidencia suficiente: revisión individual'
        if candidatos:
            primero = candidatos[0]
            documento = (p.get('documento_propuesto') or '').upper()
            exacto = bool(documento and documento == primero['dni'].upper()
                          and sum(f['dni'].upper() == documento for f in fichas) == 1)
            clara = (primero['indice_similitud'] >= Decimal('.75') and (len(candidatos) == 1
                     or primero['indice_similitud']-candidatos[1]['indice_similitud'] >= Decimal('.05')))
            nacimiento = p.get('fecha_nacimiento_propuesta')
            compatible = not (nacimiento and primero.get('fecha_nacimiento') and nacimiento != primero['fecha_nacimiento'])
            recordadas = [f for f in candidatos if f.get('variante_confirmada')]
            if not documento and len(recordadas) == 1:
                primero = recordadas[0]
                clara = True
                compatible = not (nacimiento and primero.get('fecha_nacimiento') and nacimiento != primero['fecha_nacimiento'])
            if exacto or (clara and compatible and not primero.get('conflicto_contexto')):
                propuesta = {**primero, 'version_ficha': _version_ficha(primero)}
                motivo = primero['motivos']
            else:
                motivo = 'Coincidencias ambiguas: revisión individual'
        salida.append({'participante': p, 'version': revision.version_participante(p),
                       'propuesta': propuesta, 'motivo': motivo, 'coincidencias': len(candidatos),
                       'candidatos': candidatos})
    documentos = [r['propuesta']['dni'] for r in salida if r['propuesta']]
    confirmados = {p['dni_deportista_confirmado'] for p in contenido['participantes']
                   if p['dni_deportista_confirmado'] and any(
                       f['id_fila'] == p['id_fila'] and f['cumple_criterio'] is True and f['estado'] != 'excluida'
                       for f in contenido['filas'])}
    for r in salida:
        if r['propuesta'] and (documentos.count(r['propuesta']['dni']) > 1 or r['propuesta']['dni'] in confirmados):
            r['propuesta'] = None
            r['motivo'] = 'La ficha aparece en otra posición de esta clasificación: revisión individual'
    return salida


def incidencias_altas(contenido, decisiones):
    """Simula solo las identidades seleccionadas, sin escribir fichas ni resultados."""
    cambios = {d['participante']: d['campos'] for d in decisiones}
    personas = []
    afectadas = set()
    for p in contenido['participantes']:
        campos = cambios.get(p['id_participante_importado'])
        if campos is not None:
            afectadas.add(p['id_fila'])
            p = {**p, 'dni_deportista_confirmado': 'ALTA-' + str(p['id_participante_importado']),
                 'estado': 'nuevo_confirmado', 'rol_propuesto': (
                     'Patron' if contenido['importacion']['numero_tripulantes'] == 1
                     else campos.get('rol_propuesto'))}
        personas.append(p)
    previsto = {**contenido, 'participantes': personas}
    salida = {}
    for fila in contenido['filas']:
        if fila['id_fila'] not in afectadas:
            continue
        errores = resultados.incidencias(previsto, fila)
        pendientes = [p['nombre_original'] for p in resultados.miembros_fila(previsto, fila)
                      if not p['dni_deportista_confirmado']]
        if pendientes:
            errores = ['Falta revisar o seleccionar a: ' + ', '.join(pendientes)] + errores
        if errores:
            salida[fila['id_fila']] = f"Puesto {fila['posicion_general']}: " + ' '.join(errores)
    return salida


def similitudes_altas(contenido, decisiones):
    """Coincidencias entre personas seleccionadas, todavía fuera del catálogo."""
    personas = {p['id_participante_importado']:p for p in contenido['participantes']}
    previas, salida = [], []
    for d in decisiones:
        campos = d['campos']
        p = personas[d['participante']]
        propuesta = {**p, 'nombre_propuesto':campos.get('nombre'),
                     'apellidos_propuestos':campos.get('apellidos')}
        for c in revision._candidatos(None, propuesta, fichas=previas, aliases=[]):
            salida.append({'Participante': (campos.get('nombre') or '') + ' ' + (campos.get('apellidos') or ''),
                           'Otra alta del lote':c['nombre'] + ' ' + c['apellidos']})
        previas.append(dict(campos,dni='ALTA-'+str(d['participante']),club=None,
                            federacion=None,id_federacion=None))
    return salida


def cargar_resumen(engine, identificador):
    base._entero(identificador, 'id_importacion')
    with engine.connect() as c:
        contenido = _contenido(c, identificador)
        clubes, aliases, fichas = datos.clubes_revision(c), datos.aliases_revision(c,contenido['importacion'].get('huella_documento')), datos.fichas_revision(c)
        grupos = []
        for g in _grupos(contenido):
            club, motivo = _sugerir_club(g, clubes, aliases)
            grupos.append({**g, 'id_club_propuesto': club, 'motivo': motivo})
        return {'grupos_club': grupos, 'propuestas': _propuestas(c, contenido, fichas, aliases),
                'version': resultados.version_resultados(contenido)}


def confirmar_clubes(engine, identificador, decisiones, *, confirmar=False):
    if confirmar is not True or not isinstance(decisiones, list) or not decisiones:
        raise ValidacionError('Selecciona y confirma las equivalencias de clubes que has revisado.')
    try:
        with engine.begin() as c:
            contenido = _contenido(c, identificador, True)
            grupos = {g['normalizado']: g for g in _grupos(contenido)}
            vistos, total = set(), 0
            for d in decisiones:
                if not isinstance(d, dict) or set(d) != {'normalizado', 'id_club', 'recordar', 'version'}:
                    raise ValidacionError('Una decisión de club contiene campos inválidos.')
                normal = d['normalizado']
                if not isinstance(normal, str) or normal in vistos or normal not in grupos:
                    raise ConflictoError('Los clubes pendientes han cambiado. Actualiza la revisión.')
                vistos.add(normal)
                grupo = grupos[normal]
                if d['version'] != grupo['version']:
                    raise ConflictoError('Cambió una de las revisiones del club. Actualiza antes de guardar.')
                club = base._entero(d['id_club'], 'id_club')
                if type(d['recordar']) is not bool or not datos.existe_club(c, club):
                    raise ValidacionError('Selecciona un club existente y una opción de equivalencia válida.')
                if d['recordar']:
                    texto = base._texto(grupo['textos'][0], 'texto_alias', 250, True)
                    base._texto(normal, 'texto_normalizado', 250, True)
                    if datos.recordar_alias_revision(c, texto, normal, club) != [club]:
                        raise ConflictoError('La abreviatura ya corresponde a otro club. Puedes aplicarla solo a este documento sin recordar la equivalencia.')
                datos.identificar_clubes_lote(c, [p['id_participante_importado'] for p in grupo['participantes']], club)
                total += len(grupo['participantes'])
            datos.marcar_en_revision(c, identificador)
            return {'clubes': len(vistos), 'participantes': total}
    except IntegrityError:
        raise ConflictoError('No se guardó el lote de clubes: una equivalencia o referencia ha cambiado. Actualiza la revisión.') from None


def confirmar_vinculos(engine, identificador, decisiones, version, *, confirmar=False, datos_resultado=None):
    if confirmar is not True or not isinstance(decisiones, list) or not decisiones:
        raise ValidacionError('Selecciona y confirma las vinculaciones revisadas.')
    try:
        with engine.begin() as c:
            contenido = _contenido(c, identificador, True)
            if not isinstance(version, str) or version != resultados.version_resultados(contenido):
                raise ConflictoError('El borrador cambió. Actualiza la revisión antes de confirmar el lote.')
            fichas, aliases = datos.fichas_revision(c), datos.aliases_revision(c,contenido['importacion'].get('huella_documento'))
            clubes_validos = {cl['id_club'] for cl in datos.clubes_revision(c)}
            if datos_resultado is not None:
                fecha_regata = resultados._metadatos(datos_resultado)['fecha_inicio']
            else:
                competicion = datos.referencia_competicion(c, contenido['importacion']['id_competicion']) if contenido['importacion']['id_competicion'] else None
                fecha_regata = competicion['fecha_inicio'] if competicion else contenido['importacion']['fecha_inicio_propuesta']
            propuestas = {r['participante']['id_participante_importado']: r for r in _propuestas(c, contenido, fichas, aliases)}
            vistos, documentos, preparadas = set(), set(), []
            seleccionadas = {f['id_fila'] for f in contenido['filas'] if f['cumple_criterio'] is True and f['estado'] != 'excluida'}
            confirmados = {p['dni_deportista_confirmado'] for p in contenido['participantes']
                           if p['id_fila'] in seleccionadas and p['dni_deportista_confirmado']}
            for d in decisiones:
                if not isinstance(d, dict) or not {'participante', 'dni', 'version_ficha', 'rol'} <= set(d) or set(d) - {'participante', 'dni', 'version_ficha', 'rol', 'recordar_nombre'}:
                    raise ValidacionError('Una vinculación contiene campos inválidos.')
                ident = base._entero(d['participante'], 'id_participante_importado')
                if ident in vistos or ident not in propuestas:
                    raise ConflictoError('Un participante está repetido o ya no está pendiente.')
                vistos.add(ident)
                r, dni = propuestas[ident], d['dni']
                if type(d.get('recordar_nombre',False)) is not bool:
                    raise ValidacionError('Confirma si quieres recordar los nombres del lote.')
                p = r['participante']
                if d.get('recordar_nombre') and p['id_club_identificado'] is None:
                    raise ValidacionError(f"{p['nombre_original']}: confirma el club de la fuente antes de recordar el nombre.")
                contexto = f"Puesto {p['fila']['posicion_general']} · {p['nombre_original']}: "
                ficha = r['propuesta']
                if not ficha or dni != ficha['dni'] or d['version_ficha'] != ficha['version_ficha']:
                    raise ConflictoError(contexto + 'La ficha propuesta cambió o necesita revisión individual. Actualiza las propuestas.')
                if dni in documentos or dni in confirmados:
                    raise ConflictoError(contexto + 'La misma ficha aparece en varias posiciones de esta clasificación. Revisa las identidades individualmente.')
                documentos.add(dni)
                rol = 'Patron' if contenido['importacion']['numero_tripulantes'] == 1 else d['rol']
                if rol not in ('Patron', 'Tripulante'):
                    raise ValidacionError(contexto + 'Confirma su rol: patrón o tripulante.')
                p = r['participante']
                if p['id_club_identificado'] is not None and p['id_club_identificado'] not in clubes_validos:
                    raise ValidacionError(contexto + 'El club seleccionado ya no existe.')
                if ficha['fecha_nacimiento'] and fecha_regata and ficha['fecha_nacimiento'] > fecha_regata:
                    raise ValidacionError(contexto + 'La ficha nació el ' + resultados._fecha_aviso(ficha['fecha_nacimiento']) + ', después del inicio de la regata (' + resultados._fecha_aviso(fecha_regata) + '). Revisa la identidad o las fechas.')
                campos = dict(dni=p['documento_propuesto'], nombre=p['nombre_propuesto'],
                    apellidos=p['apellidos_propuestos'], fecha_nacimiento=p['fecha_nacimiento_propuesta'],
                    sexo=p['sexo_propuesto'], id_club=p['id_club_identificado'], rol_propuesto=rol,
                    observaciones_revision=p['observaciones_revision'])
                preparadas.append((ident, campos, r['version'], dni))
            # Ninguna escritura se confirma hasta que se validan todas las filas.
            datos.marcar_en_revision(c,identificador)
            datos.guardar_vinculos_lote(c, [dict(id=ident,dni=dni,rol=campos['rol_propuesto'])
                                          for ident,campos,_,dni in sorted(preparadas)])
            from services import memoria_nombres
            memoria_nombres.guardar_lote(c,[(propuestas[d['participante']]['participante'],d['dni'],'variante')
                for d in decisiones if d.get('recordar_nombre')])
            actual = _contenido(c, identificador)
            afectadas = {propuestas[i]['participante']['id_fila'] for i in vistos}
            estados = []
            for f in actual['filas']:
                if f['id_fila'] in afectadas:
                    estado,incidencias = revision.estado_fila(f,resultados.miembros_fila(actual,f),actual['importacion']['numero_tripulantes'])
                    estados.append(dict(id=f['id_fila'],estado=estado,incidencias=incidencias))
                    f.update(estado=estado,incidencias=incidencias)
                if f['id_fila'] in afectadas and actual['importacion']['numero_tripulantes'] == 2:
                    miembros = [p for p in actual['participantes'] if p['id_fila'] == f['id_fila'] and p['dni_deportista_confirmado']]
                    if len(miembros) == 2 and sorted(p['rol_propuesto'] or '' for p in miembros) != ['Patron', 'Tripulante']:
                        raise ValidacionError(resultados.contexto_fila(actual, f) + ': una tripulación completa necesita un patrón y un tripulante. No se guardó el lote.')
            datos.estados_filas_lote(c,estados)
            salida = {'vinculados': len(preparadas), 'resultados_preparados': len(resultados.filas_preparadas(actual))}
            if datos_resultado is not None:
                afectadas = {propuestas[i]['participante']['id_fila'] for i in vistos}
                listas = [f['id_fila'] for f in resultados.filas_preparadas(actual) if f['id_fila'] in afectadas]
                pendientes = []
                for f in actual['filas']:
                    if f['id_fila'] not in afectadas - set(listas):
                        continue
                    miembros = resultados.miembros_fila(actual, f)
                    # Vincular una persona no exige inventar la identidad de su pareja.
                    # Se conserva el vínculo; el resultado espera a completar el equipo.
                    if (len(miembros) == actual['importacion']['numero_tripulantes']
                            and any(not p['dni_deportista_confirmado'] for p in miembros)
                            and f['posicion_general'] is not None and f['puntos'] is not None):
                        pendientes.append(f['id_fila'])
                    else:
                        raise ValidacionError(f"Puesto {f['posicion_general']}: " +
                            ' '.join(resultados.incidencias(actual, f)) + ' No se guardó el lote.')
                salida['resultados_incorporados'] = resultados.incorporar_en_conexion(
                    c, identificador, listas, datos_resultado, resultados.version_resultados(actual)) if listas else 0
                if pendientes:
                    salida['equipos_pendientes'] = len(pendientes)
            return salida
    except IntegrityError:
        raise ConflictoError('No se guardó ninguna vinculación del lote: hay identidades o referencias incompatibles. Actualiza y revisa los datos.') from None


def guardar_en_proveedor(proveedor, operacion, identificador, decisiones, version=None, datos_resultado=None):
    from database.database import crear_engine
    motor = crear_engine(proveedor)
    try:
        if operacion == 'clubes':
            return confirmar_clubes(motor, identificador, decisiones, confirmar=True)
        if operacion == 'vinculos':
            return confirmar_vinculos(motor, identificador, decisiones, version, confirmar=True)
        if operacion == 'vinculos_resultados':
            if datos_resultado is None:
                raise ValidacionError('Completa los datos de la regata antes de incorporar el lote.')
            return confirmar_vinculos(motor, identificador, decisiones, version, confirmar=True,
                                      datos_resultado=datos_resultado)
        if operacion == 'altas_resultados':
            return crear_nuevos(motor, identificador, decisiones, version, datos_resultado, confirmar=True)
        if operacion == 'altas_automaticas':
            if not isinstance(decisiones,dict) or set(decisiones)!={'umbral'}:
                raise ValidacionError('Confirma el umbral de las altas automáticas.')
            return crear_nuevos(motor,identificador,None,version,datos_resultado,
                confirmar=True,umbral_altas=decisiones['umbral'])
        if operacion == 'revision_rapida':
            if not isinstance(decisiones,dict) or set(decisiones)!={'filas','umbral','version_plan'}:
                raise ValidacionError('Actualiza la vista previa antes de guardar.')
            return guardar_revision_rapida(motor,identificador,decisiones['filas'],version,
                decisiones['version_plan'],datos_resultado,umbral=decisiones['umbral'],confirmar=True)
        raise ValidacionError('Selecciona una operación de revisión válida.')
    finally:
        motor.dispose()


def crear_nuevos(engine, identificador, decisiones, version, datos_resultado, *, confirmar=False,umbral_altas=None,
                 solo_filas=None, incorporar=True):
    """Altas provisionales conservadoras y sus resultados, sin saltar coincidencias."""
    automatico=umbral_altas is not None
    umbral_altas=validar_umbral_altas(umbral_altas) if automatico else None
    if confirmar is not True or (automatico and decisiones is not None) or (not automatico and (not isinstance(decisiones,list) or not decisiones)):
        raise ValidacionError('Selecciona y confirma las altas revisadas.')
    if type(incorporar) is not bool or (solo_filas is not None and
            (not automatico or not isinstance(solo_filas,set) or any(type(i) is not int for i in solo_filas))):
        raise ValidacionError('Selecciona filas válidas para el lote.')
    try:
        with engine.begin() as c:
            contenido = _contenido(c, identificador, True)
            if version != resultados.version_resultados(contenido):
                raise ConflictoError('El borrador cambió. Actualiza antes de crear el lote.')
            metadatos=resultados._metadatos(datos_resultado)
            imp=contenido['importacion']
            competicion=datos.referencia_competicion(c,imp['id_competicion']) if imp['id_competicion'] else None
            fecha_regata=competicion['fecha_inicio'] if competicion else metadatos['fecha_inicio']
            fichas, aliases = datos.fichas_revision(c), datos.aliases_revision(c,imp.get('huella_documento'))
            clubes = {cl['id_club']:cl for cl in datos.clubes_revision(c)}
            pendientes = {p['id_participante_importado']: p for p in _pendientes(contenido)}
            if automatico:
                plan=plan_altas_automaticas(contenido,_propuestas(c,contenido,fichas,aliases),umbral_altas)
                decisiones=plan['decisiones']
                if solo_filas is not None:
                    decisiones=[d for d in decisiones if pendientes[d['participante']]['id_fila'] in solo_filas]
                if not decisiones:raise ValidacionError('No hay altas automáticas preparadas con este umbral. Revisa las identidades o los equipos pendientes.')
            # Validar la forma antes de simular, sin confiar en datos de la interfaz.
            for d in decisiones:
                if not isinstance(d, dict) or not {'participante', 'version', 'campos'} <= set(d) or set(d) - {'participante', 'version', 'campos', 'confirmar_distinto_lote'} or not isinstance(d['campos'], dict):
                    raise ValidacionError('Una alta del lote contiene datos no admitidos.')
                base._entero(d['participante'], 'id_participante_importado')
            faltas = incidencias_altas(contenido, decisiones)
            if faltas:
                raise ValidacionError('No se guardó ninguna alta. ' + ' | '.join(faltas.values()))
            fichas_iniciales = list(fichas)
            vistos, afectadas = set(), set()
            ocupados={f['dni'].upper() for f in fichas}
            altas,sugerencias,memorias=[],[],[]
            for d in decisiones:
                if not isinstance(d, dict) or not {'participante', 'version', 'campos'} <= set(d) or set(d) - {'participante', 'version', 'campos', 'confirmar_distinto_lote'}:
                    raise ValidacionError('Una alta del lote contiene datos no admitidos.')
                ident = base._entero(d['participante'], 'id_participante_importado')
                if ident in vistos or ident not in pendientes:
                    raise ConflictoError('Una alta está repetida o ya no está pendiente.')
                vistos.add(ident)
                p = pendientes[ident]
                campos = d['campos']
                if not isinstance(campos, dict) or set(campos) - (revision._CAMPOS - {'dni'}):
                    raise ValidacionError('Revisa los campos de la nueva ficha.')
                contexto = f"Puesto {p['fila']['posicion_general']} · {p['nombre_original']}: "
                try:
                    ficha,propuesta_validada=revision._validar_campos({**campos, 'dni': 'TEMP-VALIDACION'}, completo=True)
                except ValidacionError as error:
                    raise ValidacionError(contexto + str(error) + ' No se creó ninguna ficha del lote.') from None
                sin_club=(campos.get('id_club') is None and p['id_club_identificado'] is None
                          and not (p.get('club_original') or '').strip())
                if not sin_club and (not campos.get('id_club') or campos['id_club'] != p['id_club_identificado']):
                    raise ValidacionError(contexto + 'Confirma primero el club del participante para crear altas por lotes.')
                if campos.get('id_club') is not None and campos['id_club'] not in clubes:
                    raise ValidacionError(contexto+'El club seleccionado ya no existe.')
                if d['version'] != revision.version_participante(p):
                    raise ConflictoError(contexto+'La revisión cambió. Actualiza los datos antes de guardar.')
                if ficha['fecha_nacimiento'] and fecha_regata and ficha['fecha_nacimiento']>fecha_regata:
                    raise ValidacionError(contexto+'El nacimiento no puede ser posterior a la regata.')
                # Se contrastan también las altas anteriores del lote, aún sin escribir: impide
                # duplicar también dos personas del mismo lote con distinto ID.
                propuesta = {**p, 'nombre_propuesto': campos.get('nombre'), 'apellidos_propuestos': campos.get('apellidos')}
                existentes = revision._candidatos(c, propuesta, fichas=fichas_iniciales, aliases=aliases)
                if existentes and (not automatico or any(x['indice_similitud']>=umbral_altas or x.get('nombre_abreviado') for x in existentes)):
                    nombres = ', '.join(f['nombre']+' '+f['apellidos'] for f in existentes)
                    raise ConflictoError(f"{campos['nombre']} {campos['apellidos']}: hay fichas existentes similares ({nombres}). Revisa esa persona individualmente; no se creó ninguna ficha del lote.")
                similares_lote = revision._candidatos(c, propuesta, fichas=fichas[len(fichas_iniciales):], aliases=aliases)
                distinto = d.get('confirmar_distinto_lote', False)
                if type(distinto) is not bool:
                    raise ValidacionError('Confirma explícitamente si las altas similares son personas distintas.')
                completo = revision.normalizar(campos['nombre']+' '+campos['apellidos'])
                if any(revision.normalizar(f['nombre']+' '+f['apellidos']) == completo for f in similares_lote):
                    raise ConflictoError(f"{campos['nombre']} {campos['apellidos']}: el mismo nombre aparece en varias altas del lote. Revisa esa identidad individualmente; no se creó ninguna ficha.")
                if similares_lote and distinto is not True and (not automatico or any(x['indice_similitud']>=umbral_altas or x.get('nombre_abreviado') for x in similares_lote)):
                    nombres = ', '.join(f['nombre']+' '+f['apellidos'] for f in similares_lote)
                    raise ConflictoError(f"{campos['nombre']} {campos['apellidos']} se parece a otra alta de este lote ({nombres}). Confirma que son personas distintas; no se creó ninguna ficha del lote.")
                dni=documento_provisional_lote(ocupados)
                ficha['dni']=dni
                propuesta_validada['documento_propuesto']=dni
                if imp['numero_tripulantes']==1:propuesta_validada['rol_propuesto']='Patron'
                permitidos={x['dni'] for x in similares_lote}
                descartes=campos.get('descartar_dnis',[])
                if any(x==dni or x not in permitidos for x in descartes):
                    raise ValidacionError(contexto+'Solo puedes descartar otras fichas mostradas como candidatas en esta revisión.')
                altas.append(dict(id=ident,ficha=ficha,propuesta=propuesta_validada))
                sugerencias.extend(dict(id=ident,dni=x['dni'],indice=x['indice_similitud'],motivos=x['motivos']) for x in similares_lote+(existentes if automatico else []))
                if campos.get('recordar_nombre'):
                    memorias.append((p,dni,'variante'))
                memorias.extend((p,x,'descarte') for x in set(descartes))
                club = clubes.get(campos['id_club']) or {}
                fichas.append(dict(ficha,club=club.get('nombre'),id_federacion=club.get('id_federacion'),federacion=club.get('federacion')))
                afectadas.add(p['id_fila'])
            # El borrador está bloqueado y todas las decisiones se validaron antes de escribir.
            datos.guardar_altas_lote(c,altas)
            datos.sugerencias_altas_lote(c,sugerencias,sorted(vistos))
            from services import memoria_nombres
            memoria_nombres.guardar_lote(c,memorias)
            datos.marcar_en_revision(c,identificador)
            actual = _contenido(c, identificador)
            estados=[]
            for f in actual['filas']:
                if f['id_fila'] in afectadas:
                    estado,incidencias=revision.estado_fila(f,resultados.miembros_fila(actual,f),imp['numero_tripulantes'])
                    estados.append(dict(id=f['id_fila'],estado=estado,incidencias=incidencias))
                    f.update(estado=estado,incidencias=incidencias)
            datos.estados_filas_lote(c,estados)
            listas = [f['id_fila'] for f in resultados.filas_preparadas(actual) if f['id_fila'] in afectadas]
            if afectadas != set(listas):
                raise ValidacionError('Completa los miembros, roles, puestos y puntos de los equipos del lote. No se guardó ninguna alta.')
            if not incorporar:
                return {'creados':len(vistos),'resultados_preparados':len(listas)}
            total = resultados.incorporar_en_conexion(c, identificador, listas, datos_resultado,
                                                     resultados.version_resultados(actual))
            return {'creados': len(vistos), 'resultados_incorporados': total}
    except IntegrityError:
        raise ConflictoError('No se creó ninguna ficha del lote: hay documentos o referencias incompatibles. Actualiza los datos.') from None


def plan_revision_rapida(contenido,resumen,umbral='.75',datos_regata=None):
    """Una propuesta por embarcación: vincular, crear y guardar un resultado juntos."""
    umbral=validar_umbral_altas(umbral)
    simulado=deepcopy(contenido)
    propuestas={r['participante']['id_participante_importado']:r for r in resumen['propuestas']}
    vinculos={}
    fecha=None
    error_regata=None
    if datos_regata is not None:
        try:
            fecha=resultados._metadatos(datos_regata)['fecha_inicio']
            simulado['importacion']['fecha_inicio_propuesta']=fecha
        except ValidacionError as error:
            error_regata=str(error)
    else:error_regata='Completa los datos de la regata.'
    for p in simulado['participantes']:
        r=propuestas.get(p['id_participante_importado'])
        if p['dni_deportista_confirmado'] or not r or not r['propuesta']:continue
        ficha=r['propuesta']
        if fecha and ficha.get('fecha_nacimiento') and ficha['fecha_nacimiento']>fecha:continue
        rol='Patron' if simulado['importacion']['numero_tripulantes']==1 else p['rol_propuesto']
        if rol not in ('Patron','Tripulante'):continue
        p.update(dni_deportista_confirmado=ficha['dni'],estado='vinculado',rol_propuesto=rol)
        vinculos[p['id_participante_importado']]=dict(participante=p['id_participante_importado'],
            dni=ficha['dni'],version_ficha=ficha['version_ficha'],rol=rol,
            recordar_nombre=p['id_club_identificado'] is not None)
    nuevas=plan_altas_automaticas(simulado,resumen['propuestas'],umbral)
    altas={d['participante']:d for d in nuevas['decisiones'] if d['participante'] not in vinculos}
    motivos={r['participante']:r['motivo'] for r in nuevas['pendientes']}
    for p in simulado['participantes']:
        ident=p['id_participante_importado']
        if ident in altas:
            p.update(dni_deportista_confirmado='ALTA-'+str(ident),estado='nuevo_confirmado',
                     rol_propuesto=altas[ident]['campos']['rol_propuesto'])
    preparadas,pendientes=[],[]
    for fila in simulado['filas']:
        if fila['estado'] in ('importada','excluida') or fila['cumple_criterio'] is not True:continue
        miembros=resultados.miembros_fila(simulado,fila)
        errores=resultados.incidencias(simulado,fila)
        if errores:
            casos=[]
            for p in miembros:
                if not p['dni_deportista_confirmado']:
                    razon=motivos.get(p['id_participante_importado'],'Revisa la identidad y el rol de este participante.')
                    casos.append(p['nombre_original']+': '+razon)
            pendientes.append(dict(fila=fila['id_fila'],puesto=fila['posicion_general'],
                participantes=[p['id_participante_importado'] for p in miembros],
                nombres=' / '.join(p['nombre_original'] for p in miembros),motivo=' '.join(casos or errores)))
        else:
            ids={p['id_participante_importado'] for p in miembros}
            preparadas.append(dict(fila=fila['id_fila'],puesto=fila['posicion_general'],puntos=fila['puntos'],
                nombres=' / '.join(p['nombre_original'] for p in miembros),
                fichas_existentes=' / '.join(propuestas[i]['propuesta']['nombre']+' '+propuestas[i]['propuesta']['apellidos']
                    for i in sorted(ids) if i in vinculos),
                fichas_nuevas=' / '.join(altas[i]['campos']['nombre']+' '+altas[i]['campos']['apellidos'] for i in sorted(ids) if i in altas),
                vinculos=[d for i,d in vinculos.items() if i in ids],
                altas=[d for i,d in altas.items() if i in ids]))
    plan=dict(preparadas=preparadas,pendientes=pendientes,umbral=str(umbral),error_regata=error_regata)
    plan['version']=_huella([resumen['version'],datos_regata,plan])
    return plan


def _prevalidar_plan(c, contenido, plan, datos_regata, *, fichas=None):
    """Solo lecturas: edades, etapas y resultados existentes antes del guardado."""
    plan = deepcopy(plan)
    if plan['error_regata']:
        return plan
    campos = resultados._metadatos(datos_regata)
    try:
        co = resultados._competicion(c, contenido['importacion'], campos, solo_validar=True)
    except (ValidacionError, ConflictoError) as error:
        plan['error_regata'] = str(error)
        return plan
    fichas = {p['dni']: p for p in (datos.fichas_revision(c) if fichas is None else fichas)}
    documentos = {p['dni_deportista_confirmado'] for p in contenido['participantes'] if p['dni_deportista_confirmado']}
    documentos.update(d['dni'] for f in plan['preparadas'] for d in f['vinculos'])
    catalogo = resultados._catalogo_unidades(c, contenido['importacion']['id_clase'], documentos, bloquear=False)
    from sqlalchemy import text, Numeric
    previos = list(c.execute(text('SELECT * FROM public.participa_en WHERE id_competicion=:co')
        .columns(puntos=Numeric(10,2)), {'co': co}).mappings()) if co is not None else []
    anteriores = {r[0] for r in c.execute(text('''SELECT fp.dni_deportista
        FROM public.participa_en p JOIN public.forma_parte fp ON fp.id_unidad=p.id_unidad
        WHERE p.id_competicion=:co'''), {'co': co})} if co is not None else set()
    por_fila = {f['id_fila']: f for f in contenido['filas']}
    preparadas = []
    for propuesta in plan['preparadas']:
        fila = por_fila[propuesta['fila']]
        miembros = deepcopy(resultados.miembros_fila(contenido, fila))
        vinculos = {d['participante']: d['dni'] for d in propuesta['vinculos']}
        nuevas = {d['participante']: d['campos'] for d in propuesta['altas']}
        personas = []
        for p in miembros:
            ident = p['id_participante_importado']
            if ident in nuevas:
                p['dni_deportista_confirmado'] = 'ALTA-'+str(ident)
                p['rol_propuesto'] = nuevas[ident]['rol_propuesto']
                personas.append(dict(nuevas[ident], dni=p['dni_deportista_confirmado']))
            else:
                p['dni_deportista_confirmado'] = vinculos.get(ident, p['dni_deportista_confirmado'])
                if p['dni_deportista_confirmado'] in fichas:
                    personas.append(fichas[p['dni_deportista_confirmado']])
        try:
            unidad = resultados._unidad(c, contenido['importacion'], campos, miembros,
                personas=personas, catalogo=catalogo, solo_validar=True)
            registrados = [r for r in previos if unidad is not None and r['id_unidad'] == unidad]
            if registrados:
                if len(registrados) != 1 or any(registrados[0][k] != fila[k] for k in ('posicion_general','posicion_categoria','puntos')):
                    raise ConflictoError('El equipo ya tiene otro resultado en esta regata: '+
                        '; '.join(f"puesto {r['posicion_general']}, {r['puntos']} puntos" for r in registrados)+'.')
            elif anteriores.intersection(p['dni_deportista_confirmado'] for p in miembros):
                raise ConflictoError('Un miembro ya tiene un resultado con otra embarcación en esta regata.')
        except (ValidacionError, ConflictoError) as error:
            plan['pendientes'].append(dict(fila=fila['id_fila'], puesto=fila['posicion_general'],
                participantes=[p['id_participante_importado'] for p in miembros], nombres=propuesta['nombres'],
                motivo=resultados.contexto_fila(contenido, fila)+': '+str(error)))
        else:
            preparadas.append(propuesta)
    plan['preparadas'] = preparadas
    return plan


def prevalidar_plan(engine, identificador, version_plan, umbral, datos_regata):
    """Recalcula propuestas y comprueba el lote sin crear fichas ni unidades."""
    with engine.connect() as c:
        contenido = _contenido(c, identificador)
        fichas = datos.fichas_revision(c)
        resumen = dict(version=resultados.version_resultados(contenido), propuestas=_propuestas(
            c, contenido, fichas, datos.aliases_revision(c, contenido['importacion'].get('huella_documento'))))
        plan = plan_revision_rapida(contenido, resumen, umbral, datos_regata)
        if plan['version'] != version_plan:
            raise ConflictoError('Las propuestas cambiaron. Pulsa Actualizar revisión antes de guardar.')
        return _prevalidar_plan(c, contenido, plan, datos_regata, fichas=fichas)


class _TransaccionExistente:
    """Compone los servicios de lotes sin abrir ni confirmar otra transacción."""
    def __init__(self,conexion):self.conexion=conexion

    @contextmanager
    def begin(self):
        yield self.conexion


def _guardar_revision_rapida(engine,identificador,filas,version,version_plan,datos_regata,*,umbral='.75',confirmar=False):
    if confirmar is not True or not isinstance(filas,list) or not filas or any(type(i) is not int or i<=0 for i in filas) or len(set(filas))!=len(filas):
        raise ValidacionError('Selecciona los resultados revisados que quieres guardar.')
    resultados._metadatos(datos_regata)
    with engine.begin() as c:
        contenido=_contenido(c,identificador,True)
        if resultados.version_resultados(contenido)!=version:
            raise ConflictoError('La clasificación cambió. Actualiza la revisión antes de guardar.')
        fichas = datos.fichas_revision(c)
        resumen=dict(version=version,propuestas=_propuestas(c,contenido,fichas,datos.aliases_revision(c,contenido['importacion'].get('huella_documento'))))
        plan=plan_revision_rapida(contenido,resumen,umbral,datos_regata)
        if not isinstance(version_plan,str) or plan['version']!=version_plan:
            raise ConflictoError('Las propuestas o los datos de la regata cambiaron. Actualiza y revisa la vista previa.')
        listas={p['fila']:p for p in plan['preparadas']}
        if not set(filas)<=set(listas):
            raise ConflictoError('Una embarcación seleccionada necesita revisión. No se ha guardado el lote.')
        # La vista previa no reserva datos: repetir las comprobaciones al guardar.
        comprobado = _prevalidar_plan(c, contenido, plan, datos_regata, fichas=fichas)
        if comprobado['error_regata']:
            raise ConflictoError(comprobado['error_regata'])
        aptas = {p['fila']: p for p in comprobado['preparadas']}
        incidencias = [p for p in comprobado['pendientes'] if p['fila'] in filas]
        seleccionadas = [aptas[i] for i in filas if i in aptas]
        salida = dict(vinculados=0,creados=0,resultados_incorporados=0)

        def aplicar(embarcaciones):
            vinculos = [d for f in embarcaciones for d in f['vinculos']]
            altas = [d for f in embarcaciones for d in f['altas']]
            ids = [f['fila'] for f in embarcaciones]
            motor = _TransaccionExistente(c)
            actual = _contenido(c, identificador)
            if vinculos:
                confirmar_vinculos(motor,identificador,vinculos,resultados.version_resultados(actual),confirmar=True)
            if altas:
                actual = _contenido(c, identificador)
                crear_nuevos(motor,identificador,None,resultados.version_resultados(actual),datos_regata,
                    confirmar=True,umbral_altas=umbral,solo_filas=set(ids),incorporar=False)
            actual = _contenido(c, identificador)
            total = resultados.incorporar_en_conexion(c,identificador,ids,datos_regata,resultados.version_resultados(actual))
            return dict(vinculados=len(vinculos),creados=len(altas),resultados_incorporados=total)

        if seleccionadas:
            try:
                # Mantener la escritura por lotes en el caso habitual; un fallo
                # revierte este intento antes de aislar cada embarcación.
                with c.begin_nested():
                    salida = aplicar(seleccionadas)
            except (ValidacionError, ConflictoError, IntegrityError):
                salida = dict(vinculados=0,creados=0,resultados_incorporados=0)
                for embarcacion in seleccionadas:
                    try:
                        with c.begin_nested():
                            guardado = aplicar([embarcacion])
                    except (ValidacionError, ConflictoError, IntegrityError) as error:
                        motivo = (str(error).replace('del lote','de esta embarcación').replace('el lote','esta embarcación') if not isinstance(error, IntegrityError) else
                                  'Hay un resultado o una referencia incompatible. Actualiza la revisión.')
                        incidencias.append(dict(fila=embarcacion['fila'],puesto=embarcacion['puesto'],
                            nombres=embarcacion['nombres'],motivo=motivo))
                    else:
                        for k in salida:salida[k] += guardado[k]
        if not salida['resultados_incorporados']:
            raise ConflictoError('No se guardó ninguna embarcación. '+ ' | '.join(
                f"Puesto {i['puesto']} · {i['nombres']}: {i['motivo']}" for i in incidencias))
        salida['pendientes'] = len(plan['pendientes'])+len(plan['preparadas'])-salida['resultados_incorporados']
        if incidencias:salida['incidencias'] = incidencias
        return salida


def guardar_revision_rapida(engine,identificador,filas,version,version_plan,datos_regata,*,umbral='.75',confirmar=False):
    try:
        return _guardar_revision_rapida(engine,identificador,filas,version,version_plan,datos_regata,
            umbral=umbral,confirmar=confirmar)
    except IntegrityError:
        raise ConflictoError('No se guardó ninguna parte del lote: hay resultados o referencias incompatibles. Actualiza la revisión.') from None
