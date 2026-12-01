from pathlib import Path
import tempfile
import unittest
from tools.auditar_clasificaciones import nivel_carpeta,auditar_archivo
from test_extraccion_clasificaciones import crear_pdf,FILA


class AuditoriaCarpeta(unittest.TestCase):
    def test_nivel_sin_suponer_nacional_por_defecto(self):
        self.assertIsNone(nivel_carpeta('/420/Temporada 22:23/evento.pdf'))
        self.assertEqual(nivel_carpeta('/420/Autonómicas/evento.pdf'),'Autonomico')
        self.assertEqual(nivel_carpeta('/420/Internacionales/evento.pdf'),'Internacional')

    def test_informe_no_contiene_datos_personales(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz=Path(directorio);p=raiz/'Optimist'/'Nacionales'/'regata.pdf'
            p.parent.mkdir(parents=True);p.write_bytes(crear_pdf([[FILA]]))
            resultado=auditar_archivo(p,raiz)
        self.assertEqual(resultado['seleccionadas'],1)
        self.assertFalse(resultado['requiere_revision'])
        self.assertNotIn('Ana',str(resultado))
        self.assertEqual(resultado['filas'],1)


if __name__=='__main__':unittest.main()
