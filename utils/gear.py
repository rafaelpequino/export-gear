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
import time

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


def aguardar_resultado_codigo(navegador, codigo: str, timeout: int = 30):
    """Espera ao menos 5 s e então aguarda o código aparecer visivelmente no resultado."""
    time.sleep(5)
    localizar_em_frames(
        navegador, By.XPATH,
        f"//*[normalize-space(.)='{codigo}']",
        timeout=timeout,
    )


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
    """Clica no botão 'Detalhes' do controle btnDeploy_1 no modal."""
    elemento = localizar_em_frames(
        navegador, By.XPATH,
        "//*[@data-control-name='btnDeploy_1']//button[normalize-space(.)='Detalhes']",
        timeout=timeout,
    )
    navegador.execute_script("arguments[0].click();", elemento)


def clicar_acessar_pasta(navegador, timeout: int = 20):
    """Clica no botão 'Acessar Pasta' da tela de detalhes da solicitação."""
    elemento = localizar_em_frames(
        navegador, By.XPATH,
        "//*[self::span or self::div or self::button][normalize-space(text())='Acessar Pasta']",
        timeout=timeout,
    )
    clicar(navegador, elemento)


def clicar_voltar(navegador, timeout: int = 3) -> bool:
    """Clica no controle Icon1, identificado no GEAR como a seta de voltar.

    Retorna True se conseguiu clicar automaticamente, False caso contrário
    (nesse caso o chamador deve pedir confirmação manual ao usuário).
    """
    try:
        elemento = localizar_em_frames(
            navegador, By.XPATH,
            "//*[@data-control-name='Icon1']//*[@data-control-part='icon']",
            timeout=timeout,
        )
    except TimeoutException:
        return False
    navegador.execute_script("arguments[0].click();", elemento)
    return True
