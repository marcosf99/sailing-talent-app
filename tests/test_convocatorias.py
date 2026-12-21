from datetime import date
import unittest
from unittest.mock import patch
from sqlalchemy import event
from streamlit.testing.v1 import AppTest
from services import convocatorias as s
import test_importaciones as fixtures


FECHA=date(2026,11,1)


def evidencia(dni='D1',**cambios):
    return dict(dict(dni=dni,nombre='Ana',apellidos='Lago',fecha_nacimiento=date(2008,1,1),
        sexo='Femenino',club='Club A',federacion='Federación',clase='420',id_competicion=1,
        competicion='Copa',fecha_inicio=date(2026,5,1),nivel='Nacional',puesto=1,
        patron=1,tripulante=0,altura=None,peso=None,envergadura=None,fecha_medicion=None),**cambios)


class Propuestas(unittest.TestCase):
    def proponer(self,filas,**opciones):
        return s.proponer(filas,destino='470',fecha=FECHA,**opciones)['propuestas']

    def test_pesa_nivel_y_no_repite_resultado_de_unidades(self):
        filas=[evidencia(),evidencia(),evidencia('D2',id_competicion=2,nivel='Internacional',puesto=30)]
        resultado=self.proponer(filas)
        self.assertEqual([p['dni'] for p in resultado],['D2','D1'])
        self.assertEqual(resultado[1]['regatas'],1)
        self.assertEqual(resultado[1]['indice'],250)

    def test_nacimiento_y_sexo_ausentes_son_pendientes_no_cero(self):
        p=self.proponer([evidencia(fecha_nacimiento=None,sexo=None)],edad_min=14,edad_max=20)[0]
        self.assertEqual(p['estado'],'Por confirmar')
        self.assertIsNone(p['edad'])
        self.assertEqual(len(p['pendientes']),2)
        self.assertEqual(p['indice'],250)

    def test_separacion_por_procedencia_y_edad(self):
        filas=[evidencia(),evidencia('D2',clase='29er'),evidencia('D3',fecha_nacimiento=date(2004,1,1))]
        p=self.proponer(filas)
        self.assertEqual(len({(v['clase'],v['grupo_edad']) for v in p}),3)

    def test_roles_y_posible_adaptacion(self):
        filas=[evidencia(patron=0,tripulante=1)]
        self.assertEqual(self.proponer(filas),[])
        self.assertTrue(self.proponer(filas,exigir_rol=False)[0]['adaptacion'])

    def test_edad_sexo_y_futuro(self):
        self.assertEqual(self.proponer([evidencia()],edad_max=17),[])
        self.assertEqual(self.proponer([evidencia()],sexo='Masculino'),[])
        self.assertEqual(self.proponer([evidencia(fecha_inicio=date(2027,1,1))]),[])
        self.assertEqual(self.proponer([evidencia(fecha_nacimiento=date(2027,1,1))]),[])

    def test_medidas_no_condicionan_por_defecto(self):
        self.assertEqual(self.proponer([evidencia()])[0]['estado'],'Para observación')
        self.assertEqual(self.proponer([evidencia()],altura_min=160)[0]['estado'],'Por confirmar')
        self.assertEqual(self.proponer([evidencia(altura=155)],altura_min=160),[])

    def test_edad_simulada_no_se_mezcla_con_cohorte_verificada(self):
        ps=self.proponer([evidencia(),evidencia('D2',fecha_nacimiento_simulada=True)])
        self.assertNotEqual(ps[0]['grupo_edad'],ps[1]['grupo_edad'])
        self.assertEqual(sum(p['edad_simulada'] for p in ps),1)

    def test_rechaza_rangos_invalidos_y_tripulante_individual(self):
        for opciones in [dict(edad_min=20,edad_max=10),dict(altura_min=float('nan')),dict(peso_max=True)]:
            with self.assertRaises(ValueError):self.proponer([],**opciones)
        with self.assertRaises(ValueError):s.proponer([],destino='ILCA 6',fecha=FECHA,rol='Tripulante')


class Consulta(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE competicion SET id_clase=2 WHERE id_competicion=1")
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio) VALUES (1,2,'2026-01-01'),(2,2,'2026-02-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron'),('D2',1,'Tripulante'),('D1',2,'Patron')")
            c.exec_driver_sql("INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (1,1,8,12),(2,1,10,14)")
            c.exec_driver_sql("INSERT INTO registro_antropometrico(fecha,altura,dni_deportista) VALUES ('2026-01-01',165,'D1'),('2027-01-01',175,'D1')")

    def test_una_consulta_sin_duplicados_y_medicion_historica(self):
        consultas=[]
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:consultas.append(q))
        filas=s.cargar_evidencias(self.engine,['420'],date(2026,1,1),FECHA)
        self.assertEqual(len(consultas),1)
        self.assertEqual(len(filas),2)
        ana=next(p for p in filas if p['dni']=='D1')
        self.assertEqual(ana['puesto'],8)
        self.assertEqual(float(ana['altura']),165)
        self.assertEqual(ana['fecha_medicion'],date(2026,1,1))

    def test_fuentes_fechas_y_ambito(self):
        self.assertEqual(s.cargar_evidencias(self.engine,['Optimist'],date(2026,1,1),FECHA),[])
        self.assertEqual(s.cargar_evidencias(self.engine,['420'],date(2026,1,1),FECHA,club=2),[])
        self.assertTrue(s.contexto(self.engine,FECHA))


SCRIPT='''
from datetime import date
from app import candidatos
def lectura(clave,funcion,*args):return funcion(*args)
candidatos.mostrar('supabase',date(2026,11,1),'motor',lectura)
'''


class Interfaz(unittest.TestCase):
    def test_comparacion_existente_sigue_accesible(self):
        from app import datos
        with patch.object(s,'contexto',return_value=[]),patch.object(datos,'cargar_clases',return_value=[]),patch.object(datos,'cargar_candidatos',return_value=[]):
            at=AppTest.from_string(SCRIPT).run()
            at.radio(key='candidatos_vista').set_value('Comparar perfiles').run()
            self.assertEqual(len(at.exception),0)
            self.assertTrue(any(x.value=='Candidatos y comparación' for x in at.title))

    def test_resumen_genera_propuestas_y_separa_pendientes(self):
        with patch.object(s,'contexto',return_value=[dict(nombre='420',ultima=date(2026,5,1),regatas=1)]),patch.object(s,'cargar_evidencias',return_value=[evidencia(),evidencia('D2',fecha_nacimiento=None)]) as leer:
            at=AppTest.from_string(SCRIPT).run()
            at.selectbox(key='olimpica_destino').set_value('470').run()
            next(b for b in at.button if b.label=='Generar propuestas').click().run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual([t.label for t in at.tabs],['Para observación','Datos por confirmar'])
            self.assertTrue(any('Confirmar fecha' in x.value for x in at.warning))
            self.assertEqual(leer.call_args.args[2],date(1900,1,1))

    def test_nacra_sin_ruta_no_inventa_fuentes(self):
        with patch.object(s,'contexto',return_value=[dict(nombre='420',ultima=None,regatas=0)]),patch.object(s,'cargar_evidencias') as leer:
            at=AppTest.from_string(SCRIPT).run()
            at.selectbox(key='olimpica_destino').set_value('Nacra 17').run()
            self.assertEqual(len(at.exception),0)
            leer.assert_not_called()
            self.assertTrue(any('ruta de transición' in x.value for x in at.info))
