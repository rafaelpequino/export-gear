"""Configuração do navegador e utilitários para localizar elementos dentro de iframes.

O GEAR é um app Power Apps (canvas app) renderizado dentro de um ou mais <iframe>.
`localizar_em_frames` procura o elemento no documento principal e, recursivamente,
dentro de cada iframe, deixando o driver posicionado no frame correto quando encontra.
"""
import os
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException


def criar_navegador(pasta_download: str):
    """Cria o Chrome configurado para baixar arquivos automaticamente na pasta informada,
    sem exibir a janela nativa 'Salvar como'."""
    pasta_download = os.path.abspath(pasta_download)

    options = Options()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")
    options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_experimental_option("detach", True)
    options.add_experimental_option("prefs", {
        "download.default_directory": pasta_download,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
        "profile.default_content_setting_values.automatic_downloads": 1,
    })

    navegador = webdriver.Chrome(options=options)

    # Garante o comportamento de download automático também em abas/novas janelas abertas depois.
    try:
        navegador.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": pasta_download,
        })
    except Exception:
        pass

    return navegador


def permitir_download_na_janela_atual(navegador, pasta_download: str):
    """Reaplica a permissão de download automático na janela/aba atualmente em foco.

    Necessário porque o comportamento configurado via CDP vale por sessão de página
    (target) do Chromium; uma nova aba (ex.: SharePoint) precisa da reconfiguração.
    """
    try:
        navegador.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": os.path.abspath(pasta_download),
        })
    except Exception:
        pass


def localizar_em_frames(navegador, by, valor, timeout=15, apenas_visivel=True, profundidade_max=4):
    """Procura um elemento no documento atual e, recursivamente, dentro dos iframes.

    Ao encontrar, deixa o contexto do driver (`switch_to`) posicionado no frame
    onde o elemento foi localizado e retorna o WebElement. Lança TimeoutException
    se não encontrar em nenhum lugar dentro do tempo informado.
    """

    def _tentar_no_contexto_atual():
        try:
            elementos = navegador.find_elements(by, valor)
        except Exception:
            return None
        for elemento in elementos:
            try:
                if not apenas_visivel or elemento.is_displayed():
                    return elemento
            except Exception:
                continue
        return None

    def _buscar(profundidade):
        encontrado = _tentar_no_contexto_atual()
        if encontrado is not None:
            return encontrado
        if profundidade >= profundidade_max:
            return None

        frames = navegador.find_elements(By.TAG_NAME, "iframe")
        for indice in range(len(frames)):
            try:
                frames_atuais = navegador.find_elements(By.TAG_NAME, "iframe")
                navegador.switch_to.frame(frames_atuais[indice])
            except Exception:
                continue

            resultado = _buscar(profundidade + 1)
            if resultado is not None:
                return resultado

            navegador.switch_to.parent_frame()
        return None

    inicio = time.time()
    while time.time() - inicio < timeout:
        navegador.switch_to.default_content()
        resultado = _buscar(0)
        if resultado is not None:
            return resultado
        time.sleep(0.5)

    navegador.switch_to.default_content()
    raise TimeoutException(f"Elemento não encontrado ({by}='{valor}') em nenhum frame após {timeout}s")


def clicar(navegador, elemento):
    """Rola até o elemento e clica, com fallback via JavaScript para elementos
    cobertos ou com eventos tratados fora do fluxo normal de clique."""
    try:
        navegador.execute_script("arguments[0].scrollIntoView({block: 'center'});", elemento)
    except Exception:
        pass
    time.sleep(0.2)
    try:
        elemento.click()
    except Exception:
        navegador.execute_script("arguments[0].click();", elemento)
