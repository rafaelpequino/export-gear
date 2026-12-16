import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from utils.downloads import salvar_zip_com_nome


class DownloadTests(unittest.TestCase):
    def test_downloads_em_paralelo_sao_renomeados_independentemente(self):
        with tempfile.TemporaryDirectory() as pasta:
            primeira = os.path.join(pasta, "primeira")
            segunda = os.path.join(pasta, "segunda")
            os.mkdir(primeira)
            os.mkdir(segunda)
            parcial1 = os.path.join(primeira, "original.zip.crdownload")
            parcial2 = os.path.join(segunda, "original.zip.crdownload")
            for caminho, conteudo in ((parcial1, b"primeira"), (parcial2, b"segunda")):
                with open(caminho, "wb") as arquivo:
                    arquivo.write(conteudo)

            destino1 = os.path.join(pasta, "1240918_1240919.zip")
            destino2 = os.path.join(pasta, "1863198.zip")
            with ThreadPoolExecutor(max_workers=2) as executor:
                futuro1 = executor.submit(salvar_zip_com_nome, primeira, destino1, 5)
                futuro2 = executor.submit(salvar_zip_com_nome, segunda, destino2, 5)
                os.rename(parcial1, os.path.join(primeira, "original.zip"))
                self.assertEqual(futuro1.result(timeout=3), destino1)
                self.assertFalse(futuro2.done())
                os.rename(parcial2, os.path.join(segunda, "original.zip"))
                self.assertEqual(futuro2.result(timeout=3), destino2)

            with open(destino1, "rb") as arquivo:
                self.assertEqual(arquivo.read(), b"primeira")
            with open(destino2, "rb") as arquivo:
                self.assertEqual(arquivo.read(), b"segunda")

    def test_destino_existente_nao_e_sobrescrito(self):
        with tempfile.TemporaryDirectory() as pasta:
            temporaria = os.path.join(pasta, "temporaria")
            os.mkdir(temporaria)
            origem = os.path.join(temporaria, "original.zip")
            destino = os.path.join(pasta, "1240918.zip")
            with open(origem, "wb") as arquivo:
                arquivo.write(b"novo")
            with open(destino, "wb") as arquivo:
                arquivo.write(b"existente")

            with self.assertRaises(FileExistsError):
                salvar_zip_com_nome(temporaria, destino, timeout=1)
            with open(destino, "rb") as arquivo:
                self.assertEqual(arquivo.read(), b"existente")
            self.assertTrue(os.path.exists(origem))

    def test_interrupcao_preserva_download_temporario(self):
        with tempfile.TemporaryDirectory() as pasta:
            parcial = os.path.join(pasta, "original.zip.crdownload")
            with open(parcial, "wb") as arquivo:
                arquivo.write(b"parcial")
            cancelar = threading.Event()
            cancelar.set()
            with self.assertRaises(InterruptedError):
                salvar_zip_com_nome(
                    pasta, os.path.join(pasta, "123.zip"), cancelar=cancelar
                )
            self.assertTrue(os.path.exists(parcial))


if __name__ == "__main__":
    unittest.main()
