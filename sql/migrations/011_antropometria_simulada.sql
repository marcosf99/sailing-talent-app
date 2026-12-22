BEGIN;
ALTER TABLE public.registro_antropometrico ADD COLUMN simulado BOOLEAN NOT NULL DEFAULT FALSE;
COMMENT ON COLUMN public.registro_antropometrico.simulado IS
    'TRUE: medición ficticia para pruebas; no describe el físico real del deportista.';
COMMIT;
