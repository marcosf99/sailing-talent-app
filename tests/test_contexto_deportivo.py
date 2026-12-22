from datetime import date
import unittest
from services.contexto_deportivo import ALTURAS_TRIPULANTES,perfil_altura,contexto_clase,datos_por_completar


class ContextoDeportivo(unittest.TestCase):
    def test_tabla_solo_tripulantes_y_limites_estrictos(self):
        esperado={('49er','Masculino'):(178,182,186),('49erFX','Femenino'):(170,174,178),
            ('470','Masculino'):(177,181,184),('470','Femenino'):(174,177,180),
            ('Nacra 17','Masculino'):(176,180,185),('Nacra 17','Femenino'):(174,177,180)}
        self.assertEqual(ALTURAS_TRIPULANTES,esperado)
        for (clase,sexo),(minima,recomendada,suma) in esperado.items():
            for altura,nivel in [(minima-.1,0),(minima,1),(recomendada,1),(recomendada+.1,2),(suma,2),(suma+.1,3),(210,3)]:
                with self.subTest(clase=clase,sexo=sexo,altura=altura):
                    self.assertEqual(perfil_altura(clase,sexo,altura)['nivel_altura'],nivel)

    def test_ausencia_de_datos_no_es_cero(self):
        for sexo,altura in [(None,190),('Masculino',None)]:
            self.assertIsNone(perfil_altura('49er',sexo,altura)['nivel_altura'])
        for altura in [True,0,-1,float('inf'),float('nan')]:
            with self.assertRaises(ValueError):perfil_altura('49er','Masculino',altura)

    def test_limites_de_clase_y_categoria_independientes(self):
        c=contexto_clase('Optimist',date(2022,1,1),date(2024,1,1),date(2026,1,1),date(2011,7,1),sub=19)
        self.assertEqual(c['limite_clase']['fin'],date(2026,12,31))
        self.assertEqual(c['limite_clase']['temporadas'],1)
        self.assertEqual(c['limite_categoria']['fin'],date(2029,12,31))
        self.assertEqual(c['limite_categoria']['temporadas'],4)
        self.assertAlmostEqual(c['anios_registrados'],4,places=2)

    def test_420_sin_cierre_obligatorio_y_simulacion_visible(self):
        c=contexto_clase('420',None,None,date(2026,1,1),date(2008,1,1),True,19)
        self.assertIsNone(c['limite_clase'])
        self.assertTrue(c['limite_categoria']['simulado'])
        self.assertTrue(c['nacimiento_pendiente'])
        self.assertIsNone(c['anios_registrados'])

    def test_final_de_categoria_por_ano_natural_y_nacimiento_ausente(self):
        for fecha,finalizada in [(date(2026,12,31),False),(date(2027,1,1),True)]:
            c=contexto_clase('ILCA 4',None,None,fecha,date(2009,6,1),sub=18)
            self.assertEqual(c['limite_clase']['fin'],date(2026,12,31))
            self.assertEqual(c['limite_categoria']['finalizada'],finalizada)
        c=contexto_clase('Optimist',None,None,date(2026,1,1),sub=19)
        self.assertIsNone(c['limite_clase']);self.assertIsNone(c['limite_categoria'])

    def test_datos_prioritarios(self):
        self.assertEqual(len(datos_por_completar({})),3)
        self.assertIn('Verificar nacimiento simulado',datos_por_completar(dict(fecha_nacimiento=date(2008,1,1),fecha_nacimiento_simulada=True)))
        self.assertEqual(datos_por_completar(dict(fecha_nacimiento=date(2008,1,1),fecha_ultima_medicion=date(2026,1,1),altura=180,fecha_ultimo_informe=date(2026,2,1))),[])
