"""Utilitários para checar o progresso de downloads feitos pelo Chrome."""
import os
import time


def listar_arquivos(pasta: str) -> set:
    try:
        return set(os.listdir(pasta))
    except FileNotFoundError:
        return set()


def aguardar_inicio_download(pasta: str, arquivos_antes: set, timeout: int = 120):
    """Aguarda o primeiro arquivo novo do download, sem esperar sua conclusão."""
    inicio = time.monotonic()

    while time.monotonic() - inicio < timeout:
        novos = listar_arquivos(pasta) - arquivos_antes
        downloads = [
            arquivo for arquivo in novos
            if arquivo.lower().endswith((".zip", ".crdownload", ".tmp"))
        ]
        if downloads:
            return downloads[0]
        time.sleep(0.5)

    return None


def salvar_zip_com_nome(pasta_temporaria: str, destino: str, timeout: int = 3600,
                       cancelar=None):
    """Espera o ZIP terminar e o move sem sobrescrever outro arquivo."""
    inicio = time.monotonic()
    while time.monotonic() - inicio < timeout:
        if cancelar is not None and cancelar.is_set():
            raise InterruptedError(f"Renomeação interrompida; arquivos em {pasta_temporaria}")
        arquivos = os.listdir(pasta_temporaria)
        temporarios = [
            nome for nome in arquivos
            if nome.lower().endswith((".crdownload", ".tmp"))
        ]
        zips = [nome for nome in arquivos if nome.lower().endswith(".zip")]
        if len(zips) > 1:
            raise RuntimeError(f"Mais de um ZIP encontrado em {pasta_temporaria}")
        if len(zips) == 1 and not temporarios:
            origem = os.path.join(pasta_temporaria, zips[0])
            if os.name == "nt":
                os.rename(origem, destino)
            else:
                # O link evita sobrescrever o destino em plataformas POSIX.
                os.link(origem, destino)
                os.unlink(origem)
            os.rmdir(pasta_temporaria)
            return destino
        if cancelar is None:
            time.sleep(0.5)
        else:
            cancelar.wait(0.5)
    raise TimeoutError(f"Download não concluído em {pasta_temporaria}")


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
