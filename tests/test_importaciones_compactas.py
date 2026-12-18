import copy
import unittest
from datetime import date
from sqlalchemy import event,text
from services import importaciones as base, revision_participantes as revision, resultados_importados as resultados
from database import formato_importaciones as formato
import test_importaciones as fixtures


class ImportacionesCompactas(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:(q.replace(' FOR UPDATE',''),p),retval=True)

    def test_contextos_se_guardan_una_vez_y_la_api_recupera_cada_fila_exacta(self):
        comunes={'columnas':{'c0':'Pos','c1':'Crew'},'cabecera_original':'Campeonato femenino'}
        filas=[dict(self.db.filas[0],numero_fila=i,datos_originales={**comunes,'celdas':{'c0':str(i),'c1':'Nombre '+str(i)}}) for i in range(1,4)]
        filas[2]['datos_originales']['cabecera_original']='Segunda sección'
        antes=copy.deepcopy(filas)
        ident=self.db.crear(filas=filas)
        self.assertEqual(filas,antes)
        borrador=base.obtener_borrador(self.engine,ident)
        self.assertEqual([f['datos_originales'] for f in borrador['filas']],[f['datos_originales'] for f in antes])
        with self.engine.connect() as c:
            estructura=formato.objeto(c.execute(text('SELECT estructura_fuente FROM documento_clasificacion')).scalar_one())
            originales=[formato.objeto(r[0]) for r in c.execute(text('SELECT datos_originales FROM fila_clasificacion'))]
        self.assertEqual(len(estructura['contextos']),2)
        self.assertTrue(all('columnas' not in f and 'cabecera_original' not in f for f in originales))
        self.assertEqual(originales[0]['_contexto_fuente'],originales[1]['_contexto_fuente'])

    def test_sugerencias_son_efimeras_y_cambio_de_identidad_conserva_decisiones(self):
        ident=self.db.crear();p=self.db.participante(ident)
        base.proponer_coincidencias(self.engine,p,[dict(dni_deportista='D1',indice_similitud='.9'),dict(dni_deportista='D2',indice_similitud='.7')])
        self.assertEqual(base.obtener_borrador(self.engine,ident)['coincidencias'],[])
        base.vincular_participante(self.engine,p,'D1')
        base.vincular_participante(self.engine,p,'D2',documento_anterior='D1')
        decisiones=base.obtener_borrador(self.engine,ident)['coincidencias']
        self.assertEqual({d['dni_deportista']:d['estado_revision'] for d in decisiones},{'D1':'rechazada','D2':'aceptada'})
        self.assertTrue(all(d['revisado_en'] is not None and d['indice_similitud'] is None for d in decisiones))

    def test_estado_y_criterio_se_recalculan_sin_columnas_persistentes(self):
        ident=self.db.crear()
        before=base.obtener_borrador(self.engine,ident)
        self.assertTrue(before['filas'][0]['cumple_criterio'])
        p=before['participantes'][0]
        revision.guardar_revision(self.engine,p['id_participante_importado'],'vincular',{},revision.version_participante(p),dni_existente='D1')
        self.assertEqual(base.obtener_borrador(self.engine,ident)['filas'][0]['estado'],'lista')
        with self.engine.begin() as c:
            self.assertEqual(c.execute(text('SELECT estado FROM fila_clasificacion')).scalar_one(),'pendiente')
            c.execute(text("UPDATE fila_clasificacion SET numero_vela_original='FRA 123'"))
        self.assertFalse(base.obtener_borrador(self.engine,ident)['filas'][0]['cumple_criterio'])

    def test_sexo_sigue_usando_el_contexto_compartido_al_incorporar(self):
        ident=self.db.crear(filas=[dict(self.db.filas[0],datos_originales={'cabecera_original':'Women Championship','columnas':{'c0':'Pos'}})])
        b=base.obtener_borrador(self.engine,ident);p=b['participantes'][0]
        revision.guardar_revision(self.engine,p['id_participante_importado'],'vincular',{},revision.version_participante(p),dni_existente='D1')
        b=base.obtener_borrador(self.engine,ident)
        resultados.incorporar(self.engine,ident,[b['filas'][0]['id_fila']],dict(nombre='Regata',fecha_inicio=date(2026,10,1),fecha_fin=date(2026,10,2),localidad=None,tipo_clasificacion='definitiva'),resultados.version_resultados(b))
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text("SELECT sexo FROM deportista WHERE dni='D1'")).scalar_one(),'Femenino')

    def test_contexto_ausente_no_se_sustituye_por_datos_inventados(self):
        with self.assertRaises(ValueError):formato.expandir({'_contexto_fuente':'inexistente'},{})

    def test_reconstruccion_respeta_el_corte_guardado_en_el_documento(self):
        ident=self.db.crear(filas=[dict(self.db.filas[0],posicion_general=60)])
        with self.engine.begin() as c:
            from sqlalchemy import JSON,bindparam
            c.execute(text('UPDATE documento_clasificacion SET criterio_inclusion=:criterio').bindparams(bindparam('criterio',type_=JSON())),
                      {'criterio':dict(base.criterio_inclusion('Nacional'),posicion_maxima=50)})
        self.assertFalse(base.obtener_borrador(self.engine,ident)['filas'][0]['cumple_criterio'])
