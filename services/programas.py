"""Programas y pertenencias: fechas coherentes, transacciones y edición optimista."""
from datetime import date

from sqlalchemy import Date, text
from sqlalchemy.exc import IntegrityError
from services.deportistas import ValidacionError, ConflictoError


CAMPOS = ('nombre', 'federacion_id', 'clase_id', 'tecnico_id', 'nivel',
          'fecha_inicio', 'fecha_fin', 'descripcion')
PERIODO = ('programa_id', 'deportista_id', 'fecha_inicio', 'fecha_fin', 'motivo_salida')


def _id(valor):
    if type(valor) is not int or valor <= 0:
        raise ValidacionError('Selecciona un programa o registro válido.')
    return valor


def _texto(valor, etiqueta, maximo=None, obligatorio=False):
    if valor is None and not obligatorio:
        return None
    if not isinstance(valor, str) or (obligatorio and not valor.strip()) or (maximo and len(valor.strip()) > maximo):
        raise ValidacionError(f'Revisa {etiqueta}' + (f' (máximo {maximo} caracteres).' if maximo else '.'))
    return valor.strip() or None


def _fechas(campos):
    inicio, fin = campos.get('fecha_inicio'), campos.get('fecha_fin')
    if type(inicio) is not date or (fin is not None and type(fin) is not date):
        raise ValidacionError('Introduce una fecha de inicio válida; el cierre puede quedar vacío.')
    if fin is not None and fin < inicio:
        raise ValidacionError('La fecha de cierre no puede ser anterior a la de inicio.')
    return dict(fecha_inicio=inicio, fecha_fin=fin)


def validar_programa(campos):
    return dict(nombre=_texto(campos.get('nombre'), 'el nombre', 150, True),
        federacion_id=_id(campos.get('federacion_id')), clase_id=_id(campos.get('clase_id')),
        tecnico_id=_texto(campos.get('tecnico_id'), 'el técnico responsable', 20, True),
        nivel=_texto(campos.get('nivel'), 'el nivel', 100, True),
        descripcion=_texto(campos.get('descripcion'), 'la descripción'), **_fechas(campos))


def listar_programas(engine):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text('''SELECT p.*, f.nombre AS federacion,
            cl.nombre AS clase, t.nombre || ' ' || t.apellidos AS tecnico
            FROM public.programa_tecnificacion p
            JOIN public.federacion f ON f.id_federacion=p.federacion_id
            JOIN public.clase cl ON cl.id_clase=p.clase_id
            JOIN public.tecnico t ON t.dni=p.tecnico_id
            ORDER BY p.nombre,p.fecha_inicio DESC,p.programa_id''').columns(
                fecha_inicio=Date(), fecha_fin=Date())).mappings()]


def _miembros(c, programa):
    return [dict(r) for r in c.execute(text('''SELECT pp.*, d.nombre, d.apellidos,
        cl.nombre AS club FROM public.pertenencia_programa pp
        JOIN public.deportista d ON d.dni=pp.deportista_id
        LEFT JOIN public.club cl ON cl.id_club=d.id_club
        WHERE pp.programa_id=:id ORDER BY d.apellidos,d.nombre,pp.fecha_inicio
    ''').columns(fecha_inicio=Date(), fecha_fin=Date()), {'id': programa}).mappings()]


def listar_miembros(engine, programa):
    with engine.connect() as c:
        return _miembros(c, _id(programa))


def _programa(c, programa):
    fila = c.execute(text('''SELECT * FROM public.programa_tecnificacion
        WHERE programa_id=:id FOR UPDATE''').columns(fecha_inicio=Date(), fecha_fin=Date()),
        {'id': _id(programa)}).mappings().first()
    if fila is None:
        raise ConflictoError('El programa ya no existe. Actualiza el listado.')
    return dict(fila)


def _sin_cambios(actual, original, campos):
    if any(actual[campo] != original.get(campo) for campo in campos):
        raise ConflictoError('Otra persona ha modificado este registro. Recarga los datos antes de guardar.')


