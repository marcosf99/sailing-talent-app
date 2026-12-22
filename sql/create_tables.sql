BEGIN;

SET LOCAL search_path TO public, pg_catalog;

-- ============================================================
-- BASE DE DATOS: Sailing Talent
-- SGBD: PostgreSQL
-- ============================================================


-- ============================================================
-- 1. FEDERACION
-- ============================================================

CREATE TABLE federacion (
    id_federacion INTEGER GENERATED ALWAYS AS IDENTITY,
    nombre VARCHAR(150) NOT NULL,
    siglas VARCHAR(20),
    ambito VARCHAR(20) NOT NULL DEFAULT 'Autonomico' CHECK (ambito IN ('Autonomico','Nacional')),
    comunidad_autonoma VARCHAR(100),
    director_tecnico VARCHAR(150),
    direccion VARCHAR(250),
    telefono VARCHAR(20),
    correo_electronico VARCHAR(150),

    CONSTRAINT pk_federacion
        PRIMARY KEY (id_federacion),

    CONSTRAINT uq_federacion_nombre
        UNIQUE (nombre)
);


-- ============================================================
-- 2. CLUB
-- ============================================================

CREATE TABLE club (
    id_club INTEGER GENERATED ALWAYS AS IDENTITY,
    nombre VARCHAR(150) NOT NULL,
    director_deportivo VARCHAR(150),
    telefono VARCHAR(20),
    localidad VARCHAR(100),
    provincia VARCHAR(100),
    id_federacion INTEGER NOT NULL,

    CONSTRAINT pk_club
        PRIMARY KEY (id_club),

    CONSTRAINT fk_club_federacion
        FOREIGN KEY (id_federacion)
        REFERENCES federacion(id_federacion)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);


-- ============================================================
-- 3. DEPORTISTA
-- ============================================================

CREATE TABLE deportista (
    dni VARCHAR(20) NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    apellidos VARCHAR(150) NOT NULL,
    fecha_nacimiento DATE,
    fecha_nacimiento_simulada BOOLEAN NOT NULL DEFAULT FALSE,
    sexo VARCHAR(20),
    id_club INTEGER,

    CONSTRAINT pk_deportista
        PRIMARY KEY (dni),

    CONSTRAINT chk_deportista_sexo
        CHECK (
            sexo IS NULL
            OR sexo IN ('Masculino', 'Femenino')
        ),

    CONSTRAINT fk_deportista_club
        FOREIGN KEY (id_club)
        REFERENCES club(id_club)
        ON UPDATE CASCADE
        ON DELETE SET NULL
);


-- ============================================================
-- 4. REGISTRO_ANTROPOMETRICO
-- ============================================================

CREATE TABLE registro_antropometrico (
    id_registro INTEGER GENERATED ALWAYS AS IDENTITY,
    fecha DATE NOT NULL,
    simulado BOOLEAN NOT NULL DEFAULT FALSE,
    altura NUMERIC(5,2),
    peso NUMERIC(5,2),
    envergadura NUMERIC(5,2),
    porcentaje_graso NUMERIC(5,2),
    talla_camiseta VARCHAR(20)
        CONSTRAINT chk_talla_camiseta CHECK (talla_camiseta IS NULL OR length(trim(talla_camiseta)) > 0),
    dni_deportista VARCHAR(20) NOT NULL,

    CONSTRAINT pk_registro_antropometrico
        PRIMARY KEY (id_registro),

    CONSTRAINT fk_registro_deportista
        FOREIGN KEY (dni_deportista)
        REFERENCES deportista(dni)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    CONSTRAINT chk_altura_positiva
        CHECK (
            altura IS NULL
            OR altura > 0
        ),

    CONSTRAINT chk_peso_positivo
        CHECK (
            peso IS NULL
            OR peso > 0
        ),

    CONSTRAINT chk_envergadura_positiva
        CHECK (
            envergadura IS NULL
            OR envergadura > 0
        ),

    CONSTRAINT chk_porcentaje_graso
        CHECK (
            porcentaje_graso IS NULL
            OR porcentaje_graso BETWEEN 0 AND 100
        )
);


-- ============================================================
-- 5. CLASE
-- ============================================================

