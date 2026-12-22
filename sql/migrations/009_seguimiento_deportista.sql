-- Planes de trabajo versionados; no modifica resultados ni datos de identidad.
BEGIN;
CREATE TABLE public.seguimiento_deportista (
    dni_deportista VARCHAR(20) NOT NULL REFERENCES public.deportista(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
    version INTEGER NOT NULL CHECK (version > 0),
    responsable VARCHAR(20) REFERENCES public.tecnico(dni) ON UPDATE CASCADE ON DELETE RESTRICT,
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
CREATE INDEX idx_seguimiento_responsable ON public.seguimiento_deportista(responsable);
ALTER TABLE public.seguimiento_deportista ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.seguimiento_deportista FROM PUBLIC, anon, authenticated;
COMMIT;
