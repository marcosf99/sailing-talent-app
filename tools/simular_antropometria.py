"""Prepara una copia y un plan; --aplicar añade solo las mediciones autorizadas."""
import argparse
import gzip
import hashlib
import json
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from sqlalchemy import text

RAIZ=Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:sys.path.insert(0,str(RAIZ))
from database.database import crear_engine
from services.antropometria_simulada import generar,VERSION
from services.antropometria import validar,MEDIDAS


def normal(valor):return json.loads(json.dumps(valor,default=str,sort_keys=True))
def huella(valor):return hashlib.sha256(json.dumps(valor,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def snapshot(c):
    nombres=c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")).scalars().all()
    salida={}
    for tabla in nombres:
        identificador=c.dialect.identifier_preparer.quote(tabla)
        filas=[dict(r) for r in c.execute(text('SELECT * FROM public.'+identificador)).mappings()]
        salida[tabla]=sorted(normal(filas),key=lambda r:json.dumps(r,sort_keys=True))
    return salida


def decodificar(filas):
    salida=[]
    for r in filas:
        r=dict(r,fecha=date.fromisoformat(r['fecha']))
        for campo in MEDIDAS:r[campo]=Decimal(r[campo]) if r[campo] is not None else None
        validar(r)
        salida.append(r)
    return salida


def ejecutar(engine,carpeta,hasta,aplicar=False):
    carpeta.mkdir(parents=True,exist_ok=True)
    copia=carpeta/'antes.json.gz';manifiesto=carpeta/'manifest.json';archivo_plan=carpeta/'plan.json'
    if not copia.exists():
        with engine.connect().execution_options(isolation_level='REPEATABLE READ') as c:
            with c.begin():
                c.execute(text('SET TRANSACTION READ ONLY'))
                antes=snapshot(c)
        personas=[dict(p,fecha_nacimiento=date.fromisoformat(p['fecha_nacimiento']) if p.get('fecha_nacimiento') else None) for p in antes['deportista']]
        competiciones={co['id_competicion']:co for co in antes['competicion']}
        unidades={}
        for fp in antes['forma_parte']:unidades.setdefault(fp['id_unidad'],set()).add(fp['dni_deportista'])
        primeras={}
        for p in antes['participa_en']:
            f=date.fromisoformat(competiciones[p['id_competicion']]['fecha_inicio'])
            if f>hasta:continue
            for dni in unidades.get(p['id_unidad'],[]):primeras[dni]=min(primeras.get(dni,f),f)
        plan=normal(generar(personas,primeras,antes['registro_antropometrico'],hasta))
        contenido=gzip.compress(json.dumps(antes,sort_keys=True).encode())
        copia.write_bytes(contenido)
        manifiesto.write_text(json.dumps(dict(version=VERSION,hasta=hasta.isoformat(),sha256=hashlib.sha256(contenido).hexdigest(),tablas={t:huella(rs) for t,rs in antes.items()},plan=huella(plan)),indent=2))
        archivo_plan.write_text(json.dumps(plan,indent=2))
    meta=json.loads(manifiesto.read_text());contenido=copia.read_bytes();plan=json.loads(archivo_plan.read_text())
    assert meta['version']==VERSION and meta['hasta']==hasta.isoformat(),'El plan existente pertenece a otra versión o fecha.'
    assert hashlib.sha256(contenido).hexdigest()==meta['sha256'] and huella(plan)==meta['plan'],'La copia o el plan ha cambiado.'
    antes=json.loads(gzip.decompress(contenido))
    resumen=dict(deportistas_nuevos=len({r['dni_deportista'] for r in plan}),registros_nuevos=len(plan),mediciones_previas=len(antes['registro_antropometrico']),version=VERSION,hasta=hasta.isoformat())
    filas=decodificar(plan)
    if not aplicar:
        print(json.dumps(dict(resumen,aplicado=False),ensure_ascii=False));return
    if (carpeta/'aplicado.json').exists():
        print(json.dumps(dict(resumen,aplicado=True,ya_aplicado=True),ensure_ascii=False));return
    with engine.begin() as c:
        c.execute(text('LOCK TABLE public.registro_antropometrico IN SHARE ROW EXCLUSIVE MODE'))
        c.execute(text('SELECT dni FROM public.deportista ORDER BY dni FOR UPDATE')).all()
        assert snapshot(c)==antes,'La base cambió desde el plan; no se ha escrito ningún dato. Prepara otra copia.'
        # Lotes pequeños y parametrizados, sin miles de viajes individuales.
        for inicio in range(0,len(filas),500):
            lote=filas[inicio:inicio+500]
            c.execute(text('''INSERT INTO public.registro_antropometrico
                (dni_deportista,fecha,altura,peso,envergadura,porcentaje_graso,talla_camiseta,simulado)
                VALUES (:dni_deportista,:fecha,:altura,:peso,:envergadura,:porcentaje_graso,:talla_camiseta,TRUE)'''),lote)
        despues=snapshot(c)
        for tabla,rs in antes.items():
            if tabla!='registro_antropometrico':assert despues[tabla]==rs,('Se modificaron otros datos',tabla)
        nuevos=[r for r in despues['registro_antropometrico'] if r['id_registro'] not in {a['id_registro'] for a in antes['registro_antropometrico']}]
        assert sorted([{k:v for k,v in r.items() if k!='id_registro'} for r in nuevos],key=lambda r:(r['dni_deportista'],r['fecha']))==sorted(plan,key=lambda r:(r['dni_deportista'],r['fecha'])),'Las mediciones guardadas difieren del plan.'
        assert all(r in despues['registro_antropometrico'] for r in antes['registro_antropometrico']),'Cambió una medición previa.'
        identificadores=[r['id_registro'] for r in nuevos]
    informe=dict(resumen,aplicado=True,ids_creados=identificadores,resultados_preservados=len(antes['participa_en']))
    (carpeta/'aplicado.json').write_text(json.dumps(informe,indent=2))
    print(json.dumps({k:v for k,v in informe.items() if k!='ids_creados'},ensure_ascii=False))


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--aplicar',action='store_true')
    p.add_argument('--hasta',type=date.fromisoformat,default=date.today())
    p.add_argument('--salida',type=Path,default=RAIZ/'.local/antropometria_demo_v1')
    a=p.parse_args()
    if a.hasta>date.today():p.error('La fecha no puede ser futura.')
    motor=crear_engine('supabase')
    try:ejecutar(motor,a.salida,a.hasta,a.aplicar)
    finally:motor.dispose()