CREATE TABLE clase (
    id_clase INTEGER GENERATED ALWAYS AS IDENTITY,
    nombre VARCHAR(100) NOT NULL,
    numero_tripulantes SMALLINT NOT NULL,
    es_olimpica BOOLEAN NOT NULL,

    CONSTRAINT pk_clase
        PRIMARY KEY (id_clase),

    CONSTRAINT uq_clase_nombre
        UNIQUE (nombre),

    CONSTRAINT chk_numero_tripulantes
        CHECK (
            numero_tripulantes > 0
        )
);


-- ============================================================
-- 6. UNIDAD_COMPETITIVA
-- ============================================================

CREATE TABLE unidad_competitiva (
    id_unidad INTEGER GENERATED ALWAYS AS IDENTITY,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE,
    id_clase INTEGER NOT NULL,

    CONSTRAINT pk_unidad_competitiva
        PRIMARY KEY (id_unidad),

    CONSTRAINT fk_unidad_clase
        FOREIGN KEY (id_clase)
        REFERENCES clase(id_clase)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT chk_unidad_fechas
        CHECK (
            fecha_fin IS NULL
            OR fecha_fin >= fecha_inicio
        )
);


-- ============================================================
-- 7. FORMA_PARTE
-- Relación N:M entre DEPORTISTA y UNIDAD_COMPETITIVA
-- ============================================================

CREATE TABLE forma_parte (
    dni_deportista VARCHAR(20) NOT NULL,
    id_unidad INTEGER NOT NULL,
    rol VARCHAR(30),

    CONSTRAINT pk_forma_parte
        PRIMARY KEY (dni_deportista, id_unidad),

    CONSTRAINT fk_forma_parte_deportista
        FOREIGN KEY (dni_deportista)
        REFERENCES deportista(dni)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    CONSTRAINT fk_forma_parte_unidad
        FOREIGN KEY (id_unidad)
        REFERENCES unidad_competitiva(id_unidad)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    CONSTRAINT chk_forma_parte_rol
        CHECK (
            rol IS NULL
            OR rol IN ('Patron', 'Tripulante')
        )
);


-- ============================================================
-- 8. COMPETICION
-- ============================================================

CREATE TABLE competicion (
    id_competicion INTEGER GENERATED ALWAYS AS IDENTITY,
    nombre VARCHAR(200) NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    localidad VARCHAR(100),
    nivel VARCHAR(30),
    id_clase INTEGER NOT NULL,
    participantes_flota INTEGER,
    fuente_flota VARCHAR(1000),
    CONSTRAINT chk_contexto_flota CHECK (
        (participantes_flota IS NULL AND fuente_flota IS NULL)
        OR (participantes_flota IS NOT NULL AND participantes_flota>=1
            AND fuente_flota IS NOT NULL AND BTRIM(fuente_flota)<>'')),

    CONSTRAINT pk_competicion
        PRIMARY KEY (id_competicion),

    CONSTRAINT fk_competicion_clase
        FOREIGN KEY (id_clase)
        REFERENCES clase(id_clase)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT chk_competicion_fechas
        CHECK (
            fecha_fin >= fecha_inicio
        ),

    CONSTRAINT chk_competicion_nivel
        CHECK (
            nivel IS NULL
            OR nivel IN ('Autonomico', 'Nacional', 'Internacional')
        )
);


-- ============================================================
-- 9. PARTICIPA_EN
-- Relación N:M entre UNIDAD_COMPETITIVA y COMPETICION
-- ============================================================

CREATE TABLE participa_en (
    id_unidad INTEGER NOT NULL,
    id_competicion INTEGER NOT NULL,
    posicion_general INTEGER,
    posicion_categoria INTEGER,
    puntos NUMERIC(10,2),

    CONSTRAINT pk_participa_en
        PRIMARY KEY (id_unidad, id_competicion),

    CONSTRAINT fk_participa_unidad
        FOREIGN KEY (id_unidad)
        REFERENCES unidad_competitiva(id_unidad)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    CONSTRAINT fk_participa_competicion
        FOREIGN KEY (id_competicion)
        REFERENCES competicion(id_competicion)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    CONSTRAINT chk_posicion_general
        CHECK (
            posicion_general IS NULL
            OR posicion_general > 0
        ),

    CONSTRAINT chk_posicion_categoria
        CHECK (
            posicion_categoria IS NULL
            OR posicion_categoria > 0
        ),

    CONSTRAINT chk_puntos
        CHECK (
            puntos IS NULL
            OR puntos >= 0
        )
);


