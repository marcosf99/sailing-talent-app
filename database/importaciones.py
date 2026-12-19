"""SQL parametrizado para importaciones. Recibe Connection; no abre transacciones.

Los nombres de tablas y columnas se restringen a constantes internas. Los servicios
son responsables de validar, bloquear la importación y confirmar o revertir cambios.
Importar este módulo no carga credenciales ni abre conexiones.
"""
from sqlalchemy import JSON, Boolean, Date, DateTime, Numeric, bindparam, text
from datetime import date
from datetime import datetime
from database import formato_importaciones as formato


_CAMPOS = {
    "documento_clasificacion": (
        "tipo_fuente", "nombre_archivo", "url_origen", "referencia_documento",
        "huella_documento", "nombre_competicion_propuesto", "fecha_inicio_propuesta",
        "fecha_fin_propuesta", "localidad_propuesta", "nivel", "id_clase",
        "tipo_clasificacion", "fecha_actualizacion_fuente", "mapeo_columnas",
        "criterio_inclusion", "observaciones", "id_competicion",
    ),
    "fila_clasificacion": (
        "id_importacion", "numero_fila", "pagina_origen", "datos_originales",
        "numero_vela_original", "codigo_pais_vela", "posicion_general", "puntos",
        "categoria_original", "posicion_categoria", "cumple_criterio",
        "motivo_seleccion", "estado", "incidencias", "observaciones_revision",
    ),
    "participante_importado": (
        "id_fila", "orden_en_tripulacion", "nombre_original", "nombre_propuesto",
        "apellidos_propuestos", "documento_propuesto", "fecha_nacimiento_propuesta",
        "sexo_propuesto", "club_original", "federacion_original",
        "id_club_identificado", "rol_propuesto", "estado", "observaciones_revision",
    ),
    "coincidencia_propuesta": (
        "id_participante_importado", "dni_deportista", "indice_similitud", "motivos",
    ),
    "alias_club": ("texto_alias", "texto_normalizado", "id_club", "contexto_fuente"),
}
_CLAVES = {
    "documento_clasificacion": "id_importacion",
    "fila_clasificacion": "id_fila",
    "participante_importado": "id_participante_importado",
    "coincidencia_propuesta": "dni_deportista",
    "alias_club": "id_alias",
}
CAMPOS_IMPORTACION = _CAMPOS["documento_clasificacion"]
CAMPOS_FILA = _CAMPOS["fila_clasificacion"]
_JSON = {"mapeo_columnas", "criterio_inclusion", "datos_originales"}
_PROPUESTA = ('nombre_competicion_propuesto','fecha_inicio_propuesta','fecha_fin_propuesta','localidad_propuesta')


def _campos_documento(campos):
    """La API conserva el formulario; el almacenamiento separa borrador y regata."""
    salida={k:v for k,v in campos.items() if k not in _PROPUESTA}
    salida['datos_regata_propuestos']={} if campos.get('id_competicion') else {
        k:(v.isoformat() if isinstance(v,date) else v) for k,v in campos.items()
        if k in _PROPUESTA and v is not None}
    return salida


def insertar(conexion, tabla, datos):
    """Inserción interna con lista cerrada de columnas y RETURNING."""
    permitidos = _CAMPOS[tabla]
    if set(datos) - set(permitidos):
        raise ValueError("La inserción contiene columnas no admitidas.")
    campos = [c for c in permitidos if c in datos]
    compacto=formato.simplificado(conexion)
    if compacto and tabla=='coincidencia_propuesta':
        # Las sugerencias son resultados del algoritmo, no decisiones duraderas.
        return datos['dni_deportista']
    if tabla=='documento_clasificacion':
        datos=_campos_documento(datos)
        campos=[c for c in campos if c not in _PROPUESTA]+['datos_regata_propuestos']
        if compacto:
            estructura={}
            for campo in ('mapeo_columnas','fecha_actualizacion_fuente'):
                valor=datos.pop(campo,None)
                if valor:estructura[campo]=valor.isoformat() if isinstance(valor,datetime) else valor
            datos['estructura_fuente']=estructura
            campos=[c for c in campos if c not in ('mapeo_columnas','fecha_actualizacion_fuente')]+['estructura_fuente']
    if compacto and tabla=='fila_clasificacion':
        datos=dict(datos)
        campos=[c for c in campos if c not in ('codigo_pais_vela','cumple_criterio','motivo_seleccion','incidencias')]
        if 'estado' in datos:datos['estado']=formato.estado_persistente(datos['estado'])
    sentencia = text(
        "INSERT INTO public." + tabla + " (" + ", ".join(campos) + ") VALUES ("
        + ", ".join(":" + c for c in campos) + ") RETURNING " + _CLAVES[tabla]
    )
    for campo in (_JSON | {'datos_regata_propuestos','estructura_fuente'}).intersection(campos):
        sentencia = sentencia.bindparams(bindparam(campo, type_=JSON(none_as_null=True)))
    for campo in ('puntos', 'indice_similitud'):
        if campo in campos:
            sentencia = sentencia.bindparams(bindparam(campo, type_=Numeric()))
    for campo in ('fecha_inicio_propuesta', 'fecha_fin_propuesta', 'fecha_nacimiento_propuesta'):
        if campo in campos:
            sentencia = sentencia.bindparams(bindparam(campo, type_=Date()))
    if 'fecha_actualizacion_fuente' in campos:
        sentencia = sentencia.bindparams(bindparam('fecha_actualizacion_fuente', type_=DateTime(timezone=True)))
    return conexion.execute(sentencia, datos).scalar_one()


