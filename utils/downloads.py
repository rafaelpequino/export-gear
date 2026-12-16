"""Utilitários para checar o progresso de downloads feitos pelo Chrome."""
import os
import time


def listar_arquivos(pasta: str) -> set:
    try:
        return set(os.listdir(pasta))
    except FileNotFoundError:
        return set()


def aguardar_novo_download(pasta: str, arquivos_antes: set, timeout: int = 180):
    """Aguarda até que um novo arquivo apareça na pasta e termine de baixar
    (ou seja, sem a extensão temporária '.crdownload'/'.tmp' do Chrome, e com
    tamanho estável entre duas leituras).

    Retorna o nome do arquivo novo encontrado, ou None se o tempo esgotar.
    """
    inicio = time.time()

    while time.time() - inicio < timeout:
        atuais = listar_arquivos(pasta)
        novos = atuais - arquivos_antes

        em_progresso = [a for a in novos if a.endswith(".crdownload") or a.endswith(".tmp")]
        concluidos = [a for a in novos if a not in em_progresso]

        if concluidos and not em_progresso:
            candidato = concluidos[0]
            caminho = os.path.join(pasta, candidato)
            try:
                tamanho_1 = os.path.getsize(caminho)
                time.sleep(1)
                tamanho_2 = os.path.getsize(caminho)
                if tamanho_1 == tamanho_2 and tamanho_1 > 0:
                    return candidato
            except FileNotFoundError:
                pass

        time.sleep(1)

    return None