-- ============================================================
-- 10. TECNICO
-- ============================================================

CREATE TABLE tecnico (
    dni VARCHAR(20) NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    apellidos VARCHAR(150) NOT NULL,
    titulacion VARCHAR(100),

    CONSTRAINT pk_tecnico
        PRIMARY KEY (dni)
);


-- ============================================================
-- 11. INFORME
-- ============================================================

CREATE TABLE informe (
    id_informe INTEGER GENERATED ALWAYS AS IDENTITY,
    fecha DATE NOT NULL,

    estrategia SMALLINT,
    tactica SMALLINT,
    trimado SMALLINT,
    tecnica SMALLINT,

    fortalezas TEXT,
    debilidades TEXT,
    recomendaciones TEXT,

    dni_deportista VARCHAR(20) NOT NULL,
    dni_tecnico VARCHAR(20) NOT NULL,

    CONSTRAINT pk_informe
        PRIMARY KEY (id_informe),

    CONSTRAINT fk_informe_deportista
        FOREIGN KEY (dni_deportista)
        REFERENCES deportista(dni)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    CONSTRAINT fk_informe_tecnico
        FOREIGN KEY (dni_tecnico)
        REFERENCES tecnico(dni)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT chk_informe_estrategia
        CHECK (
            estrategia IS NULL
            OR estrategia BETWEEN 1 AND 5
        ),

    CONSTRAINT chk_informe_tactica
        CHECK (
            tactica IS NULL
            OR tactica BETWEEN 1 AND 5
        ),

    CONSTRAINT chk_informe_trimado
        CHECK (
            trimado IS NULL
            OR trimado BETWEEN 1 AND 5
        ),

    CONSTRAINT chk_informe_tecnica
        CHECK (
            tecnica IS NULL
            OR tecnica BETWEEN 1 AND 5
        )
);


-- ============================================================
-- IMPORTACION Y REVISION DE CLASIFICACIONES
-- Cinco tablas nuevas. Sin datos de ejemplo.
-- ============================================================

-- Permite exigir que la competicion confirmada pertenezca a la clase
-- elegida en la importacion. No cambia las filas de competicion.
ALTER TABLE competicion
    ADD CONSTRAINT uq_competicion_id_clase
    UNIQUE (id_competicion, id_clase);