def obtener_importacion(conexion, identificador, bloquear=False):
    sql = """
        SELECT i.*, cl.nombre AS nombre_clase, cl.numero_tripulantes,
            co.nombre nombre_confirmado,co.fecha_inicio inicio_confirmado,
            co.fecha_fin fin_confirmado,co.localidad localidad_confirmada
        FROM public.documento_clasificacion i
        JOIN public.clase cl ON cl.id_clase=i.id_clase
        LEFT JOIN public.competicion co ON co.id_competicion=i.id_competicion
        WHERE i.id_importacion=:id
    """
    if bloquear:
        sql += " FOR UPDATE OF i"
    sentencia = text(sql).columns(
        mapeo_columnas=JSON(), criterio_inclusion=JSON(),
        datos_regata_propuestos=JSON(),inicio_confirmado=Date(),fin_confirmado=Date(),
        creado_en=DateTime(timezone=True), actualizado_en=DateTime(timezone=True),
        fecha_actualizacion_fuente=DateTime(timezone=True),
    )
    fila = conexion.execute(sentencia, {"id": identificador}).mappings().first()
    if not fila:return None
    salida=dict(fila)
    compacto='estructura_fuente' in salida
    formato.recordar_formato(conexion,compacto)
    if compacto:
        estructura=formato.objeto(salida.get('estructura_fuente'))
        salida['estructura_fuente']=estructura
        salida['mapeo_columnas']=estructura.get('mapeo_columnas',{})
        fecha=estructura.get('fecha_actualizacion_fuente')
        salida['fecha_actualizacion_fuente']=datetime.fromisoformat(fecha) if fecha else None
    propuesta=salida.pop('datos_regata_propuestos') or {}
    for campo,confirmado in zip(_PROPUESTA,('nombre_confirmado','inicio_confirmado','fin_confirmado','localidad_confirmada')):
        valor=salida.pop(confirmado)
        salida[campo]=valor if salida['id_competicion'] else propuesta.get(campo)
    for campo in ('fecha_inicio_propuesta','fecha_fin_propuesta'):
        if isinstance(salida[campo],str):salida[campo]=date.fromisoformat(salida[campo])
    return salida


def listar_importaciones(conexion, limite=50, desplazamiento=0):
    return [dict(r) for r in conexion.execute(text("""
        SELECT i.id_importacion, i.nombre_archivo, i.url_origen, i.estado, i.nivel,
               i.id_clase, cl.nombre AS nombre_clase, i.creado_en, i.actualizado_en,
               (SELECT COUNT(*) FROM public.fila_clasificacion f
                WHERE f.id_importacion=i.id_importacion) AS total_filas
        FROM public.documento_clasificacion i
        JOIN public.clase cl ON cl.id_clase=i.id_clase
        ORDER BY i.creado_en DESC, i.id_importacion DESC
        LIMIT :limite OFFSET :desplazamiento
    """).columns(creado_en=DateTime(timezone=True), actualizado_en=DateTime(timezone=True)),
        {"limite": limite, "desplazamiento": desplazamiento}).mappings()]


def listar_filas(conexion, identificador, *, importacion=None, participantes=None):
    filas=[dict(r) for r in conexion.execute(text("""
        SELECT * FROM public.fila_clasificacion
        WHERE id_importacion=:id ORDER BY numero_fila, id_fila
    """).columns(datos_originales=JSON(), cumple_criterio=Boolean(), puntos=Numeric(10, 2)), {"id": identificador}).mappings()]
    if formato.simplificado(conexion):
        imp=importacion if importacion is not None else obtener_importacion(conexion,identificador)
        miembros={}
        for p in (participantes if participantes is not None else listar_participantes(conexion,identificador)):
            miembros.setdefault(p['id_fila'],[]).append(p)
        for fila in filas:_expandir_fila(fila,imp,miembros.get(fila['id_fila'],[]))
    return filas


