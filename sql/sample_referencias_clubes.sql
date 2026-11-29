-- Equivalencias contrastadas o confirmadas por el usuario el 29/11/2026.
-- Aplicar después de sample_clubes_archivo.sql. No modifica fichas deportivas.
-- Los contextos sha256 solo se aplican al PDF exacto, nunca a otra regata.
BEGIN;
SET LOCAL lock_timeout='10s';
LOCK TABLE public.club,public.alias_club IN SHARE ROW EXCLUSIVE MODE;
CREATE TEMP TABLE nuevos_clubes_fuente(nombre TEXT,federacion TEXT) ON COMMIT DROP;
INSERT INTO nuevos_clubes_fuente VALUES
('Club Nàutic Costa Brava - Vela Palamós','Federación Catalana de Vela'),
('Club Marina Sada','Real Federación Gallega de Vela');
DO $$ BEGIN
IF EXISTS(SELECT 1 FROM nuevos_clubes_fuente n WHERE (SELECT COUNT(*) FROM public.federacion_autonomica f WHERE f.nombre=n.federacion)<>1) THEN RAISE EXCEPTION 'Federación de referencia ausente o ambigua'; END IF;
IF EXISTS(SELECT 1 FROM nuevos_clubes_fuente n JOIN public.club c ON c.nombre=n.nombre JOIN public.federacion_autonomica f ON f.id_federacion=c.id_federacion WHERE f.nombre<>n.federacion) THEN RAISE EXCEPTION 'Club ya asociado a otra federación'; END IF;
END $$;
INSERT INTO public.club(nombre,id_federacion)
SELECT n.nombre,f.id_federacion FROM nuevos_clubes_fuente n JOIN public.federacion_autonomica f ON f.nombre=n.federacion
WHERE NOT EXISTS(SELECT 1 FROM public.club c WHERE c.nombre=n.nombre);
CREATE TEMP TABLE equivalencias_fuente(texto TEXT,normalizado TEXT,club TEXT,contexto TEXT) ON COMMIT DROP;
INSERT INTO equivalencias_fuente VALUES
('C.N. Rápita','c n rapita','Club Nàutic Sa Ràpita','sha256:cfbc70aed3a4cc363d6630410b47326be8bef0859aeab3bf324c7e020b286be6'),
('CABOS REGATTA - TEAM BALÍS','cabos regatta team balis','Club Nàutic El Balís',NULL),
('Club Marina Sada','club marina sada','Club Marina Sada',NULL),
('CN COSTA BRAVA - VELA PALAMOS','cn costa brava vela palamos','Club Nàutic Costa Brava - Vela Palamós',NULL),
('CN PUERTO SHERY','cn puerto shery','Club Náutico Puerto Sherry',NULL),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:04be23972b4396a9aec007a7b06bcf06f75d51480ad89ebfa3eab451a7fc34ea'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:2a8df6fed19a2e63cc3b54a8d7186521110255ab24b4534cf585f4b74cbe2cd7'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:33d3c3aaea5fb2cd1d72db8296d050d54ce0734cc58ab7218150cfff62bef2d4'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:36298a7a01567822e5f0ccba7781b231331169d94280f17eb1ad934561efef04'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:39977704d3d57ae34279def51ba2fd60ab01d0076f906d02329c8e8c729311f3'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:5d973c9b0653f1bb80ca014dc4d12f8234ecd0ff65a6e5fe04b7c0c307a5b827'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:68ab0e25d5ac291ec0f61643d379f1167ccc19dd684455b7b87bf566a9a12897'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:68f699f51ad5d2bc38dcba6e3bf492e9ec54dc1797b54722526bb583af01c96d'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:787347f229603d9dab30cee328c87bd68387c2e1e05dfb365327508afbea6c95'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:84f6cf3372533afa6aef75aba246221719e8bdb17b5c6b16b593930af8419528'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:8ac855c802b8057a1c23bd2b7fc38629b6f61bf9a36d88950ff0feeb370a829f'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:949406cd855c01757619d1b65d67c01b79cb9fe8d92ec67659b143b3c784fb84'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:ac5d61a313ac0a045032494b47e14e30eb3f689f5e19b3197dd9ce1534c7b3e9'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:add413d4044c824ccef5f3fe6dff2d2c678740c700440cc1efb39957cd07a984'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:c0b4e36d704923dbc5e3b5f7224b222f341e432855f0db98d2efeacbac9d35bb'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:c9dc293dc2aa2352f6ba493dce4e9efa7338a7421252923dcb9e2ad1a0e34378'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:ccbce21127cc09e0ccc49f201a2948efa4084b1fc4275bf056ad7506721c4e63'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:dfd8d6694ed15d90348de0d67c7ad028a2f135ec2943d8140da77ad1f1fcc7dc'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:e6bb89beebd8d0734473fa69b0eec6f5a638e01b6e46cdee478e54ccd0c3bfb7'),
('CN Ràpita','cn rapita','Club Nàutic Sa Ràpita','sha256:f9a04ba62bc64ce88e8270490601e0a5e3495f82faa3aa10d6525db95113c80e'),
('CNA','cna','Club Nàutic S''Arenal','sha256:ce7136c5fec21ad314e196c0c7541cabfdb9c1fc657c55872861227f7067b268'),
('CNCB & CV PALAMOS','cncb cv palamos','Club Nàutic Costa Brava - Vela Palamós',NULL),
('CODIGO CERO','codigo cero','Club Deportivo Código Cero',NULL),
('FBV - CMSAP','fbv cmsap','Club Marítimo San Antonio de la Playa',NULL),
('FBV - CNARENAL - ZAOLI - MARINEPOOL','fbv cnarenal zaoli marinepool','Club Nàutic S''Arenal',NULL),
('FBV - CNARENAL','fbv cnarenal','Club Nàutic S''Arenal',NULL),
('INDIGO LIFE - TEAM BALÍS','indigo life team balis','Club Nàutic El Balís',NULL),
('RCNA','rcna','Real Club Náutico de Arrecife',NULL),
('Real Club Náutico de Castr','real club nautico de castr','Real Club Náutico de Castro Urdiales','sha256:a93d0571982e716ea4da706de0ccf7ed50526a29d9d8ce1a4d1009f4d4056b80'),
('Real Club Náutico de Gran Can','real club nautico de gran can','Real Club Náutico de Gran Canaria',NULL),
('TEAM BALÍS - VELA CATALANA','team balis vela catalana','Club Nàutic El Balís',NULL),
('Team Balis','team balis','Club Nàutic El Balís',NULL),
('TEAM RCNB - VELA CATALANA','team rcnb vela catalana','Real Club Náutico de Barcelona',NULL);
DO $$ BEGIN
IF EXISTS(SELECT 1 FROM equivalencias_fuente n WHERE (SELECT COUNT(*) FROM public.club c WHERE c.nombre=n.club)<>1) THEN RAISE EXCEPTION 'Club de referencia ausente o ambiguo'; END IF;
IF EXISTS(SELECT 1 FROM equivalencias_fuente n JOIN public.club c ON c.nombre=n.club JOIN public.alias_club a ON a.texto_normalizado=n.normalizado AND COALESCE(BTRIM(a.contexto_fuente),'')=COALESCE(n.contexto,'') WHERE a.id_club<>c.id_club) THEN RAISE EXCEPTION 'Equivalencia existente incompatible: revisar sin sobrescribir'; END IF;
END $$;
INSERT INTO public.alias_club(texto_alias,texto_normalizado,id_club,contexto_fuente)
SELECT n.texto,n.normalizado,c.id_club,n.contexto FROM equivalencias_fuente n JOIN public.club c ON c.nombre=n.club
WHERE NOT EXISTS(SELECT 1 FROM public.alias_club a WHERE a.texto_normalizado=n.normalizado AND COALESCE(BTRIM(a.contexto_fuente),'')=COALESCE(n.contexto,''));
COMMIT;