-- ============================================================
-- 12. DOCUMENTO_CLASIFICACION
-- Una importacion corresponde a una clase y a una version de la fuente.
-- Los datos de competicion pueden completarse durante la revision.
-- ============================================================
CREATE TABLE documento_clasificacion (
    id_importacion INTEGER GENERATED ALWAYS AS IDENTITY,
    tipo_fuente VARCHAR(10) NOT NULL,
    nombre_archivo TEXT,
    url_origen TEXT,
    referencia_documento TEXT NOT NULL,
    huella_documento VARCHAR(64) NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado VARCHAR(30) NOT NULL DEFAULT 'recibida',
    datos_regata_propuestos JSONB NOT NULL DEFAULT '{}'::JSONB,
    nivel VARCHAR(30),
    id_clase INTEGER NOT NULL,
    tipo_clasificacion VARCHAR(20) NOT NULL DEFAULT 'sin_confirmar',
    estructura_fuente JSONB NOT NULL DEFAULT '{}'::JSONB,
    criterio_inclusion JSONB,
    observaciones TEXT,
    id_competicion INTEGER,

    CONSTRAINT pk_importacion_clasificacion PRIMARY KEY (id_importacion),
    -- Clave de apoyo para que las filas confirmen resultados de esta
    -- misma competicion, nunca de una competicion diferente.
    CONSTRAINT uq_importacion_competicion
        UNIQUE (id_importacion, id_competicion),
    CONSTRAINT fk_importacion_clase
        FOREIGN KEY (id_clase) REFERENCES clase(id_clase)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_importacion_competicion_clase
        FOREIGN KEY (id_competicion, id_clase)
        REFERENCES competicion(id_competicion, id_clase)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_importacion_tipo_fuente
        CHECK (tipo_fuente IN ('pdf', 'enlace')),
    CONSTRAINT chk_importacion_fuente
        CHECK (
            (tipo_fuente = 'pdf' AND NULLIF(BTRIM(nombre_archivo), '') IS NOT NULL)
            OR (tipo_fuente = 'enlace' AND NULLIF(BTRIM(url_origen), '') IS NOT NULL)
        ),
    CONSTRAINT chk_importacion_documento
        CHECK (BTRIM(referencia_documento) <> ''),
    CONSTRAINT chk_importacion_huella
        CHECK (huella_documento ~ '^[0-9a-f]{64}$'),
    CONSTRAINT chk_importacion_estado
        CHECK (estado IN (
            'recibida', 'extraida', 'en_revision', 'parcialmente_importada',
            'completada', 'error', 'cancelada'
        )),
    CONSTRAINT chk_importacion_nivel
        CHECK (nivel IN ('Autonomico', 'Nacional', 'Internacional')),
    CONSTRAINT chk_importacion_tipo_clasificacion
        CHECK (tipo_clasificacion IN ('provisional', 'definitiva', 'sin_confirmar')),
    CONSTRAINT chk_documento_propuesta
        CHECK (JSONB_TYPEOF(datos_regata_propuestos) = 'object'),
    CONSTRAINT chk_documento_confirmado_sin_propuesta
        CHECK (id_competicion IS NULL OR datos_regata_propuestos = '{}'::JSONB),
    CONSTRAINT chk_documento_estructura
        CHECK (JSONB_TYPEOF(estructura_fuente) = 'object'),
    CONSTRAINT chk_importacion_criterio
        CHECK (JSONB_TYPEOF(criterio_inclusion) = 'object'),
    CONSTRAINT chk_importacion_confirmacion
        CHECK (
            estado NOT IN ('parcialmente_importada', 'completada')
            OR (id_competicion IS NOT NULL AND nivel IS NOT NULL
                AND criterio_inclusion IS NOT NULL)
        )
);

COMMENT ON COLUMN documento_clasificacion.huella_documento IS
    'SHA-256 en hexadecimal minusculo de la copia de la fuente. No es unica: un documento puede contener varias clases.';
COMMENT ON COLUMN documento_clasificacion.criterio_inclusion IS
    'Instantanea JSON del criterio confirmado: Autonomico <=40, Nacional <=80 o Internacional con ESP en numero de vela; incluye empates en el corte.';

-- actualizado_en cambia automaticamente cuando se modifica la importacion.
CREATE FUNCTION actualizar_fecha_importacion_clasificacion()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path=pg_catalog,public
AS $$
BEGIN
    NEW.actualizado_en := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_importacion_actualizado_en
    BEFORE UPDATE ON documento_clasificacion
    FOR EACH ROW
    EXECUTE FUNCTION actualizar_fecha_importacion_clasificacion();

