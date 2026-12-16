"""Ações de navegação dentro do GEAR (Power Apps canvas app).

Os seletores abaixo foram definidos a partir de capturas de tela/DOM do portal.
Como o app é um Power Apps canvas (controles AppMagic) combinado com componentes
em Fluent UI (classes CSS geradas/hashadas, instáveis entre builds), priorizamos
seletores por *texto visível* e atributos estáveis (placeholder, tag, classe base)
em vez de classes hash. Se o portal mudar, ajuste os seletores aqui.

Cada ação tem uma estratégia automática e, se falhar, pausa a execução e pede
para o usuário fazer o passo manualmente no navegador (mesmo padrão usado no
projeto tcpo-sabesp para lidar com mudanças inesperadas na página).
"""
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException

from .browser import localizar_em_frames, clicar


def aguardar_confirmacao_manual(mensagem: str):
    """Pausa a automação e aguarda o usuário confirmar uma ação feita manualmente."""
    print("\n" + "=" * 70)
    print("⚠️  AÇÃO MANUAL NECESSÁRIA")
    print("=" * 70)
    print(mensagem)
    input("\nPressione ENTER assim que concluir...\n")


def buscar_codigo(navegador, codigo: str, timeout: int = 20):
    """Localiza o campo 'Pesquisar Solicitação/Descrição' e digita o código informado."""
    campo = localizar_em_frames(
        navegador, By.CSS_SELECTOR,
        "input[placeholder='Pesquisar Solicitação/Descrição'], "
        "input.appmagic-text.mousetrap.block-undo-redo",
        timeout=timeout,
    )
    clicar(navegador, campo)
    campo.send_keys(Keys.CONTROL, "a")
    campo.send_keys(Keys.DELETE)
    campo.send_keys(str(codigo))


def clicar_detalhes_resultado(navegador, timeout: int = 20):
    """Clica no link 'Detalhes' da linha de resultado (coluna Ação da tabela)."""
    elemento = localizar_em_frames(
        navegador, By.XPATH,
        "//div[contains(@class,'appmagic-button-label') and normalize-space(text())='Detalhes']"
        " | //*[normalize-space(text())='Detalhes' and not(self::button)]",
        timeout=timeout,
    )
    clicar(navegador, elemento)


def clicar_detalhes_modal(navegador, timeout: int = 20):
    """Clica no botão 'Detalhes' dentro do modal de linha do tempo que abre em seguida."""
    elemento = localizar_em_frames(
        navegador, By.XPATH,
        "//button[normalize-space(text())='Detalhes']",
        timeout=timeout,
    )
    clicar(navegador, elemento)


def clicar_acessar_pasta(navegador, timeout: int = 20):
    """Clica no botão 'Acessar Pasta' da tela de detalhes da solicitação."""
    elemento = localizar_em_frames(
        navegador, By.XPATH,
        "//*[self::span or self::div or self::button][normalize-space(text())='Acessar Pasta']",
        timeout=timeout,
    )
    clicar(navegador, elemento)


_SELETORES_VOLTAR = [
    (By.CSS_SELECTOR, "div.powerapps-icon[title*='Voltar' i]"),
    (By.CSS_SELECTOR, "div.powerapps-icon[aria-label*='Voltar' i]"),
    (By.CSS_SELECTOR, "div.powerapps-icon[title*='Back' i]"),
    (By.CSS_SELECTOR, "div.powerapps-icon[aria-label*='Back' i]"),
    (By.XPATH, "(//div[contains(@class,'powerapps-icon')])[1]"),
]


def clicar_voltar(navegador, timeout: int = 10) -> bool:
    """Clica na seta de 'voltar' no canto superior esquerdo da tela de detalhes.

    Retorna True se conseguiu clicar automaticamente, False caso contrário
    (nesse caso o chamador deve pedir confirmação manual ao usuário).
    """
    for by, valor in _SELETORES_VOLTAR:
        try:
            elemento = localizar_em_frames(navegador, by, valor, timeout=timeout)
        except TimeoutException:
            continue
        clicar(navegador, elemento)
        return True
    return False
