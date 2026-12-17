"""Extração dos ZIPs baixados sem sobrescrever arquivos existentes."""
import ntpath
import os
import stat
import tempfile
import zipfile


def _validar_conteudo(arquivo):
    arquivos = set()
    pastas = set()
    reservados = {"CON", "PRN", "AUX", "NUL"}
    reservados.update(f"COM{numero}" for numero in range(1, 10))
    reservados.update(f"LPT{numero}" for numero in range(1, 10))

    for item in arquivo.infolist():
        nome = item.filename.replace("\\", "/")
        partes = nome.rstrip("/").split("/")
        if (
            not nome or nome.startswith("/") or ntpath.splitdrive(nome)[0]
            or any(
                not parte or parte in (".", "..") or parte[-1] in (".", " ")
                or any(caractere in parte for caractere in '<>:"|?*')
                or any(ord(caractere) < 32 for caractere in parte)
                or parte.split(".")[0].upper() in reservados
                for parte in partes
            )
        ):
            raise ValueError(f"Caminho inválido no ZIP: {item.filename}")
        if stat.S_ISLNK(item.external_attr >> 16):
            raise ValueError(f"Link simbólico não permitido no ZIP: {item.filename}")

        chave = tuple(parte.casefold() for parte in partes)
        for tamanho in range(1, len(chave)):
            pai = chave[:tamanho]
            if pai in arquivos:
                raise ValueError(f"Conflito de caminhos no ZIP: {item.filename}")
            pastas.add(pai)
        if item.is_dir():
            if chave in arquivos:
                raise ValueError(f"Conflito de caminhos no ZIP: {item.filename}")
            pastas.add(chave)
        else:
            if chave in arquivos or chave in pastas:
                raise ValueError(f"Arquivo duplicado no ZIP: {item.filename}")
            arquivos.add(chave)


def extrair_zip(caminho):
    """Extrai um ZIP, mantendo os arquivos internos intactos."""
    destino = os.path.splitext(caminho)[0]
    if os.path.lexists(destino):
        raise FileExistsError(f"A pasta de destino já existe: {destino}")

    with zipfile.ZipFile(caminho) as arquivo:
        _validar_conteudo(arquivo)
        with tempfile.TemporaryDirectory(
            prefix=".extracao_", dir=os.path.dirname(caminho)
        ) as temporaria:
            arquivo.extractall(temporaria)
            if os.path.lexists(destino):
                raise FileExistsError(f"A pasta de destino já existe: {destino}")
            os.rename(temporaria, destino)

    os.remove(caminho)
    return 1


def extrair_todos_zips(caminhos):
    """Processa apenas os ZIPs informados; retorna quantidade e falhas."""
    quantidade = 0
    falhas = []
    for caminho in caminhos:
        try:
            if os.path.islink(caminho):
                raise ValueError("Links simbólicos não são extraídos")
            quantidade += extrair_zip(caminho)
            print(f"  [✓] Extraído: {caminho}")
        except Exception as erro:
            falhas.append((caminho, str(erro)))
            print(f"  [!] Não foi possível extrair {caminho}: {erro}")
    return quantidade, falhas