-- ============================================================
-- 13. FILA_CLASIFICACION
-- Una fila representa una unidad de la clasificacion original.
-- Las posiciones NO son unicas: se conservan los empates oficiales.
-- ============================================================
CREATE TABLE fila_clasificacion (
    id_fila INTEGER GENERATED ALWAYS AS IDENTITY,
    id_importacion INTEGER NOT NULL,
    numero_fila INTEGER NOT NULL,
    pagina_origen INTEGER,
    datos_originales JSONB NOT NULL,
    numero_vela_original VARCHAR(100),
    posicion_general INTEGER,
    puntos NUMERIC(10,2),
    categoria_original VARCHAR(100),
    posicion_categoria INTEGER,
    estado VARCHAR(30) NOT NULL DEFAULT 'pendiente',
    observaciones_revision TEXT,
    id_unidad_confirmada INTEGER,
    id_competicion_confirmada INTEGER,

    CONSTRAINT pk_fila_clasificacion_importada PRIMARY KEY (id_fila),
    CONSTRAINT uq_fila_importacion_numero UNIQUE (id_importacion, numero_fila),
    CONSTRAINT fk_fila_importacion
        FOREIGN KEY (id_importacion)
        REFERENCES documento_clasificacion(id_importacion)
        ON UPDATE CASCADE ON DELETE CASCADE,
    -- MATCH FULL exige que ambas columnas sean NULL o ambas tengan valor.
    CONSTRAINT fk_fila_resultado_confirmado
        FOREIGN KEY (id_unidad_confirmada, id_competicion_confirmada)
        REFERENCES participa_en(id_unidad, id_competicion)
        MATCH FULL ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_fila_competicion_importacion
        FOREIGN KEY (id_importacion, id_competicion_confirmada)
        REFERENCES documento_clasificacion(id_importacion, id_competicion)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_fila_numero CHECK (numero_fila > 0),
    CONSTRAINT chk_fila_pagina CHECK (pagina_origen > 0),
    CONSTRAINT chk_fila_datos CHECK (JSONB_TYPEOF(datos_originales) = 'object'),
    CONSTRAINT chk_fila_posicion_general CHECK (posicion_general > 0),
    CONSTRAINT chk_fila_posicion_categoria CHECK (posicion_categoria > 0),
    CONSTRAINT chk_fila_puntos CHECK (puntos >= 0),
    CONSTRAINT chk_fila_estado
        CHECK (estado IN (
            'pendiente', 'importada', 'excluida'
        )),
    CONSTRAINT chk_fila_importada
        CHECK (
            estado <> 'importada'
            OR (id_unidad_confirmada IS NOT NULL
                AND id_competicion_confirmada IS NOT NULL
                AND posicion_general IS NOT NULL AND puntos IS NOT NULL)
        )
);

COMMENT ON COLUMN fila_clasificacion.id_competicion_confirmada IS
    'Junto con id_unidad_confirmada identifica el resultado en participa_en; debe pertenecer a la competicion confirmada de la importacion.';

-- ============================================================
-- 14. PARTICIPANTE_IMPORTADO
-- Esta es la lista persistente de participantes pendientes de revision.
-- Cada aparicion en una fila es independiente: no se inventan DNI ni fechas.
-- ============================================================
CREATE TABLE participante_importado (
    id_participante_importado INTEGER GENERATED ALWAYS AS IDENTITY,
    id_fila INTEGER NOT NULL,
    orden_en_tripulacion SMALLINT NOT NULL,
    nombre_original TEXT NOT NULL,
    nombre_propuesto VARCHAR(100),
    apellidos_propuestos VARCHAR(150),
    documento_propuesto VARCHAR(20),
    fecha_nacimiento_propuesta DATE,
    sexo_propuesto VARCHAR(20),
    club_original TEXT,
    federacion_original TEXT,
    id_club_identificado INTEGER,
    rol_propuesto VARCHAR(30),
    estado VARCHAR(30) NOT NULL DEFAULT 'pendiente_revision',
    observaciones_revision TEXT,
    dni_deportista_confirmado VARCHAR(20),
    confirmado_en TIMESTAMPTZ,

    CONSTRAINT pk_participante_importado PRIMARY KEY (id_participante_importado),
    CONSTRAINT uq_participante_fila_orden UNIQUE (id_fila, orden_en_tripulacion),
    CONSTRAINT uq_participante_fila_deportista UNIQUE (id_fila, dni_deportista_confirmado),
    CONSTRAINT fk_participante_fila
        FOREIGN KEY (id_fila) REFERENCES fila_clasificacion(id_fila)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_participante_club
        FOREIGN KEY (id_club_identificado) REFERENCES club(id_club)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_participante_deportista
        FOREIGN KEY (dni_deportista_confirmado) REFERENCES deportista(dni)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_participante_orden CHECK (orden_en_tripulacion > 0),
    CONSTRAINT chk_participante_nombre CHECK (BTRIM(nombre_original) <> ''),
    CONSTRAINT chk_participante_sexo
        CHECK (sexo_propuesto IN ('Masculino', 'Femenino')),
    CONSTRAINT chk_participante_rol
        CHECK (rol_propuesto IN ('Patron', 'Tripulante')),
    CONSTRAINT chk_participante_estado
        CHECK (estado IN (
            'pendiente_revision', 'pendiente_datos', 'vinculado',
            'nuevo_confirmado', 'descartado'
        )),
    CONSTRAINT chk_participante_confirmacion_fecha
        CHECK ((dni_deportista_confirmado IS NULL) = (confirmado_en IS NULL)),
    CONSTRAINT chk_participante_confirmado
        CHECK (
            estado NOT IN ('vinculado', 'nuevo_confirmado')
            OR dni_deportista_confirmado IS NOT NULL
        )
);

