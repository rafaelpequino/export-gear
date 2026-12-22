import json
import os
import tempfile
import unittest
from unittest.mock import patch

import export


class ConfigTests(unittest.TestCase):
    def test_carrega_objeto_json_de_codigos(self):
        codigos_esperados = {"123": ["456", "789"]}
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "codigos.json")
            with open(caminho, "w", encoding="utf-8") as arquivo:
                json.dump(codigos_esperados, arquivo)

            with patch.object(export, "CAMINHO_CODIGOS", caminho):
                self.assertEqual(export.carregar_codigos(), codigos_esperados)

    def test_rejeita_json_que_nao_seja_objeto(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "codigos.json")
            with open(caminho, "w", encoding="utf-8") as arquivo:
                json.dump(["123"], arquivo)

            with patch.object(export, "CAMINHO_CODIGOS", caminho):
                with self.assertRaisesRegex(ValueError, "objeto JSON"):
                    export.carregar_codigos()


if __name__ == "__main__":
    unittest.main()
