"""Automação de download de arquivos do GEAR (Power Apps) via SharePoint.

Fluxo (ver README.md para detalhes de cada passo):
  1. Abre o link do GEAR.
  2. Pausa e pede para o usuário logar/navegar manualmente até a tela de busca de
     Solicitações (onde existe o campo "Pesquisar Solicitação/Descrição").
  3. Para cada código em CODIGOS: pesquisa o código, abre "Detalhes" (linha),
     abre "Detalhes" (modal), clica em "Acessar Pasta", troca para a aba do
     SharePoint que abre, clica em "Baixar" (baixa a pasta inteira como .zip
     automaticamente na pasta escolhida pelo usuário), fecha a aba do
     SharePoint e volta para a tela de busca no GEAR.
"""
import os
import time
import traceback

from selenium.common.exceptions import WebDriverException

from utils.browser import criar_navegador, permitir_download_na_janela_atual
from utils.downloads import listar_arquivos, aguardar_novo_download
from utils.gear import (
    aguardar_confirmacao_manual,
    buscar_codigo,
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

# Lista de códigos de solicitação a serem processados. Edite livremente.
CODIGOS = [
    "20260900004786",
]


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


def processar_codigo(navegador, codigo: str, pasta_destino: str, aba_gear: str):
    print(f"\n{'=' * 70}\nProcessando código: {codigo}\n{'=' * 70}")

    print("  [→] Pesquisando código...")
    buscar_codigo(navegador, codigo)

    print("  [→] Aguardando carregamento do resultado...")
    time.sleep(3)

    print("  [→] Abrindo 'Detalhes' do resultado...")
    clicar_detalhes_resultado(navegador)
    time.sleep(1.5)

    print("  [→] Abrindo 'Detalhes' (modal da linha do tempo)...")
    clicar_detalhes_modal(navegador)
    time.sleep(2)

    print("  [→] Clicando em 'Acessar Pasta'...")
    arquivos_antes = listar_arquivos(pasta_destino)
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
    permitir_download_na_janela_atual(navegador, pasta_destino)

    print("  [→] Clicando em 'Baixar' no SharePoint...")
    time.sleep(2)
    if not clicar_baixar(navegador):
        aguardar_confirmacao_manual(
            "Não encontrei automaticamente o botão 'Baixar' na barra de comandos do SharePoint.\n"
            "Clique manualmente em 'Baixar'."
        )

    print("  [→] Aguardando conclusão do download...")
    arquivo = aguardar_novo_download(pasta_destino, arquivos_antes)
    if arquivo:
        print(f"  [✓] Download concluído: {arquivo}")
    else:
        print("  [!] Não confirmei o download automaticamente. Verifique a pasta de destino.")
        aguardar_confirmacao_manual(
            "Confirme se o arquivo já terminou de baixar antes de continuar."
        )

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

    if not CODIGOS:
        print("A lista CODIGOS está vazia. Edite export.py e adicione os códigos desejados.")
        return

    pasta_destino = _pedir_pasta_destino()
    print(f"\n[✓] Arquivos serão salvos em: {pasta_destino}\n")

    navegador = None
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

        total = len(CODIGOS)
        falhas = []
        for indice, codigo in enumerate(CODIGOS, start=1):
            print(f"\n### [{indice}/{total}] ###")
            try:
                processar_codigo(navegador, codigo, pasta_destino, aba_gear)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"\n⚠️  Erro ao processar o código {codigo}: {e}")
                traceback.print_exc()
                falhas.append(codigo)
                _fechar_janelas_extras(navegador, aba_gear)
                continue

        print("\n" + "=" * 70)
        if falhas:
            print(f"[!] Processamento concluído com falha em {len(falhas)} código(s): {', '.join(falhas)}")
        else:
            print("[✓] Processamento concluído para todos os códigos.")
        print("=" * 70)

    except KeyboardInterrupt:
        print("\n\n[⚠] Processo interrompido pelo usuário.")
    except WebDriverException as e:
        print(f"\n[✗] Erro crítico do navegador: {e}")
    except Exception as e:
        print(f"\n[✗] Erro inesperado: {e}")
        traceback.print_exc()
    finally:
        if navegador:
            input("\nPressione ENTER para fechar o navegador...")
            try:
                navegador.quit()
            except Exception:
                pass


if __name__ == "__main__":
    main()
