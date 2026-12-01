"""Traslada copias locales a Storage. Sin --aplicar solo comprueba los archivos."""
import argparse
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from services import documentos_importacion as documentos
from services.almacenamiento_supabase import AlmacenSupabase
from services.deportistas import ValidacionError, ConflictoError


def migrar(engine, *, aplicar=False, carpeta=None):
    """Actualizar cada referencia solo después de confirmar su copia remota."""
    with engine.connect() as c:
        filas = list(c.execute(text('''SELECT id_importacion,referencia_documento,huella_documento
            FROM public.importacion_clasificacion WHERE tipo_fuente='pdf'
            ORDER BY id_importacion''')).mappings())
    almacen = AlmacenSupabase() if aplicar else None
    salida = dict(comprobados=0,actualizados=0,remotos=0,incidencias=[])
    subidos = {}
    for f in filas:
        if f['referencia_documento'].startswith('supabase-storage://'):
            salida['remotos'] += 1
            continue
        try:
            contenido = documentos.leer_fuente(f['referencia_documento'], f['huella_documento'], carpeta)
            salida['comprobados'] += 1
            if not aplicar:continue
            if f['huella_documento'] not in subidos:
                subidos[f['huella_documento']] = almacen.guardar(contenido)
            referencia = subidos[f['huella_documento']]
            with engine.begin() as c:
                resultado = c.execute(text('''UPDATE public.importacion_clasificacion
                    SET referencia_documento=:remota WHERE id_importacion=:id
                    AND referencia_documento=:anterior AND huella_documento=:huella'''),
                    dict(remota=referencia,id=f['id_importacion'],anterior=f['referencia_documento'],huella=f['huella_documento']))
                if resultado.rowcount != 1:
                    raise ConflictoError('La referencia cambió durante el traslado. Revisa el borrador antes de reintentar.')
            salida['actualizados'] += 1
        except (ValidacionError,ConflictoError) as error:
            motivo = str(error)
        except documentos.ErrorAlmacenamiento as error:
            motivo = str(error)
        except OSError:
            motivo = 'No se pudo leer el PDF local. Conserva la copia original antes de desplegar.'
        except SQLAlchemyError:
            motivo = 'No se pudo actualizar la referencia en la base. El PDF local se conserva y el traslado puede reintentarse.'
        else:
            continue
        salida['incidencias'].append(dict(id_importacion=f['id_importacion'],motivo=motivo))
    return salida


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db-provider',choices=['supabase','cloudsql'],required=True)
    parser.add_argument('--carpeta',type=Path,help='Carpeta de PDF locales; por defecto .local/importaciones.')
    parser.add_argument('--aplicar',action='store_true',help='Subir copias y actualizar sus referencias. Conserva los originales.')
    args = parser.parse_args()
    from database.database import crear_engine
    motor = None
    try:
        motor = crear_engine(args.db_provider)
        salida = migrar(motor,aplicar=args.aplicar,carpeta=args.carpeta)
    except (ValidacionError, documentos.ErrorAlmacenamiento) as error:
        parser.exit(1,str(error)+'\n')
    except (SQLAlchemyError,KeyError,OSError):
        parser.exit(1,'No se pudo comprobar el traslado. Revisa la conexión y la configuración.\n')
    finally:
        if motor is not None:motor.dispose()
    print(('Traslado' if args.aplicar else 'Comprobación sin cambios')+f": {salida['comprobados']} PDF comprobados; {salida['actualizados']} referencias actualizadas; {salida['remotos']} ya remotas.")
    for i in salida['incidencias']:print(f"Importación {i['id_importacion']}: {i['motivo']}")
    return 1 if salida['incidencias'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
