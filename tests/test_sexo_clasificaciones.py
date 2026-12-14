"""Solo evidencias publicadas, sin deducciones a partir de datos personales."""
import unittest

from services.sexo_clasificaciones import evidencias_fila


class SexoFuente(unittest.TestCase):
    def leer(self, categoria=None, n=1, **original):
        return evidencias_fila(dict(categoria_original=categoria, datos_originales=original), n)

    def test_codigos_explicitos_y_columnas_de_sexo(self):
        for cat in ('u16M', 'Sub19m', 'S18M', 'AbsM'):
            self.assertEqual(self.leer(cat), {'Masculino'})
        for cat in ('u18W', 'Sub17f', 'S13F', 'Women', 'SrW'):
            self.assertEqual(self.leer(cat), {'Femenino'})
        self.assertEqual(self.leer(columnas={'c5':'Sexo'}, celdas={'c5':'F'}), {'Femenino'})
        self.assertEqual(self.leer(sexo='Masculino'), {'Masculino'})

    def test_no_deduce_por_nombre_clase_edad_ni_categoria_mixta(self):
        for cat in (None, 'u19', 'u19MX', 'S16FM', 'MIXED', 'Open', 'YB'):
            self.assertEqual(self.leer(cat, nombre='Ana', clase='ILCA 7'), set())
        self.assertEqual(self.leer(cabecera_original='Men and Women World Championship'), set())

    def test_dobles_femeninos_y_masculinos_mixtos(self):
        self.assertEqual(self.leer('u19W', n=2), {'Femenino'})
        self.assertEqual(self.leer(n=2, cabecera_original='420 Women Championship'), {'Femenino'})
        self.assertEqual(self.leer('u19M', n=2), set())
        self.assertEqual(self.leer(n=2, cabecera_original='420 Masculino/Mixto'), set())
        self.assertEqual(self.leer(n=2, columnas={'c1':'Sexo'}, celdas={'c1':'M'}), set())

    def test_seccion_prevalece_sobre_titulo_de_otra_tabla(self):
        self.assertEqual(self.leer(seccion_original='Youth Women', cabecera_original='ILCA Youth Men'), {'Femenino'})
        self.assertEqual(self.leer(seccion_original='Mixed', cabecera_original='Women'), set())
        self.assertEqual(self.leer(seccion_original='General', cabecera_original='ILCA Men'), {'Masculino'})

    def test_contradiccion_no_se_resuelve_por_prioridad(self):
        self.assertEqual(self.leer('u16M', sexo='Femenino'), {'Masculino','Femenino'})
        self.assertEqual(self.leer('u16W', seccion_original='Youth Men'), {'Masculino','Femenino'})