def _expandir_fila(fila,imp,miembros):
    from services.importaciones import evaluar_seleccion
    from services.revision_participantes import estado_fila
    import re
    fila['datos_originales']=formato.expandir(fila['datos_originales'],imp.get('estructura_fuente'))
    criterio=evaluar_seleccion(imp['nivel'],fila['posicion_general'],fila.get('numero_vela_original'),criterio=imp.get('criterio_inclusion'))
    fila.update(criterio)
    pais=re.search(r'\b[A-Z]{3}(?=\s*\d)',(fila.get('numero_vela_original') or '').upper())
    fila['codigo_pais_vela']=pais.group() if pais else None
    fila['incidencias']=None
    if fila['estado'] not in ('importada','excluida'):
        if criterio['cumple_criterio'] is False:fila['estado']='excluida'
        else:
            fila['estado'],fila['incidencias']=estado_fila(fila,miembros,imp['numero_tripulantes'])
            if criterio['cumple_criterio'] is None:
                fila['estado']='requiere_correccion'
                fila['incidencias']=' '.join(filter(None,[fila['incidencias'],criterio['motivo_seleccion']]))
    return fila


def listar_participantes(conexion, identificador):
    return [dict(r) for r in conexion.execute(text("""
        SELECT p.*, fa.nombre AS federacion_club_identificado
        FROM public.participante_importado p
        JOIN public.fila_clasificacion f ON f.id_fila=p.id_fila
        LEFT JOIN public.club c ON c.id_club=p.id_club_identificado
        LEFT JOIN public.federacion fa ON fa.id_federacion=c.id_federacion
        WHERE f.id_importacion=:id
        ORDER BY f.numero_fila, p.orden_en_tripulacion
    """).columns(fecha_nacimiento_propuesta=Date(), confirmado_en=DateTime(timezone=True)),
        {"id": identificador}).mappings()]


def listar_coincidencias(conexion, identificador):
    if formato.simplificado(conexion):
        return [dict(r,indice_similitud=None) for r in conexion.execute(text('''SELECT c.*
            FROM public.decision_identidad c JOIN public.participante_importado p USING(id_participante_importado)
            JOIN public.fila_clasificacion f USING(id_fila) WHERE f.id_importacion=:id
            ORDER BY c.id_participante_importado,c.dni_deportista'''),{'id':identificador}).mappings()]
    return [dict(r) for r in conexion.execute(text("""
        SELECT c.* FROM public.coincidencia_propuesta c
        JOIN public.participante_importado p
          ON p.id_participante_importado=c.id_participante_importado
        JOIN public.fila_clasificacion f ON f.id_fila=p.id_fila
        WHERE f.id_importacion=:id
        ORDER BY c.id_participante_importado, c.indice_similitud DESC NULLS LAST,
                 c.dni_deportista
    """), {"id": identificador}).mappings()]


def contexto_participante(conexion, identificador):
    if formato.simplificado(conexion):
        r=conexion.execute(text('''SELECT p.*,f.id_importacion,f.posicion_general,f.numero_vela_original,
            i.huella_documento,f.estado AS estado_fila,i.nivel,i.criterio_inclusion,fa.nombre AS federacion_club_identificado
            FROM public.participante_importado p JOIN public.fila_clasificacion f USING(id_fila)
            JOIN public.documento_clasificacion i USING(id_importacion)
            LEFT JOIN public.club c ON c.id_club=p.id_club_identificado
            LEFT JOIN public.federacion fa ON fa.id_federacion=c.id_federacion
            WHERE p.id_participante_importado=:id'''),{'id':identificador}).mappings().first()
        if r is None:return None
        from services.importaciones import evaluar_seleccion
        r=dict(r);r.update(evaluar_seleccion(r.pop('nivel'),r['posicion_general'],r['numero_vela_original'],criterio=formato.objeto(r.pop('criterio_inclusion'))))
        return r
    r = conexion.execute(text("""
        SELECT p.*, f.id_importacion, f.cumple_criterio, f.posicion_general,
               f.numero_vela_original,i.huella_documento,
               f.estado AS estado_fila, fa.nombre AS federacion_club_identificado
        FROM public.participante_importado p
        JOIN public.fila_clasificacion f ON f.id_fila=p.id_fila
        JOIN public.documento_clasificacion i ON i.id_importacion=f.id_importacion
        LEFT JOIN public.club c ON c.id_club=p.id_club_identificado
        LEFT JOIN public.federacion fa ON fa.id_federacion=c.id_federacion
        WHERE p.id_participante_importado=:id
    """), {"id": identificador}).mappings().first()
    return dict(r) if r else None


def referencia_clase(conexion, identificador):
    r = conexion.execute(text("""
        SELECT id_clase, numero_tripulantes FROM public.clase WHERE id_clase=:id
    """), {"id": identificador}).mappings().first()
    return dict(r) if r else None


def referencia_competicion(conexion, identificador):
    r = conexion.execute(text("""
        SELECT id_clase, nivel, fecha_inicio FROM public.competicion WHERE id_competicion=:id
    """).columns(fecha_inicio=Date()), {"id": identificador}).mappings().first()
    return dict(r) if r else None