COMMENT ON COLUMN participante_importado.id_club_identificado IS
    'Club identificado en la fuente. No actualiza automaticamente el club actual del deportista.';
COMMENT ON COLUMN participante_importado.documento_propuesto IS
    'Dato pendiente de verificar; no crea ni identifica automaticamente un deportista definitivo.';

-- ============================================================
-- 15. DECISION_IDENTIDAD
-- N:M: decisiones aceptadas o rechazadas entre apariciones y deportistas.
-- ============================================================
CREATE TABLE decision_identidad (
    id_participante_importado INTEGER NOT NULL,
    dni_deportista VARCHAR(20) NOT NULL,
    motivos TEXT,
    estado_revision VARCHAR(20) NOT NULL,
    revisado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_coincidencia_propuesta
        PRIMARY KEY (id_participante_importado, dni_deportista),
    CONSTRAINT fk_coincidencia_participante
        FOREIGN KEY (id_participante_importado)
        REFERENCES participante_importado(id_participante_importado)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_coincidencia_deportista
        FOREIGN KEY (dni_deportista) REFERENCES deportista(dni)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_coincidencia_estado
        CHECK (estado_revision IN ('aceptada', 'rechazada'))
);

-- Vista de lectura compatible; las sugerencias se calculan y no se almacenan.
CREATE VIEW coincidencia_propuesta AS SELECT id_participante_importado,dni_deportista,
    CAST(NULL AS NUMERIC(6,5)) AS indice_similitud,motivos,estado_revision,revisado_en FROM decision_identidad;
ALTER VIEW coincidencia_propuesta SET (security_invoker=true);
REVOKE ALL ON coincidencia_propuesta FROM PUBLIC;

-- ============================================================
-- 16. ALIAS_CLUB
-- Una abreviatura solo puede identificar un club en el mismo contexto.
-- Para abreviaturas ambiguas se debe especificar el contexto de la fuente.
-- ============================================================
CREATE TABLE alias_club (
    id_alias INTEGER GENERATED ALWAYS AS IDENTITY,
    texto_alias VARCHAR(250) NOT NULL,
    texto_normalizado VARCHAR(250) NOT NULL,
    id_club INTEGER NOT NULL,
    contexto_fuente VARCHAR(250),
    confirmado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_alias_club PRIMARY KEY (id_alias),
    CONSTRAINT fk_alias_club
        FOREIGN KEY (id_club) REFERENCES club(id_club)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_alias_texto CHECK (BTRIM(texto_alias) <> ''),
    CONSTRAINT chk_alias_normalizado
        CHECK (texto_normalizado <> ''
            AND texto_normalizado = LOWER(BTRIM(texto_normalizado)))
);

-- Indices para revisar pendientes y resolver claves foraneas.
CREATE INDEX idx_importacion_competicion_clase
    ON documento_clasificacion (id_competicion, id_clase);
CREATE INDEX idx_importacion_clase ON documento_clasificacion (id_clase);
CREATE INDEX idx_importacion_estado ON documento_clasificacion (estado);
CREATE INDEX idx_fila_importacion_estado
    ON fila_clasificacion (id_importacion, estado);
CREATE INDEX idx_fila_resultado_confirmado
    ON fila_clasificacion (id_unidad_confirmada, id_competicion_confirmada);
CREATE INDEX idx_participante_club ON participante_importado (id_club_identificado);
CREATE INDEX idx_participante_deportista ON participante_importado (dni_deportista_confirmado);
CREATE INDEX idx_participante_estado ON participante_importado (estado);
CREATE INDEX idx_coincidencia_deportista ON decision_identidad (dni_deportista);
CREATE UNIQUE INDEX uq_coincidencia_aceptada
    ON decision_identidad (id_participante_importado)
    WHERE estado_revision = 'aceptada';
