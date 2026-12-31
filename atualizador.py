"""Procura, baixa e instala versões novas publicadas no GitHub."""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import versao

ARQUIVOS = {
    "windows": "Unir-Legendas-Windows.exe",
    "mac-arm": "Unir-Legendas-Mac-Apple-Silicon.zip",
    "mac-intel": "Unir-Legendas-Mac-Intel.zip",
}


class Nova:
    """Uma versão mais nova que a instalada."""

    def __init__(self, numero, url, tamanho, sha256):
        self.numero, self.url, self.tamanho, self.sha256 = numero, url, tamanho, sha256


def sistema():
    if os.name == "nt":
        return "windows"
    if sys.platform == "darwin":
        return "mac-arm" if platform.machine() == "arm64" else "mac-intel"
    return ""


def disponivel():
    """Só o app empacotado e publicado se atualiza; o script, não."""
    return bool(versao.REPOSITORIO and getattr(sys, "frozen", False) and sistema())


def pagina():
    return f"{versao.SITE}/{versao.REPOSITORIO}/releases/latest"


def numeros(texto):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", texto.strip())
    return tuple(int(n) for n in m.groups()) if m else None


def _certificados():
    """No Mac, o Python embutido não acha os certificados do sistema: usa os do certifi."""
    if sys.platform != "darwin":
        return None
    import ssl
    return ssl.create_default_context(cafile=str(Path(sys._MEIPASS) / "cacert.pem"))


def _abrir(url, limite):
    pedido = urllib.request.Request(url, headers={
        "User-Agent": f"UnirLegendas/{versao.VERSAO}", "Accept": "*/*"})
    return urllib.request.urlopen(pedido, timeout=limite, context=_certificados())


def procurar():
    """Devolve a Nova versão, ou None se esta já for a última. Sem internet, dá OSError."""
    with _abrir(f"{versao.API}/repos/{versao.REPOSITORIO}/releases/latest", 10) as r:
        dados = json.loads(r.read(2_000_000))
    numero, atual = numeros(dados.get("tag_name", "")), numeros(versao.VERSAO)
    if not numero or not atual or numero <= atual:
        return None
    inicio = f"{versao.SITE}/{versao.REPOSITORIO}/releases/download/"
    for a in dados.get("assets", []):
        digest = a.get("digest") or ""
        # Sem a soma de verificação ou fora do repositório oficial, não instala.
        if (a.get("name") == ARQUIVOS[sistema()] and digest.startswith("sha256:")
                and a.get("browser_download_url", "").startswith(inicio)):
            return Nova(".".join(map(str, numero)), a["browser_download_url"], a["size"],
                        digest[7:].lower())
    return None


def alvo():
    """O que será trocado: o .exe ou, no Mac, a pasta .app."""
    exe = Path(sys.executable).resolve()
    if sistema() == "windows":
        return exe
    app = exe.parents[2]
    if app.suffix != ".app" or "/AppTranslocation/" in str(app):
        raise OSError("mova o app para a pasta Aplicativos")
    return app


def baixar(nova, progresso, cancelado):
    """Baixa para o lado do app e confere tamanho e SHA-256. Devolve o caminho."""
    destino = alvo()
    fim = ".novo" if sistema() == "windows" else ".novo.zip"
    arquivo = destino.with_name(destino.name + fim)
    soma, recebido = hashlib.sha256(), 0
    try:
        with _abrir(nova.url, 30) as r, open(arquivo, "wb") as f:
            while bloco := r.read(262144):
                if cancelado():
                    raise OSError("cancelado")
                f.write(bloco)
                soma.update(bloco)
                recebido += len(bloco)
                if recebido > nova.tamanho:
                    break
                progresso(recebido / nova.tamanho)
        if recebido != nova.tamanho or soma.hexdigest() != nova.sha256:
            raise OSError("o arquivo baixado está incompleto ou foi alterado")
    except BaseException:
        arquivo.unlink(missing_ok=True)
        raise
    return arquivo


def _trocar(novo, destino):
    """Põe o novo no lugar do atual; se der errado, o atual volta."""
    antigo = destino.with_name(destino.name + ".antigo")
    _apagar(antigo)
    destino.rename(antigo)
    try:
        novo.rename(destino)
    except OSError:
        antigo.rename(destino)
        raise


def instalar(arquivo):
    """Troca o app e abre a versão nova. Depois disso, quem chamou deve fechar a janela."""
    destino = alvo()
    ambiente = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    if sistema() == "windows":
        try:
            _trocar(arquivo, destino)
        except OSError:
            arquivo.unlink(missing_ok=True)
            raise
        subprocess.Popen([str(destino)], env=ambiente, cwd=str(destino.parent),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
        return
    pasta = Path(tempfile.mkdtemp(prefix=".unir-legendas-", dir=destino.parent))
    try:
        subprocess.run(["ditto", "-x", "-k", str(arquivo), str(pasta)], check=True)
        novo = next(pasta.glob("*.app"))
        subprocess.run(["codesign", "--verify", "--deep", str(novo)], check=True)
        _trocar(novo, destino)
    except (subprocess.CalledProcessError, StopIteration) as e:
        raise OSError(str(e)) from e
    finally:
        arquivo.unlink(missing_ok=True)
        shutil.rmtree(pasta, ignore_errors=True)
    subprocess.Popen(["open", "-n", str(destino)], env=ambiente)


def _apagar(caminho):
    if caminho.is_dir():
        shutil.rmtree(caminho, ignore_errors=True)
    else:
        caminho.unlink(missing_ok=True)


def limpar():
    """Apaga a versão anterior, deixada pela última atualização."""
    try:
        destino = alvo()
    except (OSError, IndexError):
        return
    antigo = destino.with_name(destino.name + ".antigo")
    for _ in range(20):  # o processo antigo pode levar alguns segundos para fechar
        try:
            _apagar(antigo)
            return
        except OSError:
            time.sleep(1)