def existe_deportista(conexion, dni):
    return conexion.execute(text("SELECT dni FROM public.deportista WHERE dni=:dni"),
                            {"dni": dni}).first() is not None


def existe_club(conexion, identificador):
    return conexion.execute(text("SELECT id_club FROM public.club WHERE id_club=:id"),
                            {"id": identificador}).first() is not None


def marcar_en_revision(conexion, identificador):
    conexion.execute(text("""
        UPDATE public.documento_clasificacion
        SET estado=CASE WHEN estado='parcialmente_importada'
                       THEN estado ELSE 'en_revision' END
        WHERE id_importacion=:id
    """), {"id": identificador})


def confirmar_identidad(conexion, participante, dni):
    conexion.execute(text("""
        UPDATE public.participante_importado
        SET dni_deportista_confirmado=:dni, confirmado_en=CURRENT_TIMESTAMP,
            estado='vinculado' WHERE id_participante_importado=:id
    """), {"id": participante, "dni": dni})
    if formato.simplificado(conexion):
        conexion.execute(text("UPDATE public.decision_identidad SET estado_revision='rechazada',revisado_en=CURRENT_TIMESTAMP WHERE id_participante_importado=:id AND estado_revision='aceptada' AND dni_deportista<>:dni"),{'id':participante,'dni':dni})
        conexion.execute(text('''INSERT INTO public.decision_identidad
            (id_participante_importado,dni_deportista,motivos,estado_revision,revisado_en)
            VALUES (:id,:dni,'Identidad confirmada','aceptada',CURRENT_TIMESTAMP)
            ON CONFLICT (id_participante_importado,dni_deportista) DO UPDATE
            SET estado_revision='aceptada',revisado_en=CURRENT_TIMESTAMP'''),{'id':participante,'dni':dni})
        return
    # Las propuestas no confirman por sí mismas: solo esta acción explícita lo hace.
    conexion.execute(text("""
        UPDATE public.coincidencia_propuesta
        SET estado_revision='rechazada', revisado_en=CURRENT_TIMESTAMP
        WHERE id_participante_importado=:id AND estado_revision='aceptada'
    """), {"id": participante})
    conexion.execute(text("""
        UPDATE public.coincidencia_propuesta
        SET estado_revision='aceptada', revisado_en=CURRENT_TIMESTAMP
        WHERE id_participante_importado=:id AND dni_deportista=:dni
    """), {"id": participante, "dni": dni})


def actualizar_importacion(conexion, identificador, campos):
    if set(campos) != set(CAMPOS_IMPORTACION):
        raise ValueError("Se requieren los campos completos de la importación.")
    campos=_campos_documento(campos)
    if formato.simplificado(conexion):
        anterior=obtener_importacion(conexion,identificador)
        estructura=dict(anterior['estructura_fuente'])
        for campo in ('mapeo_columnas','fecha_actualizacion_fuente'):
            valor=campos.pop(campo,None)
            if valor:estructura[campo]=valor.isoformat() if isinstance(valor,datetime) else valor
            else:estructura.pop(campo,None)
        campos['estructura_fuente']=estructura
    sentencia = text("UPDATE public.documento_clasificacion SET " + ", ".join(
        campo + '=:' + campo for campo in campos
    ) + " WHERE id_importacion=:id")
    for campo in (_JSON | {'datos_regata_propuestos','estructura_fuente'}).intersection(campos):
        sentencia = sentencia.bindparams(bindparam(campo, type_=JSON(none_as_null=True)))
    if 'fecha_actualizacion_fuente' in campos:
        sentencia = sentencia.bindparams(bindparam('fecha_actualizacion_fuente', type_=DateTime(timezone=True)))
    conexion.execute(sentencia, dict(campos, id=identificador))


def guardar_datos_regata(conexion,identificador,campos,competicion=None):
    documento=obtener_importacion(conexion,identificador,bloquear=True)
    valores={k:documento.get(k) for k in CAMPOS_IMPORTACION}
    valores.update(nombre_competicion_propuesto=campos['nombre'],fecha_inicio_propuesta=campos['fecha_inicio'],
        fecha_fin_propuesta=campos['fecha_fin'],localidad_propuesta=campos['localidad'],
        tipo_clasificacion=campos['tipo_clasificacion'])
    if competicion is not None:valores['id_competicion']=competicion
    actualizar_importacion(conexion,identificador,valores)


def nacimiento_para_identidad(conexion, alias='d'):
    """Los nacimientos ficticios no son evidencia para cotejar identidades.

    to_jsonb permite desplegar antes de la migración: una marca ausente es NULL.
    SQLite solo sirve al ensayo unitario de los servicios del esquema anterior.
    """
    assert alias=='d'
    dialecto=getattr(getattr(conexion,'dialect',None),'name','postgresql')
    if dialecto=='sqlite':return 'd.fecha_nacimiento'
    return "CASE WHEN COALESCE((to_jsonb(d)->>'fecha_nacimiento_simulada')::boolean,FALSE) THEN NULL ELSE d.fecha_nacimiento END"


