BEGIN;
ALTER TABLE public.competicion
    ADD COLUMN participantes_flota INTEGER,
    ADD COLUMN fuente_flota VARCHAR(1000),
    ADD CONSTRAINT chk_contexto_flota CHECK (
        (participantes_flota IS NULL AND fuente_flota IS NULL)
        OR (participantes_flota IS NOT NULL AND participantes_flota>=1
            AND fuente_flota IS NOT NULL AND BTRIM(fuente_flota)<>''));
COMMIT;
