"""Automação de download de arquivos do GEAR (Power Apps) via SharePoint.

Fluxo (ver README.md para detalhes de cada passo):
  1. Abre o link do GEAR.
  2. Pausa e pede para o usuário logar/navegar manualmente até a tela de busca de
     Solicitações (onde existe o campo "Pesquisar Solicitação/Descrição").
  3. Para cada código em codigos.json: pesquisa o código, abre "Detalhes" (linha),
     abre "Detalhes" (modal), clica em "Acessar Pasta", troca para a aba do
     SharePoint que abre, clica em "Baixar" (baixa a pasta inteira como .zip
     automaticamente na pasta escolhida pelo usuário), fecha a aba do
     SharePoint e volta para a tela de busca no GEAR.
"""
import json
import os
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
)

from utils.browser import criar_navegador, permitir_download_na_janela_atual
from utils.downloads import listar_arquivos, aguardar_inicio_download, salvar_zip_com_nome
from utils.extracao import extrair_todos_zips
from utils.gear import (
    aguardar_confirmacao_manual,
    buscar_codigo,
    aguardar_resultado_codigo,
    clicar_detalhes_resultado,
    clicar_detalhes_modal,
    clicar_acessar_pasta,
    clicar_voltar,
)
from utils.sharepoint import clicar_baixar

GEAR_URL = (
    "https://apps.powerapps.com/play/e/default-5f9d74c8-ec92-4488-a2c7-bdce634262fa/"
    "a/440044fb-a37f-45dc-90ee-31ddd0a1c5ab?tenantId=5f9d74c8-ec92-4488-a2c7-bdce634262fa"
    "&hint=187350fd-a12b-49cd-ad64-ef3466f47295&sourcetime=1780279141437&source=portal&hidenavbar=true"
)

CAMINHO_CODIGOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "codigos.json")


def carregar_codigos() -> dict:
    try:
        with open(CAMINHO_CODIGOS, encoding="utf-8") as arquivo:
            codigos = json.load(arquivo)
    except FileNotFoundError as e:
        raise FileNotFoundError(
            f"Arquivo de configuração não encontrado: {CAMINHO_CODIGOS}. "
            "Copie codigos.example.json para codigos.json e preencha os códigos."
        ) from e

    if not isinstance(codigos, dict):
        raise ValueError("O arquivo codigos.json deve conter um objeto JSON.")
    return codigos


def _pedir_pasta_destino() -> str:
    while True:
        caminho = input(
            "\nCole o caminho completo da pasta onde os arquivos devem ser salvos: "
        ).strip().strip('"')
        if not caminho:
            print("Caminho vazio, tente novamente.")
            continue
        try:
            os.makedirs(caminho, exist_ok=True)
        except OSError as e:
            print(f"Não foi possível usar esse caminho ({e}). Tente novamente.")
            continue
        return os.path.abspath(caminho)


def _aguardar_nova_janela(navegador, janelas_antes, timeout=20):
    fim = time.time() + timeout
    while time.time() < fim:
        novas = set(navegador.window_handles) - janelas_antes
        if novas:
            return next(iter(novas))
        time.sleep(0.5)
    return None


def _fechar_janelas_extras(navegador, aba_gear):
    """Fecha qualquer aba além da aba original do GEAR (usado na recuperação de erros)."""
    try:
        for handle in list(navegador.window_handles):
            if handle != aba_gear:
                navegador.switch_to.window(handle)
                navegador.close()
        navegador.switch_to.window(aba_gear)
    except Exception:
        pass