def fichas_revision(conexion):
    """Datos mínimos para cotejar nombres y contexto sin extensiones PostgreSQL."""
    filas = conexion.execute(text(f"""
        SELECT d.dni,d.nombre,d.apellidos,{nacimiento_para_identidad(conexion)} AS fecha_nacimiento,d.sexo,d.id_club,
               c.nombre AS club,c.id_federacion,f.nombre AS federacion,
               m.tipo AS memoria_tipo,m.id_club AS memoria_club,m.nombre_normalizado AS memoria_nombre
        FROM public.deportista d
        LEFT JOIN public.club c ON c.id_club=d.id_club
        LEFT JOIN public.federacion f ON f.id_federacion=c.id_federacion
        LEFT JOIN (
            SELECT dni_deportista,id_club,nombre_normalizado,'variante' AS tipo FROM public.variante_nombre_deportista
            UNION ALL
            SELECT dni_deportista,id_club,nombre_normalizado,'descarte' AS tipo FROM public.descarte_nombre_deportista
        ) m ON m.dni_deportista=d.dni ORDER BY d.dni,m.tipo,m.nombre_normalizado,m.id_club
    """).columns(fecha_nacimiento=Date())).mappings()
    fichas={}
    for r in filas:
        ficha=fichas.setdefault(r['dni'],{k:v for k,v in r.items() if not k.startswith('memoria_')})
        memoria=ficha.setdefault('memoria_nombres',[])
        if r['memoria_tipo']:
            memoria.append(dict(tipo=r['memoria_tipo'],id_club=r['memoria_club'],nombre_normalizado=r['memoria_nombre']))
    return list(fichas.values())


def aliases_revision(conexion, huella=None):
    # Solo el documento exacto puede usar sus equivalencias particulares.
    # Un alias SHA256 no se propaga a otra regata con las mismas siglas.
    return [dict(r) for r in conexion.execute(text("""
        SELECT a.texto_normalizado,a.id_club FROM public.alias_club a
        WHERE a.contexto_fuente=:contexto OR (
            (a.contexto_fuente IS NULL OR BTRIM(a.contexto_fuente)='')
            AND NOT EXISTS (SELECT 1 FROM public.alias_club especifico
                WHERE especifico.texto_normalizado=a.texto_normalizado
                  AND especifico.contexto_fuente=:contexto))
    """),{'contexto':'sha256:'+huella if huella else None}).mappings()]


def ficha_por_documento(conexion, dni):
    r = conexion.execute(text(f"""
        SELECT d.dni,d.nombre,d.apellidos,{nacimiento_para_identidad(conexion)} AS fecha_nacimiento,d.sexo,d.id_club
        FROM public.deportista d WHERE UPPER(d.dni)=:dni
    """).columns(fecha_nacimiento=Date()), {'dni': dni.upper()}).mappings().first()
    return dict(r) if r else None


def insertar_ficha_revision(conexion, campos):
    conexion.execute(text("""
        INSERT INTO public.deportista
          (dni,nombre,apellidos,fecha_nacimiento,sexo,id_club)
        VALUES (:dni,:nombre,:apellidos,:fecha_nacimiento,:sexo,:id_club)
    """).bindparams(bindparam('fecha_nacimiento', type_=Date())), campos)


def actualizar_revision(conexion, participante, campos, estado):
    # Campos cerrados: el texto de la fuente nunca se sobrescribe.
    permitidos = ('nombre_propuesto', 'apellidos_propuestos', 'documento_propuesto',
                  'fecha_nacimiento_propuesta', 'sexo_propuesto', 'id_club_identificado',
                  'rol_propuesto', 'observaciones_revision')
    if set(campos) != set(permitidos):
        raise ValueError('Campos de revisión incompletos o desconocidos.')
    sentencia = text('UPDATE public.participante_importado SET ' + ', '.join(
        c + '=:' + c for c in permitidos
    ) + ', estado=:estado WHERE id_participante_importado=:id').bindparams(
        bindparam('fecha_nacimiento_propuesta', type_=Date()))
    conexion.execute(sentencia, dict(campos, id=participante, estado=estado))


def guardar_sugerencia(conexion, participante, dni, indice, motivos):
    if formato.simplificado(conexion):return
    conexion.execute(text("""
        INSERT INTO public.coincidencia_propuesta
          (id_participante_importado,dni_deportista,indice_similitud,motivos)
        VALUES (:id,:dni,:indice,:motivos)
        ON CONFLICT (id_participante_importado,dni_deportista) DO UPDATE
        SET indice_similitud=excluded.indice_similitud, motivos=excluded.motivos
        WHERE coincidencia_propuesta.estado_revision='pendiente'
    """).bindparams(bindparam('indice', type_=Numeric())),
        {'id': participante, 'dni': dni, 'indice': indice, 'motivos': motivos})


