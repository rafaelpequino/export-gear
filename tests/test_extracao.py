import io
import os
import stat
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest.mock import Mock, patch
from concurrent.futures import Future

import export
from utils.extracao import extrair_todos_zips


def criar_zip(arquivos):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as arquivo:
        for nome, conteudo in arquivos.items():
            arquivo.writestr(nome, conteudo)
    return buffer.getvalue()


class ExtracaoTests(unittest.TestCase):
    def test_pede_confirmacao_antes_de_extrair(self):
        ordem = []
        navegador = Mock()
        navegador.current_window_handle = "gear"
        def processar(*args):
            ordem.append("processar")
            futuro = Future()
            futuro.set_result(os.path.join("destino", "456.zip"))
            args[6][futuro] = "123"

        with patch.object(export, "carregar_codigos", return_value={"123": ["456"]}), \
             patch.object(export, "_pedir_pasta_destino", return_value="destino"), \
             patch.object(export, "criar_navegador", return_value=navegador), \
             patch.object(export, "aguardar_confirmacao_manual"), \
             patch.object(export, "processar_codigo", side_effect=processar), \
             patch("builtins.input", side_effect=lambda *args: ordem.append("confirmar")), \
             patch.object(export, "extrair_todos_zips", side_effect=lambda caminhos: (
                 ordem.append(("extrair", caminhos)) or (0, [])
             )), redirect_stdout(io.StringIO()):
            export.main()

        self.assertEqual(ordem, ["processar", "confirmar", ("extrair", [os.path.join("destino", "456.zip")])])
        navegador.service.stop.assert_called_once()

    def test_extrai_apenas_zip_indicado_e_preserva_internos_e_outros(self):
        interno = criar_zip({"pasta/documento.txt": b"conteudo"})
        externo = criar_zip({"subpasta/interno.ZIP": interno, "outro.txt": b"outro"})
        with tempfile.TemporaryDirectory() as pasta:
            principal = os.path.join(pasta, "1240918_1240919.zip")
            with open(principal, "wb") as arquivo:
                arquivo.write(externo)
            os.mkdir(os.path.join(pasta, "existente"))
            outro = os.path.join(pasta, "existente", "mais.zip")
            with open(outro, "wb") as arquivo:
                arquivo.write(criar_zip({"arquivo.txt": b"mais"}))
            outro_na_raiz = os.path.join(pasta, "outro.zip")
            with open(outro_na_raiz, "wb") as arquivo:
                arquivo.write(criar_zip({"arquivo.txt": b"raiz"}))

            with redirect_stdout(io.StringIO()):
                quantidade, falhas = extrair_todos_zips([principal])

            self.assertEqual(quantidade, 1)
            self.assertEqual(falhas, [])
            caminho = os.path.join(pasta, "1240918_1240919", "subpasta", "interno.ZIP")
            with open(caminho, "rb") as arquivo:
                self.assertEqual(arquivo.read(), interno)
            self.assertFalse(os.path.exists(principal))
            self.assertTrue(os.path.isfile(outro))
            self.assertTrue(os.path.isfile(outro_na_raiz))

    def test_zip_corrompido_ou_pasta_existente_preserva_origem(self):
        with tempfile.TemporaryDirectory() as pasta:
            corrompido = os.path.join(pasta, "corrompido.zip")
            conflito = os.path.join(pasta, "conflito.zip")
            with open(corrompido, "wb") as arquivo:
                arquivo.write(b"nao e zip")
            with open(conflito, "wb") as arquivo:
                arquivo.write(criar_zip({"novo.txt": b"novo"}))
            os.mkdir(os.path.join(pasta, "conflito"))
            existente = os.path.join(pasta, "conflito", "existente.txt")
            with open(existente, "wb") as arquivo:
                arquivo.write(b"preservado")

            with redirect_stdout(io.StringIO()):
                quantidade, falhas = extrair_todos_zips([corrompido, conflito])

            self.assertEqual(quantidade, 0)
            self.assertEqual(len(falhas), 2)
            self.assertTrue(os.path.isfile(corrompido))
            self.assertTrue(os.path.isfile(conflito))
            self.assertFalse(os.path.exists(os.path.join(pasta, "corrompido")))
            with open(existente, "rb") as arquivo:
                self.assertEqual(arquivo.read(), b"preservado")

    def test_caminhos_inseguros_e_links_sao_rejeitados(self):
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with tempfile.TemporaryDirectory() as pasta:
            arquivo_zip = os.path.join(pasta, "inseguro.zip")
            with zipfile.ZipFile(arquivo_zip, "w") as arquivo:
                arquivo.writestr("../fora.txt", b"fora")
            arquivo_link = os.path.join(pasta, "link.zip")
            with zipfile.ZipFile(arquivo_link, "w") as arquivo:
                arquivo.writestr(link, "destino")

            with redirect_stdout(io.StringIO()):
                quantidade, falhas = extrair_todos_zips([arquivo_zip, arquivo_link])

            self.assertEqual(quantidade, 0)
            self.assertEqual(len(falhas), 2)
            self.assertTrue(os.path.isfile(arquivo_zip))
            self.assertTrue(os.path.isfile(arquivo_link))


if __name__ == "__main__":
    unittest.main()
