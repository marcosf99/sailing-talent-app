"""Migra solo Supabase tras verificar una copia; no borra filas ni catálogos."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from database.database import crear_engine
from psycopg import sql


def ejecutar(carpeta, aplicar=False):
    os.umask(0o077)
    carpeta = Path(carpeta)
    manifest = json.loads((carpeta / 'manifest.json').read_text())
    contenido = (carpeta / 'supabase_antes.json.gz').read_bytes()
    assert hashlib.sha256(contenido).hexdigest() == manifest['sha256'], 'Copia alterada'
    copia = json.loads(gzip.decompress(contenido))
    assert copia['proveedor'] == 'supabase'
    spec = importlib.util.spec_from_file_location('copia_protegida', carpeta / 'restaurar.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    motor = crear_engine('supabase')
    raw = motor.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute("SET LOCAL lock_timeout='10s'; SET LOCAL statement_timeout='120s'")
        # Espera a las escrituras activas y evita cambios durante la verificación.
        cur.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE').format(
            sql.SQL(',').join(sql.Identifier('public', t) for t in copia['tablas'])))
        antes = helper.extraer(cur, list(copia['tablas']))
        for tabla, datos in antes.items():
            assert helper.huella(datos) == manifest['huellas'][tabla], f'Cambió {tabla} desde la copia; crear una copia nueva'
        if not aplicar:
            raw.rollback()
            return {'estado': 'copia y datos verificados', 'conteos': manifest['conteos']}
        for archivo in ('sql/migrations/005_programas_tecnificacion.sql',
                        'sql/catalogos/federaciones_completas.sql'):
            sentencia = (RAIZ / archivo).read_text().replace('BEGIN;', '').replace('COMMIT;', '')
            cur.execute(sentencia)
        # Comprobar TODAS las columnas/filas anteriores, incluidos catálogos y resultados.
        for anterior, datos in copia['tablas'].items():
            tabla = 'federacion' if anterior == 'federacion_autonomica' else anterior
            cur.execute(sql.SQL('SELECT {} FROM {}').format(
                sql.SQL(',').join(map(sql.Identifier, datos['columnas'])), sql.Identifier('public', tabla)))
            filas = [[helper.enc(v) for v in r] for r in cur.fetchall()]
            filas.sort(key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False))
            if anterior == 'federacion_autonomica':
                originales = {r[0][1] for r in datos['filas']}
                filas = [r for r in filas if r[0][1] in originales]
            assert filas == datos['filas'], f'Se alteraron datos de {anterior}; se revierte la migración'
        cur.execute('SELECT count(*),count(*) FILTER (WHERE ambito=\'Autonomico\'),count(*) FILTER (WHERE ambito=\'Nacional\') FROM public.federacion')
        conteos = cur.fetchone()
        assert conteos == (19, 18, 1), 'Catálogo federativo incompleto o duplicado'
        cur.execute('SELECT count(*) FROM public.federacion_autonomica')
        assert cur.fetchone()[0] == 19, 'Vista de compatibilidad incorrecta'
        for tabla in ('programa_tecnificacion', 'pertenencia_programa'):
            cur.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier('public', tabla)))
            assert cur.fetchone()[0] == 0
            cur.execute('SELECT relrowsecurity FROM pg_class WHERE oid=%s::regclass', ('public.' + tabla,))
            assert cur.fetchone()[0], 'RLS no activado'
        cur.execute('SELECT count(*) FROM public.club c LEFT JOIN public.federacion f USING(id_federacion) WHERE f.id_federacion IS NULL')
        assert cur.fetchone()[0] == 0, 'Hay clubes sin federación'
        # No se han registrado programas ni pertenencias ficticias.
        informe = {'estado': 'migrado', 'proveedor': 'supabase',
            'filas_originales_conservadas': manifest['conteos'],
            'federaciones': {'total': 19, 'territoriales': 18, 'nacionales': 1},
            'programas': 0, 'pertenencias': 0}
        (carpeta / 'verificacion_programas.json').write_text(json.dumps(informe, ensure_ascii=False, indent=2))
        raw.commit()
        return informe
    except BaseException:
        raw.rollback()
        raise
    finally:
        raw.close()
        motor.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', required=True)
    parser.add_argument('--aplicar', action='store_true')
    args = parser.parse_args()
    print(json.dumps(ejecutar(args.backup, args.aplicar), ensure_ascii=False))