def fila_revision(conexion, identificador):
    r = conexion.execute(text('SELECT * FROM public.fila_clasificacion WHERE id_fila=:id'),
                         {'id': identificador}).mappings().first()
    if r is None:return None
    r=dict(r)
    if formato.simplificado(conexion):
        imp=obtener_importacion(conexion,r['id_importacion'])
        _expandir_fila(r,imp,miembros_revision(conexion,identificador))
    return r


def miembros_revision(conexion, identificador):
    return [dict(r) for r in conexion.execute(text("""
        SELECT * FROM public.participante_importado WHERE id_fila=:id
        ORDER BY orden_en_tripulacion
    """), {'id': identificador}).mappings()]


def estado_fila_revision(conexion, identificador, estado, incidencias):
    if formato.simplificado(conexion):
        conexion.execute(text('UPDATE public.fila_clasificacion SET estado=:estado WHERE id_fila=:id'),
            {'id':identificador,'estado':formato.estado_persistente(estado)})
        return
    conexion.execute(text("""
        UPDATE public.fila_clasificacion
        SET estado=:estado,incidencias=:incidencias WHERE id_fila=:id
    """), {'id': identificador, 'estado': estado, 'incidencias': incidencias})


def rechazar_otras_sugerencias(conexion, participante, dni_confirmado):
    if formato.simplificado(conexion):
        conexion.execute(text("UPDATE public.decision_identidad SET estado_revision='rechazada',revisado_en=CURRENT_TIMESTAMP WHERE id_participante_importado=:id AND dni_deportista<>:dni AND estado_revision='aceptada'"),{'id':participante,'dni':dni_confirmado})
        return
    conexion.execute(text("""
        UPDATE public.coincidencia_propuesta
        SET estado_revision='rechazada', revisado_en=CURRENT_TIMESTAMP
        WHERE id_participante_importado=:id AND dni_deportista<>:dni
    """), {'id': participante, 'dni': dni_confirmado})


def clubes_revision(conexion):
    return [dict(r) for r in conexion.execute(text('''
        SELECT c.id_club, c.nombre, c.id_federacion, f.nombre AS federacion
        FROM public.club c JOIN public.federacion f USING(id_federacion)
        ORDER BY c.nombre, c.id_club
    ''')).mappings()]


def identificar_clubes_lote(conexion, participantes, club):
    sentencia = text('UPDATE public.participante_importado SET id_club_identificado=:club WHERE id_participante_importado IN :ids').bindparams(bindparam('ids', expanding=True))
    conexion.execute(sentencia, {'club': club, 'ids': participantes})


def valores_lote(filas, columnas, tipos):
    """Construye solo marcadores parametrizados; nunca interpola datos del usuario."""
    parametros, valores = {}, []
    for i, fila in enumerate(filas):
        claves = []
        for columna, tipo in zip(columnas, tipos):
            clave = f'{columna}_{i}'
            parametros[clave] = fila[columna]
            claves.append(f'CAST(:{clave} AS {tipo})')
        valores.append('(' + ','.join(claves) + ')')
    return ','.join(valores), parametros


def guardar_altas_lote(conexion, altas):
    """Fichas, propuestas e identidades confirmadas; no modifica la fuente."""
    for desde in range(0, len(altas), 200):
        lote = altas[desde:desde+200]
        columnas = ('dni','nombre','apellidos','fecha_nacimiento','sexo','id_club')
        valores, parametros = valores_lote([a['ficha'] for a in lote], columnas,
            ('VARCHAR(20)','VARCHAR(100)','VARCHAR(150)','DATE','VARCHAR(20)','INTEGER'))
        conexion.execute(text('INSERT INTO public.deportista (' + ','.join(columnas) + ') VALUES ' + valores)
            .bindparams(*[bindparam(f'fecha_nacimiento_{i}',type_=Date()) for i in range(len(lote))]),parametros)
        columnas = ('id','dni','nombre_propuesto','apellidos_propuestos','documento_propuesto',
            'fecha_nacimiento_propuesta','sexo_propuesto','id_club_identificado',
            'rol_propuesto','observaciones_revision')
        valores, parametros = valores_lote([dict(a['propuesta'],id=a['id'],dni=a['ficha']['dni']) for a in lote],
            columnas, ('INTEGER','VARCHAR(20)','VARCHAR(100)','VARCHAR(150)','VARCHAR(20)',
                      'DATE','VARCHAR(20)','INTEGER','VARCHAR(30)','TEXT'))
        cambios = ','.join(c+'=(SELECT '+c+' FROM altas WHERE id=id_participante_importado)' for c in columnas[2:])
        conexion.execute(text('WITH altas('+','.join(columnas)+') AS (VALUES '+valores+''')
            UPDATE public.participante_importado SET '''+cambios+''',
                dni_deportista_confirmado=(SELECT dni FROM altas WHERE id=id_participante_importado),
                confirmado_en=CURRENT_TIMESTAMP,estado='nuevo_confirmado'
            WHERE id_participante_importado IN (SELECT id FROM altas)''')
            .bindparams(*[bindparam(f'fecha_nacimiento_propuesta_{i}',type_=Date()) for i in range(len(lote))]),parametros)
    if formato.simplificado(conexion):
        registrar_decisiones_lote(conexion,[dict(id=a['id'],dni=a['ficha']['dni']) for a in altas],
                                  'Ficha creada y vinculada al participante')


