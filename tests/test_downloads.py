import os
import tempfile
import threading
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

import export
from utils.downloads import aguardar_inicio_download, salvar_zip_com_nome


class DownloadTests(unittest.TestCase):
    def test_aguarda_30_segundos_entre_inicio_e_fechamento_da_aba(self):
        navegador = Mock()
        navegador.window_handles = ["gear"]
        eventos = []
        navegador.close.side_effect = lambda: eventos.append("fechar")
        executor = Mock()
        with tempfile.TemporaryDirectory() as pasta, ExitStack() as stack:
            stack.enter_context(redirect_stdout(StringIO()))
            for nome in (
                "buscar_codigo", "aguardar_resultado_codigo", "clicar_detalhes_resultado",
                "clicar_detalhes_modal", "clicar_acessar_pasta",
                "permitir_download_na_janela_atual",
            ):
                stack.enter_context(patch.object(export, nome))
            stack.enter_context(patch.object(export.time, "sleep", side_effect=lambda segundos: eventos.append(segundos)))
            stack.enter_context(patch.object(export, "_aguardar_nova_janela", return_value="sharepoint"))
            stack.enter_context(patch.object(export, "clicar_baixar", return_value=True))
            stack.enter_context(patch.object(export, "clicar_voltar", return_value=True))
            stack.enter_context(patch.object(
                export, "aguardar_inicio_download",
                side_effect=lambda *args: eventos.append("iniciado") or "arquivo.zip.crdownload",
            ))
            export.processar_codigo(navegador, "123", ["456"], pasta, "gear",
                                    executor, {}, threading.Event(), threading.Event())
        self.assertLess(eventos.index("iniciado"), eventos.index(30))
        self.assertLess(eventos.index(30), eventos.index("fechar"))

    def test_inicio_download_aguarda_ate_dois_minutos(self):
        tempo = [0.0]

        def esperar(segundos):
            tempo[0] += segundos

        def listar(_pasta):
            if tempo[0] >= 119.5:
                return {"arquivo.zip.crdownload"}
            return set()

        with patch("utils.downloads.time.monotonic", side_effect=lambda: tempo[0]), \
             patch("utils.downloads.time.sleep", side_effect=esperar), \
             patch("utils.downloads.listar_arquivos", side_effect=listar):
            self.assertEqual(
                aguardar_inicio_download("pasta", set()), "arquivo.zip.crdownload"
            )
        self.assertEqual(tempo[0], 119.5)

        tempo[0] = 0.0
        with patch("utils.downloads.time.monotonic", side_effect=lambda: tempo[0]), \
             patch("utils.downloads.time.sleep", side_effect=esperar), \
             patch("utils.downloads.listar_arquivos", return_value=set()):
            self.assertIsNone(aguardar_inicio_download("pasta", set()))
        self.assertEqual(tempo[0], 120.0)

    def test_tres_cliques_antes_da_acao_manual(self):
        navegador = Mock()
        navegador.window_handles = ["gear"]
        executor = Mock()
        downloads = {}
        with tempfile.TemporaryDirectory() as pasta, ExitStack() as stack:
            stack.enter_context(redirect_stdout(StringIO()))
            for nome in (
                "buscar_codigo", "aguardar_resultado_codigo", "clicar_detalhes_resultado",
                "clicar_detalhes_modal", "clicar_acessar_pasta",
                "permitir_download_na_janela_atual",
            ):
                stack.enter_context(patch.object(export, nome))
            stack.enter_context(patch.object(export.time, "sleep"))
            stack.enter_context(patch.object(export, "_aguardar_nova_janela", return_value="sharepoint"))
            clicar = stack.enter_context(patch.object(export, "clicar_baixar", return_value=True))
            stack.enter_context(patch.object(export, "clicar_voltar", return_value=True))
            esperar = stack.enter_context(patch.object(
                export, "aguardar_inicio_download",
                side_effect=[None, None, None, None, "arquivo.zip.crdownload"],
            ))
            manual = stack.enter_context(patch.object(export, "aguardar_confirmacao_manual"))
            export.processar_codigo(navegador, "123", ["456"], pasta, "gear",
                                    executor, downloads, threading.Event(), threading.Event())
            self.assertEqual(esperar.call_count, 5)
            self.assertEqual(clicar.call_count, 3)
            self.assertEqual(manual.call_count, 2)
            executor.submit.assert_called_once()
            self.assertIsNotNone(executor.submit.call_args.kwargs["confirmar_downloads"])
            navegador.close.assert_called_once()

    def test_inicio_no_segundo_clique_sem_intervencao_manual(self):
        navegador = Mock()
        navegador.window_handles = ["gear"]
        executor = Mock()
        confirmacao = threading.Event()
        with tempfile.TemporaryDirectory() as pasta, ExitStack() as stack:
            stack.enter_context(redirect_stdout(StringIO()))
            for nome in (
                "buscar_codigo", "aguardar_resultado_codigo", "clicar_detalhes_resultado",
                "clicar_detalhes_modal", "clicar_acessar_pasta",
                "permitir_download_na_janela_atual",
            ):
                stack.enter_context(patch.object(export, nome))
            stack.enter_context(patch.object(export.time, "sleep"))
            stack.enter_context(patch.object(export, "_aguardar_nova_janela", return_value="sharepoint"))
            clicar = stack.enter_context(patch.object(export, "clicar_baixar", return_value=True))
            stack.enter_context(patch.object(export, "clicar_voltar", return_value=True))
            stack.enter_context(patch.object(
                export, "aguardar_inicio_download",
                side_effect=[None, "arquivo.zip.crdownload"],
            ))
            manual = stack.enter_context(patch.object(export, "aguardar_confirmacao_manual"))
            export.processar_codigo(navegador, "123", ["456"], pasta, "gear",
                                    executor, {}, threading.Event(), confirmacao)
            self.assertEqual(clicar.call_count, 2)
            manual.assert_not_called()
            self.assertIs(executor.submit.call_args.kwargs["confirmar_downloads"], confirmacao)

    def test_downloads_duplicados_so_sao_removidos_apos_confirmacao(self):
        with tempfile.TemporaryDirectory() as pasta:
            temporaria = os.path.join(pasta, "temporaria")
            os.mkdir(temporaria)
            for nome in ("original.zip", "original (1).zip"):
                with zipfile.ZipFile(os.path.join(temporaria, nome), "w") as arquivo:
                    arquivo.writestr("pasta/arquivo.txt", b"conteudo")
            destino = os.path.join(pasta, "456.zip")
            confirmacao = threading.Event()
            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(salvar_zip_com_nome, temporaria, destino,
                                         confirmar_downloads=confirmacao)
                self.assertFalse(futuro.done())
                confirmacao.set()
                self.assertEqual(futuro.result(timeout=3), destino)
            self.assertFalse(os.path.exists(temporaria))
            with zipfile.ZipFile(destino) as arquivo:
                self.assertEqual(arquivo.read("pasta/arquivo.txt"), b"conteudo")

    def test_downloads_diferentes_sao_preservados(self):
        with tempfile.TemporaryDirectory() as pasta:
            temporaria = os.path.join(pasta, "temporaria")
            os.mkdir(temporaria)
            for nome, conteudo in (("um.zip", b"um"), ("dois.zip", b"dois")):
                with zipfile.ZipFile(os.path.join(temporaria, nome), "w") as arquivo:
                    arquivo.writestr("arquivo.txt", conteudo)
            destino = os.path.join(pasta, "456.zip")
            with self.assertRaises(RuntimeError):
                salvar_zip_com_nome(temporaria, destino, timeout=1)
            self.assertFalse(os.path.exists(destino))
            self.assertEqual(set(os.listdir(temporaria)), {"um.zip", "dois.zip"})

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
