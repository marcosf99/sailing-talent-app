import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from services import referencias_clubes as s
from services.memoria_nombres import clave


class ReferenciasClubs(unittest.TestCase):
    def test_confirmacion_nueva_se_lee_sin_reiniciar_y_no_se_propaga(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta=Path(carpeta)/'excepciones.json'
            ruta.write_text('[]')
            registro=dict(huella_documento='documento',huella_nombre=hashlib.sha256(clave('Lago, Ana').encode()).hexdigest(),
                          club_en_fuente='Real',club_confirmado='Club confirmado')
            with patch.object(s,'RUTA_EXCEPCIONES',ruta):
                self.assertIsNone(s.club_confirmado('documento','Lago, Ana','Real'))
                anterior=ruta.stat().st_mtime_ns
                ruta.write_text(json.dumps([registro]))
                os.utime(ruta,ns=(anterior+1000000,anterior+1000000))
                self.assertEqual(s.club_confirmado('documento','Lago, Ana','Real'),'Club confirmado')
                self.assertIsNone(s.club_confirmado('otro documento','Lago, Ana','Real'))
                self.assertIsNone(s.club_confirmado('documento','Rey, Luis','Real'))
                self.assertIsNone(s.club_confirmado('documento','Lago, Ana','Otro texto'))
