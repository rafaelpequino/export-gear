"""Ações na aba do SharePoint aberta ao clicar em 'Acessar Pasta' no GEAR."""
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException

from .browser import localizar_em_frames, clicar

_SELETORES_BAIXAR = [
    (By.XPATH, "//button[.//span[normalize-space(text())='Baixar']]"),
    (By.XPATH, "//*[@data-icon-name='download']/ancestor::button[1]"),
    (By.CSS_SELECTOR, "button[name='download']"),
]


def clicar_baixar(navegador, timeout: int = 25) -> bool:
    """Clica no botão 'Baixar' da barra de comandos do SharePoint.

    Sem nenhum arquivo selecionado, o SharePoint baixa a pasta inteira (com o
    nome da própria pasta/solicitação) como um .zip — que é exatamente o
    comportamento esperado neste fluxo.
    """
    for by, valor in _SELETORES_BAIXAR:
        try:
            elemento = localizar_em_frames(navegador, by, valor, timeout=timeout)
        except TimeoutException:
            continue
        clicar(navegador, elemento)
        return True
    return False