def processar_codigo(navegador, codigo: str, imobilizados: list, pasta_destino: str,
                     aba_gear: str, executor, downloads, cancelar, confirmar_downloads):
    print(f"\n{'=' * 70}\nProcessando código: {codigo}\n{'=' * 70}")

    nome_zip = "_".join(imobilizados) + ".zip"
    destino = os.path.join(pasta_destino, nome_zip)
    if os.path.exists(destino):
        raise FileExistsError(f"Arquivo já existe e não será sobrescrito: {destino}")

    print("  [→] Pesquisando código...")
    buscar_codigo(navegador, codigo)

    print("  [→] Aguardando carregamento do resultado...")
    aguardar_resultado_codigo(navegador, codigo)

    print("  [→] Abrindo 'Detalhes' do resultado...")
    clicar_detalhes_resultado(navegador)
    time.sleep(1.5)

    print("  [→] Abrindo 'Detalhes' (modal da linha do tempo)...")
    try:
        clicar_detalhes_modal(navegador)
    except TimeoutException as e:
        print(f"  [!] Não consegui clicar no botão 'Detalhes' do modal: {e}")
        aguardar_confirmacao_manual(
            "O modal da linha do tempo está aberto, mas o botão 'Detalhes' não foi clicado.\n"
            "Clique manualmente no botão 'Detalhes' no rodapé do modal."
        )
    time.sleep(2)

    print("  [→] Clicando em 'Acessar Pasta'...")
    janelas_antes = set(navegador.window_handles)
    clicar_acessar_pasta(navegador)

    print("  [→] Aguardando abertura da aba do SharePoint...")
    nova_janela = _aguardar_nova_janela(navegador, janelas_antes)
    if nova_janela is None:
        aguardar_confirmacao_manual(
            "Não detectei automaticamente a nova aba do SharePoint.\n"
            "Se o botão 'Acessar Pasta' ainda não foi clicado, clique nele agora."
        )
        nova_janela = _aguardar_nova_janela(navegador, janelas_antes, timeout=30) \
            or navegador.current_window_handle

    navegador.switch_to.window(nova_janela)
    navegador.switch_to.default_content()
    pasta_temporaria = tempfile.mkdtemp(prefix=f"gear_{codigo}_", dir=pasta_destino)
    print(f"  [→] Pasta temporária do download: {pasta_temporaria}")
    permitir_download_na_janela_atual(navegador, pasta_temporaria)

    print("  [→] Clicando em 'Baixar' no SharePoint...")
    time.sleep(2)
    arquivos_antes = listar_arquivos(pasta_temporaria)
    arquivo = None
    repetiu_clique = False
    for tentativa in range(1, 4):
        if tentativa > 1:
            repetiu_clique = True
            print(f"  [→] Tentando 'Baixar' novamente ({tentativa}/3)...")
        if not clicar_baixar(navegador):
            aguardar_confirmacao_manual(
                "Não encontrei automaticamente o botão 'Baixar' na barra de comandos do SharePoint.\n"
                "Clique manualmente em 'Baixar'."
            )
            repetiu_clique = True
        print("  [→] Aguardando início do download (até 2 minutos)...")
        arquivo = aguardar_inicio_download(pasta_temporaria, arquivos_antes)
        if arquivo:
            break

    while not arquivo:
        repetiu_clique = True
        aguardar_confirmacao_manual(
            "O início do download não foi detectado após 3 tentativas.\n"
            "Verifique se clicou em 'Baixar' e pressione ENTER para continuar aguardando."
        )
        arquivo = aguardar_inicio_download(pasta_temporaria, arquivos_antes)

    downloads[executor.submit(
        salvar_zip_com_nome, pasta_temporaria, destino, cancelar=cancelar,
        confirmar_downloads=confirmar_downloads if repetiu_clique else None,
    )] = codigo
    print(f"  [✓] Download iniciado: {arquivo}; será salvo como {nome_zip}.")

    print("  [→] Aguardando 30 segundos antes de fechar a aba do SharePoint...")
    time.sleep(30)

    print("  [→] Fechando aba do SharePoint...")
    navegador.close()
    navegador.switch_to.window(aba_gear)

    print("  [→] Voltando para a tela de busca no GEAR...")
    if not clicar_voltar(navegador):
        aguardar_confirmacao_manual(
            "Não encontrei automaticamente a seta de voltar (canto superior esquerdo) no GEAR.\n"
            "Clique nela manualmente para retornar à lista de busca."
        )
    time.sleep(2)


