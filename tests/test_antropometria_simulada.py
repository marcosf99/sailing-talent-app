from datetime import date
import unittest
from services.antropometria_simulada import generar
from services.antropometria import validar
from services import convocatorias
from test_convocatorias import evidencia,FECHA
import test_antropometria as base

HASTA=date(2026,12,22)
PERSONAS=[dict(dni='D1',sexo='Masculino',fecha_nacimiento=date(2008,1,1)),dict(dni='D2',sexo='Femenino',fecha_nacimiento=date(2009,1,1))]


class Simulacion(unittest.TestCase):
    def test_historial_reproducible_positivo_monotono_y_marcado(self):
        rs=generar(PERSONAS,{'D1':date(2022,1,1),'D2':date(2022,1,1)},[],HASTA)
        self.assertEqual(len(rs),10)
        self.assertEqual(rs,generar(list(reversed(PERSONAS)),{'D2':date(2022,1,1),'D1':date(2022,1,1)},[],HASTA))
        for r in rs:validar(r);self.assertTrue(r['simulado']);self.assertLessEqual(r['fecha'],HASTA)
        alturas=[r['altura'] for r in rs if r['dni_deportista']=='D1']
        self.assertEqual(alturas,sorted(alturas))
        self.assertEqual(rs[-1]['fecha'],HASTA)

    def test_no_toca_personas_con_registros_ni_duplica_simulacion(self):
        self.assertEqual({r['dni_deportista'] for r in generar(PERSONAS,{},[dict(dni_deportista='D1',simulado=False)],HASTA)},{'D2'})
        plan=generar(PERSONAS,{},[],HASTA)
        self.assertEqual(generar(PERSONAS,{},plan,HASTA),[])

    def test_periodo_corto_no_duplica_dias_y_nacimiento_futuro_no_se_simula(self):
        r=generar([PERSONAS[0]],{'D1':HASTA},[],HASTA)
        self.assertEqual(len(r),1)
        self.assertEqual(generar([dict(PERSONAS[0],fecha_nacimiento=date(2027,1,1))],{},[],HASTA),[])

    def test_resultados_nombre_y_club_no_condicionan_las_medidas(self):
        p=PERSONAS[0]
        self.assertEqual(generar([p],{},[],HASTA),generar([dict(p,nombre='Otro',club='Otro',puesto=1)],{},[],HASTA))

    def test_propuesta_con_altura_simulada_permanece_por_confirmar(self):
        p=convocatorias.proponer([evidencia(altura=180,tripulante=1,medicion_simulada=True)],destino='470',fecha=FECHA,rol='Tripulante')['propuestas'][0]
        self.assertEqual(p['estado'],'Por confirmar')
        self.assertIn('Verificar antropometría simulada',p['pendientes'])


class RegistroReal(unittest.TestCase):
    setUp=base.PruebasAntropometria.setUp
    filas=base.PruebasAntropometria.filas
    def test_guardar_valores_reales_identicos_a_simulados_no_los_confunde(self):
        from sqlalchemy import text
        from services import antropometria
        with self.engine.begin() as c:
            c.execute(text('''INSERT INTO registro_antropometrico(fecha,altura,peso,envergadura,porcentaje_graso,dni_deportista,simulado)
                VALUES ('2026-10-15',148,39,151,18,'DEMO001',TRUE)'''))
        identificador=antropometria.crear_registro(self.engine,self.campos)
        self.assertEqual(len(self.filas()),2)
        real=next(r for r in self.filas() if r['id_registro']==identificador)
        self.assertFalse(real['simulado'])