def guardar_programa(engine, campos, original=None, cerrar_pertenencias=False):
    datos = validar_programa(campos)
    try:
        with engine.begin() as c:
            actual = _programa(c, original['programa_id']) if original else None
            if actual:
                _sin_cambios(actual, original, CAMPOS)
            # Serializar altas del mismo catálogo para evitar duplicados concurrentes.
            if c.execute(text('SELECT id_federacion FROM public.federacion WHERE id_federacion=:id FOR UPDATE'),
                         {'id': datos['federacion_id']}).first() is None:
                raise ValidacionError('La federación seleccionada ya no existe.')
            for tabla, clave, valor in (('clase', 'id_clase', datos['clase_id']), ('tecnico', 'dni', datos['tecnico_id'])):
                if c.execute(text(f'SELECT {clave} FROM public.{tabla} WHERE {clave}=:id FOR KEY SHARE'), {'id': valor}).first() is None:
                    raise ValidacionError(f'La selección de {tabla} ya no existe. Actualiza los datos.')
            repetido = c.execute(text('''SELECT programa_id FROM public.programa_tecnificacion
                WHERE LOWER(nombre)=LOWER(:nombre) AND federacion_id=:federacion_id
                  AND clase_id=:clase_id AND fecha_inicio=:fecha_inicio
                  AND programa_id<>:id'''), {**datos, 'id': actual['programa_id'] if actual else -1}).first()
            if repetido:
                raise ConflictoError('Ya existe un programa con ese nombre, federación, clase y fecha de inicio.')
            if actual:
                cerrar = []
                for miembro in _miembros(c, actual['programa_id']):
                    nombre = miembro['nombre'] + ' ' + miembro['apellidos']
                    if miembro['fecha_inicio'] < datos['fecha_inicio']:
                        raise ValidacionError(f'{nombre} tiene una incorporación anterior al nuevo inicio del programa.')
                    fin = datos['fecha_fin']
                    if fin is not None:
                        if miembro['fecha_inicio'] > fin or (miembro['fecha_fin'] and miembro['fecha_fin'] > fin):
                            raise ValidacionError(f'Las fechas de pertenencia de {nombre} quedan fuera del nuevo cierre. Revisa primero su periodo.')
                        if miembro['fecha_fin'] is None:
                            if not cerrar_pertenencias:
                                raise ValidacionError(f'{nombre} tiene una pertenencia abierta. Marca «Cerrar también las pertenencias abiertas» o revisa sus fechas.')
                            cerrar.append(miembro['pertenencia_id'])
                for ident in cerrar:
                    c.execute(text('UPDATE public.pertenencia_programa SET fecha_fin=:fin WHERE pertenencia_id=:id'),
                              {'fin': datos['fecha_fin'], 'id': ident})
                c.execute(text('UPDATE public.programa_tecnificacion SET ' + ','.join(f'{campo}=:{campo}' for campo in CAMPOS)
                    + ' WHERE programa_id=:id'), {**datos, 'id': actual['programa_id']})
                return actual['programa_id']
            return c.execute(text('INSERT INTO public.programa_tecnificacion (' + ','.join(CAMPOS)
                + ') VALUES (' + ','.join(':' + campo for campo in CAMPOS) + ') RETURNING programa_id'), datos).scalar_one()
    except IntegrityError:
        raise ConflictoError('No se pudo guardar el programa porque cambiaron los datos relacionados. Actualiza el listado.') from None


def guardar_pertenencia(engine, programa, campos, original=None):
    datos = dict(programa_id=_id(programa),
        deportista_id=_texto(campos.get('deportista_id'), 'el deportista', 20, True),
        motivo_salida=_texto(campos.get('motivo_salida'), 'el motivo de salida', 250), **_fechas(campos))
    if datos['motivo_salida'] and datos['fecha_fin'] is None:
        raise ValidacionError('Indica la fecha de salida antes de añadir su motivo.')
    try:
        with engine.begin() as c:
            p = _programa(c, programa)
            if datos['fecha_inicio'] < p['fecha_inicio'] or (p['fecha_fin'] is not None and
                    (datos['fecha_fin'] is None or datos['fecha_inicio'] > p['fecha_fin'] or datos['fecha_fin'] > p['fecha_fin'])):
                raise ValidacionError('El periodo del deportista debe quedar dentro de las fechas del programa.')
            persona = c.execute(text('''SELECT dni,fecha_nacimiento FROM public.deportista
                WHERE dni=:dni FOR KEY SHARE''').columns(fecha_nacimiento=Date()), {'dni': datos['deportista_id']}).mappings().first()
            if persona is None:
                raise ValidacionError('El deportista ya no existe. Actualiza la búsqueda.')
            if persona['fecha_nacimiento'] and datos['fecha_inicio'] < persona['fecha_nacimiento']:
                raise ValidacionError('La incorporación no puede ser anterior al nacimiento del deportista.')
            periodos = _miembros(c, programa)
            ident = None
            if original:
                actual = next((r for r in periodos if r['pertenencia_id'] == original['pertenencia_id']), None)
                if actual is None:
                    raise ConflictoError('La pertenencia ya no existe. Actualiza el listado.')
                _sin_cambios(actual, original, PERIODO)
                if actual['deportista_id'] != datos['deportista_id']:
                    raise ValidacionError('No se puede cambiar de persona una pertenencia existente.')
                ident = actual['pertenencia_id']
            for periodo in periodos:
                if periodo['deportista_id'] != datos['deportista_id'] or periodo['pertenencia_id'] == ident:
                    continue
                if (periodo['fecha_fin'] is None or datos['fecha_inicio'] <= periodo['fecha_fin']) and (
                        datos['fecha_fin'] is None or periodo['fecha_inicio'] <= datos['fecha_fin']):
                    raise ConflictoError('Ese deportista ya tiene una pertenencia que coincide con esas fechas en este programa. Revisa su periodo existente.')
            if ident:
                c.execute(text('''UPDATE public.pertenencia_programa SET fecha_inicio=:fecha_inicio,
                    fecha_fin=:fecha_fin,motivo_salida=:motivo_salida WHERE pertenencia_id=:id'''), {**datos, 'id': ident})
                return ident
            return c.execute(text('''INSERT INTO public.pertenencia_programa
                (programa_id,deportista_id,fecha_inicio,fecha_fin,motivo_salida)
                VALUES (:programa_id,:deportista_id,:fecha_inicio,:fecha_fin,:motivo_salida)
                RETURNING pertenencia_id'''), datos).scalar_one()
    except IntegrityError:
        raise ConflictoError('No se pudo guardar la pertenencia: el registro existe o los datos relacionados han cambiado.') from None


def guardar_en_proveedor(proveedor, operacion, *args, **kwargs):
    from database.database import crear_engine
    if operacion not in ('programa', 'pertenencia'):
        raise ValidacionError('Selecciona una operación válida.')
    engine = crear_engine(proveedor)
    try:
        funcion = guardar_programa if operacion == 'programa' else guardar_pertenencia
        return funcion(engine, *args, **kwargs)
    finally:
        engine.dispose()