def registrar_decisiones_lote(conexion, decisiones, motivo):
    for desde in range(0,len(decisiones),200):
        valores,parametros=valores_lote(decisiones[desde:desde+200],('id','dni'),('INTEGER','VARCHAR(20)'))
        cte='WITH decisiones(id,dni) AS (VALUES '+valores+') '
        conexion.execute(text(cte+'''UPDATE public.decision_identidad
            SET estado_revision='rechazada',revisado_en=CURRENT_TIMESTAMP
            WHERE id_participante_importado IN (SELECT id FROM decisiones)
              AND dni_deportista<>(SELECT dni FROM decisiones WHERE id=id_participante_importado)
              AND estado_revision='aceptada' ''').bindparams(),parametros)
        conexion.execute(text(cte+'''INSERT INTO public.decision_identidad
            (id_participante_importado,dni_deportista,motivos,estado_revision,revisado_en)
            SELECT id,dni,:motivo,'aceptada',CURRENT_TIMESTAMP FROM decisiones WHERE TRUE
            ON CONFLICT (id_participante_importado,dni_deportista) DO UPDATE
            SET estado_revision='aceptada',revisado_en=CURRENT_TIMESTAMP'''),dict(parametros,motivo=motivo))


def sugerencias_altas_lote(conexion, sugerencias, participantes):
    """Conserva el rastro de coincidencias rechazadas al confirmar otra ficha."""
    if formato.simplificado(conexion):return
    for desde in range(0,len(sugerencias),200):
        lote=sugerencias[desde:desde+200]
        valores,parametros=valores_lote(lote,('id','dni','indice','motivos'),
            ('INTEGER','VARCHAR(20)','NUMERIC','TEXT'))
        conexion.execute(text('''INSERT INTO public.coincidencia_propuesta
            (id_participante_importado,dni_deportista,indice_similitud,motivos) VALUES '''+valores+'''
            ON CONFLICT (id_participante_importado,dni_deportista) DO UPDATE SET
                indice_similitud=excluded.indice_similitud,motivos=excluded.motivos
            WHERE coincidencia_propuesta.estado_revision='pendiente' ''')
            .bindparams(*[bindparam(f'indice_{i}',type_=Numeric()) for i in range(len(lote))]),parametros)
    for desde in range(0,len(participantes),200):
        conexion.execute(text('''UPDATE public.coincidencia_propuesta
            SET estado_revision='rechazada',revisado_en=CURRENT_TIMESTAMP
            WHERE id_participante_importado IN :ids''').bindparams(bindparam('ids',expanding=True)),
            {'ids':participantes[desde:desde+200]})


def guardar_resultados_lote(conexion, nuevos, confirmadas):
    """Escribe resultados y referencias por bloques dentro de la transacción."""
    for desde in range(0, len(nuevos), 200):
        lote = nuevos[desde:desde+200]
        columnas = ('unidad', 'co', 'posicion_general', 'posicion_categoria', 'puntos')
        valores, parametros = valores_lote(lote, columnas,
            ('INTEGER', 'INTEGER', 'INTEGER', 'INTEGER', 'NUMERIC(10,2)'))
        sentencia = text('''INSERT INTO public.participa_en
            (id_unidad,id_competicion,posicion_general,posicion_categoria,puntos)
            VALUES ''' + valores).bindparams(*[
                bindparam(f'puntos_{i}', type_=Numeric(10, 2)) for i in range(len(lote))])
        conexion.execute(sentencia, parametros)
    for desde in range(0, len(confirmadas), 200):
        valores, parametros = valores_lote(confirmadas[desde:desde+200],
            ('id', 'unidad', 'co'), ('INTEGER', 'INTEGER', 'INTEGER'))
        conexion.execute(text('WITH confirmadas(id,unidad,co) AS (VALUES ' + valores + ''')
            UPDATE public.fila_clasificacion SET estado='importada',
                id_unidad_confirmada=(SELECT unidad FROM confirmadas WHERE id=id_fila),
                id_competicion_confirmada=(SELECT co FROM confirmadas WHERE id=id_fila)'''+
                ('' if formato.simplificado(conexion) else ', incidencias=NULL')+
                ' WHERE id_fila IN (SELECT id FROM confirmadas)'), parametros)