CREATE INDEX idx_alias_club ON alias_club (id_club);
CREATE UNIQUE INDEX uq_alias_contexto
    ON alias_club (texto_normalizado, LOWER(BTRIM(COALESCE(contexto_fuente, ''))));

-- RLS existe en PostgreSQL tanto en Supabase como en Cloud SQL.
-- Sin politicas, la Data API no da acceso a estos datos de revision.
-- El backend conectado como propietario de las tablas sigue teniendo acceso.
-- Si se usa un usuario SQL distinto, habra que definir sus permisos/politicas.
ALTER TABLE documento_clasificacion ENABLE ROW LEVEL SECURITY;
ALTER TABLE fila_clasificacion ENABLE ROW LEVEL SECURITY;
ALTER TABLE participante_importado ENABLE ROW LEVEL SECURITY;
ALTER TABLE decision_identidad ENABLE ROW LEVEL SECURITY;
ALTER TABLE alias_club ENABLE ROW LEVEL SECURITY;

-- La confirmacion del numero de tripulantes, sus fechas de pertenencia,
-- la seleccion ESP/40/80 y la escritura atomica del resultado se aplicaran
-- en el servicio de importacion. Este script crea solo el soporte de datos.

-- Memoria de decisiones explícitas; una variante puede corresponder a homónimos.
CREATE TABLE variante_nombre_deportista (
    dni_deportista VARCHAR(20) NOT NULL REFERENCES deportista(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    id_club INTEGER NOT NULL REFERENCES club(id_club) ON UPDATE CASCADE ON DELETE RESTRICT,
    nombre_original TEXT NOT NULL CHECK (BTRIM(nombre_original)<>''),
    nombre_normalizado TEXT NOT NULL CHECK (BTRIM(nombre_normalizado)<>''),
    id_participante_origen INTEGER REFERENCES participante_importado(id_participante_importado) ON DELETE SET NULL,
    confirmado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dni_deportista,id_club,nombre_normalizado)
);
CREATE INDEX idx_variante_nombre_deportista_buscar ON variante_nombre_deportista(nombre_normalizado,id_club);
ALTER TABLE variante_nombre_deportista ENABLE ROW LEVEL SECURITY;

CREATE TABLE descarte_nombre_deportista (
    dni_deportista VARCHAR(20) NOT NULL REFERENCES deportista(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    id_club INTEGER NOT NULL REFERENCES club(id_club) ON UPDATE CASCADE ON DELETE RESTRICT,
    nombre_original TEXT NOT NULL CHECK (BTRIM(nombre_original)<>''),
    nombre_normalizado TEXT NOT NULL CHECK (BTRIM(nombre_normalizado)<>''),
    id_participante_origen INTEGER REFERENCES participante_importado(id_participante_importado) ON DELETE SET NULL,
    confirmado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dni_deportista,id_club,nombre_normalizado)
);
CREATE INDEX idx_descarte_nombre_deportista_buscar ON descarte_nombre_deportista(nombre_normalizado,id_club);
ALTER TABLE descarte_nombre_deportista ENABLE ROW LEVEL SECURITY;

-- Uniones revisadas: conserva documentos y datos originales para auditoría.
CREATE TABLE fusion_deportista (
    id_fusion INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    documento_origen VARCHAR(20) NOT NULL,
    documento_conservado VARCHAR(20) NOT NULL,
    dni_deportista VARCHAR(20) REFERENCES deportista(dni)
        ON UPDATE CASCADE ON DELETE SET NULL,
    motivo TEXT NOT NULL CHECK (BTRIM(motivo) <> ''),
    datos_antes JSONB NOT NULL,
    ficha_despues JSONB NOT NULL
);
CREATE INDEX idx_fusion_deportista_destino ON fusion_deportista(dni_deportista);
ALTER TABLE fusion_deportista ENABLE ROW LEVEL SECURITY;