def main():
    print("\n" + "=" * 70)
    print(" " * 18 + "EXPORT GEAR - AUTOMAÇÃO DE DOWNLOAD")
    print("=" * 70 + "\n")

    codigos = carregar_codigos()
    if not codigos:
        print("O arquivo codigos.json está vazio. Adicione as solicitações.")
        return

    for codigo, imobilizados in codigos.items():
        if (not isinstance(codigo, str) or not codigo.isascii() or not codigo.isdigit()
                or not isinstance(imobilizados, list) or not imobilizados
                or any(not isinstance(item, str) or not item.isascii() or not item.isdigit()
                       for item in imobilizados)):
            raise ValueError(f"Solicitação ou imobilizados inválidos: {codigo}: {imobilizados}")

    pasta_destino = _pedir_pasta_destino()
    print(f"\n[✓] Arquivos serão salvos em: {pasta_destino}\n")

    navegador = None
    manter_navegador_aberto = False
    executor = ThreadPoolExecutor(max_workers=len(codigos))
    downloads = {}
    cancelar = threading.Event()
    confirmar_downloads = threading.Event()
    try:
        print("[→] Inicializando navegador...")
        navegador = criar_navegador(pasta_destino)
        aba_gear = navegador.current_window_handle
        print("[✓] Navegador inicializado\n")

        print("[→] Acessando o GEAR...")
        navegador.get(GEAR_URL)

        aguardar_confirmacao_manual(
            "1. Faça login, se for solicitado.\n"
            "2. Dentro do GEAR, navegue manualmente até a tela de listagem de "
            "Solicitações (a tela com o campo 'Pesquisar Solicitação/Descrição')."
        )

        total = len(codigos)
        falhas = []
        for indice, (codigo, imobilizados) in enumerate(codigos.items(), start=1):
            print(f"\n### [{indice}/{total}] ###")
            try:
                processar_codigo(
                    navegador, codigo, imobilizados, pasta_destino, aba_gear,
                    executor, downloads, cancelar, confirmar_downloads
                )
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"\n⚠️  Erro ao processar o código {codigo}: {e}")
                traceback.print_exc()
                falhas.append(codigo)
                _fechar_janelas_extras(navegador, aba_gear)
                continue

        manter_navegador_aberto = True
        input(
            "\nPressione ENTER quando todos os downloads do Chrome estiverem concluídos "
            "para descompactar os ZIPs baixados..."
        )
        confirmar_downloads.set()
        print("\n[→] Aguardando os downloads pendentes para renomear os arquivos...")
        zips_baixados = []
        for futuro in as_completed(downloads):
            codigo = downloads[futuro]
            try:
                caminho = futuro.result()
                zips_baixados.append(caminho)
                print(f"[✓] Solicitação {codigo}: {caminho}")
            except Exception as e:
                print(f"[!] Falha no download ou renomeação da solicitação {codigo}: {e}")
                if codigo not in falhas:
                    falhas.append(codigo)

        print("\n[→] Descompactando os ZIPs baixados nesta execução...")
        quantidade, falhas_extracao = extrair_todos_zips(zips_baixados)
        print(f"[✓] ZIPs descompactados: {quantidade}")
        print("\n" + "=" * 70)
        if falhas:
            print(f"[!] Processamento concluído com falha em {len(falhas)} código(s): {', '.join(falhas)}")
        else:
            print("[✓] Processamento concluído para todos os códigos.")
        if falhas_extracao:
            print(f"[!] Falha ao descompactar {len(falhas_extracao)} ZIP(s); originais preservados.")
        print("=" * 70)

    except KeyboardInterrupt:
        cancelar.set()
        print("\n\n[⚠] Processo interrompido pelo usuário.")
        print("[!] Downloads pendentes permanecem nas pastas temporárias informadas acima.")
    except WebDriverException as e:
        cancelar.set()
        print(f"\n[✗] Erro crítico do navegador: {e}")
    except Exception as e:
        cancelar.set()
        print(f"\n[✗] Erro inesperado: {e}")
        traceback.print_exc()
    finally:
        executor.shutdown(wait=True)
        if navegador:
            if manter_navegador_aberto:
                print(
                    "\n[✓] Automação finalizada. O Chrome ficará aberto para os downloads "
                    "em andamento; feche-o manualmente quando terminarem."
                )
                navegador.service.stop()
            else:
                input("\nPressione ENTER para fechar o navegador...")
                try:
                    navegador.quit()
                except Exception:
                    pass


if __name__ == "__main__":
    main()