def guardar_vinculos_lote(conexion, filas):
    if formato.simplificado(conexion):
        registrar_decisiones_lote(conexion,filas,'Vinculación de identidad confirmada en lote')
        for desde in range(0,len(filas),200):
            valores,parametros=valores_lote(filas[desde:desde+200],('id','dni','rol'),('INTEGER','VARCHAR(20)','VARCHAR(20)'))
            conexion.execute(text('WITH decisiones(id,dni,rol) AS (VALUES '+valores+''')
                UPDATE public.participante_importado SET
                dni_deportista_confirmado=(SELECT dni FROM decisiones WHERE id=id_participante_importado),
                rol_propuesto=(SELECT rol FROM decisiones WHERE id=id_participante_importado),
                confirmado_en=CURRENT_TIMESTAMP,estado='vinculado'
                WHERE id_participante_importado IN (SELECT id FROM decisiones)'''),parametros)
        return
    for desde in range(0,len(filas),200):
        lote = filas[desde:desde+200]
        valores, parametros = valores_lote(lote,('id','dni','rol'),('INTEGER','VARCHAR(20)','VARCHAR(20)'))
        cte = 'WITH decisiones(id,dni,rol) AS (VALUES '+valores+') '
        conexion.execute(text(cte+'''INSERT INTO public.coincidencia_propuesta
            (id_participante_importado,dni_deportista,motivos)
            SELECT id,dni,'Vinculación en lote confirmada por el usuario' FROM decisiones WHERE TRUE
            ON CONFLICT (id_participante_importado,dni_deportista) DO NOTHING'''),parametros)
        conexion.execute(text(cte+'''UPDATE public.coincidencia_propuesta SET
            estado_revision=CASE WHEN dni_deportista=(SELECT dni FROM decisiones WHERE id=id_participante_importado)
                THEN 'aceptada' ELSE 'rechazada' END,revisado_en=CURRENT_TIMESTAMP
            WHERE id_participante_importado IN (SELECT id FROM decisiones)'''),parametros)
        conexion.execute(text(cte+'''UPDATE public.participante_importado SET
            dni_deportista_confirmado=(SELECT dni FROM decisiones WHERE id=id_participante_importado),
            rol_propuesto=(SELECT rol FROM decisiones WHERE id=id_participante_importado),
            confirmado_en=CURRENT_TIMESTAMP,estado='vinculado'
            WHERE id_participante_importado IN (SELECT id FROM decisiones)'''),parametros)


def estados_filas_lote(conexion, filas):
    if formato.simplificado(conexion):
        filas=[dict(f,estado=formato.estado_persistente(f['estado'])) for f in filas]
        for desde in range(0,len(filas),200):
            valores,parametros=valores_lote(filas[desde:desde+200],('id','estado'),('INTEGER','VARCHAR(40)'))
            conexion.execute(text('WITH cambios(id,estado) AS (VALUES '+valores+''')
                UPDATE public.fila_clasificacion SET estado=(SELECT estado FROM cambios WHERE id=id_fila)
                WHERE id_fila IN (SELECT id FROM cambios)'''),parametros)
        return
    for desde in range(0,len(filas),200):
        valores,parametros = valores_lote(filas[desde:desde+200],('id','estado','incidencias'),('INTEGER','VARCHAR(40)','TEXT'))
        conexion.execute(text('WITH cambios(id,estado,incidencias) AS (VALUES '+valores+''')
            UPDATE public.fila_clasificacion SET
            estado=(SELECT estado FROM cambios WHERE id=id_fila),
            incidencias=(SELECT incidencias FROM cambios WHERE id=id_fila)
            WHERE id_fila IN (SELECT id FROM cambios)'''),parametros)


def recordar_alias_revision(conexion, texto_alias, normalizado, club):
    """La unicidad existente serializa altas concurrentes; nunca reemplaza un alias."""
    conexion.execute(text('''
        INSERT INTO public.alias_club(texto_alias,texto_normalizado,id_club,contexto_fuente)
        VALUES (:texto,:normalizado,:club,NULL) ON CONFLICT DO NOTHING
    '''), {'texto': texto_alias, 'normalizado': normalizado, 'club': club})
    return [r[0] for r in conexion.execute(text('''
        SELECT id_club FROM public.alias_club WHERE texto_normalizado=:normalizado
        AND (contexto_fuente IS NULL OR BTRIM(contexto_fuente)='')
    '''), {'normalizado': normalizado})]


def identificar_club_revision(conexion, participante, club):
    conexion.execute(text('''UPDATE public.participante_importado
        SET id_club_identificado=:club WHERE id_participante_importado=:id'''),
        {'club': club, 'id': participante})