-- Programas por federación, clase y técnico, y pertenencias temporales.
CREATE TABLE programa_tecnificacion (
    programa_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL CHECK (BTRIM(nombre) <> ''),
    federacion_id INTEGER NOT NULL REFERENCES federacion(id_federacion) ON UPDATE CASCADE ON DELETE RESTRICT,
    clase_id INTEGER NOT NULL REFERENCES clase(id_clase) ON UPDATE CASCADE ON DELETE RESTRICT,
    tecnico_id VARCHAR(20) NOT NULL REFERENCES tecnico(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    nivel VARCHAR(100) NOT NULL CHECK (BTRIM(nivel) <> ''),
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE,
    descripcion TEXT,
    CONSTRAINT chk_programa_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio)
);
CREATE INDEX idx_programa_federacion ON programa_tecnificacion(federacion_id);
CREATE INDEX idx_programa_clase ON programa_tecnificacion(clase_id);
CREATE INDEX idx_programa_tecnico ON programa_tecnificacion(tecnico_id);
ALTER TABLE programa_tecnificacion ENABLE ROW LEVEL SECURITY;

CREATE TABLE pertenencia_programa (
    pertenencia_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    programa_id INTEGER NOT NULL REFERENCES programa_tecnificacion(programa_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    deportista_id VARCHAR(20) NOT NULL REFERENCES deportista(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE,
    motivo_salida VARCHAR(250),
    CONSTRAINT chk_pertenencia_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio),
    CONSTRAINT uq_pertenencia_periodo UNIQUE (programa_id,deportista_id,fecha_inicio)
);
CREATE INDEX idx_pertenencia_deportista ON pertenencia_programa(deportista_id);
ALTER TABLE pertenencia_programa ENABLE ROW LEVEL SECURITY;

-- Procedencia de fechas de ensayo; misma definición que la migración 008.
COMMENT ON COLUMN public.deportista.fecha_nacimiento_simulada IS
    'TRUE: fecha ficticia para ensayos; no es una fecha verificada ni estimación de la edad real.';
CREATE OR REPLACE FUNCTION public.desmarcar_nacimiento_simulado()
RETURNS TRIGGER LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
BEGIN
    IF NEW.fecha_nacimiento IS DISTINCT FROM OLD.fecha_nacimiento THEN
        NEW.fecha_nacimiento_simulada := FALSE;
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.desmarcar_nacimiento_simulado() FROM PUBLIC;
DROP TRIGGER IF EXISTS trg_desmarcar_nacimiento_simulado ON public.deportista;
CREATE TRIGGER trg_desmarcar_nacimiento_simulado
    BEFORE UPDATE OF fecha_nacimiento ON public.deportista
    FOR EACH ROW EXECUTE FUNCTION public.desmarcar_nacimiento_simulado();


CREATE TABLE seguimiento_deportista (
    dni_deportista VARCHAR(20) NOT NULL REFERENCES deportista(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    version INTEGER NOT NULL CHECK (version > 0),
    responsable VARCHAR(20) REFERENCES tecnico(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    estado VARCHAR(30) NOT NULL CHECK (estado IN ('En observación','Contactar','Evaluación técnica','En pausa','Cerrado')),
    prioridad VARCHAR(10) NOT NULL CHECK (prioridad IN ('Alta','Normal','Baja')),
    motivo VARCHAR(2000) NOT NULL CHECK (BTRIM(motivo) <> ''),
    proxima_accion VARCHAR(1000),
    fecha_revision DATE,
    actualizado_por VARCHAR(100) NOT NULL CHECK (BTRIM(actualizado_por) <> ''),
    actualizado_en TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dni_deportista,version),
    CONSTRAINT chk_seguimiento_accion CHECK (
        (estado='Cerrado' AND proxima_accion IS NULL AND fecha_revision IS NULL)
        OR (estado<>'Cerrado' AND proxima_accion IS NOT NULL AND BTRIM(proxima_accion)<>'' AND fecha_revision IS NOT NULL))
);
CREATE INDEX idx_seguimiento_responsable ON seguimiento_deportista(responsable);
ALTER TABLE seguimiento_deportista ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON seguimiento_deportista FROM PUBLIC;

COMMIT;
