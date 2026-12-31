#!/usr/bin/env python3
"""Unir Legendas: janela para juntar vídeos e legendas, um ou vários de cada vez.

Requer Python 3.8+ e ffmpeg. No Windows, basta dar dois cliques neste arquivo.
O vídeo e a legenda originais não são alterados: o resultado vai para a pasta
Downloads, ou para a pasta definida na engrenagem.
"""
import base64
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import unicodedata
import webbrowser
import zlib
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import atualizador
import imagens
import textos
import versao
from textos import T

VIDEOS = (".mp4", ".mkv", ".mov", ".m4v", ".avi")
LEGENDAS = (".srt", ".ass", ".vtt")
MAC = sys.platform == "darwin"
if MAC:  # jellyfin-ffmpeg embutido no .app; mude junto em ferramentas/mac/montar.py
    FFMPEG_VERSAO = "8.1.4"
    FFMPEG_FONTE = f"https://github.com/jellyfin/jellyfin-ffmpeg/tree/v{FFMPEG_VERSAO}-1"
    FFMPEG_PACOTE = f"https://github.com/jellyfin/jellyfin-ffmpeg/releases/tag/v{FFMPEG_VERSAO}-1"
else:
    FFMPEG_VERSAO = "9.0.2"  # versão embutida no .exe; mude junto com o ffmpeg.exe
    FFMPEG_FONTE = f"https://github.com/FFmpeg/FFmpeg/tree/n{FFMPEG_VERSAO}"
    FFMPEG_PACOTE = f"https://github.com/GyanD/codexffmpeg/releases/tag/{FFMPEG_VERSAO}"
# Codificadores: (nome exibido, opções fixas, ajustes de qualidade, folga).
# Cada ajuste é (opção, valor inicial, passo). Um "ponto" a mais soma um passo e reduz o
# arquivo em cerca de 11%; a folga é o máximo de pontos, para a imagem não piorar demais.
# Marcas repetidas são alternativas para placas que não aceitam a opção anterior.
NVENC = ["-rc", "vbr", "-b:v", "0"]
NVENC_LENTO = NVENC + ["-preset", "p7", "-tune", "hq", "-multipass", "fullres",
                       "-rc-lookahead", "32", "-spatial-aq", "1"]
AMF = ["-usage", "transcoding", "-quality", "quality", "-rc", "cqp"]
MF = ["-hw_encoding", "1", "-rate_control", "quality"]


def montar_placas(h265):
    """Opções de cada modo. O H.265 chega à mesma imagem com números uns 3 pontos maiores."""
    nome, mais = ("hevc", 3) if h265 else ("h264", 0)
    nv, qsv, amf, mf = (["-c:v", f"{nome}_{marca}"] for marca in ("nvenc", "qsv", "amf", "mf"))
    return {
        "rapido": [
            ("NVIDIA", nv + NVENC + ["-preset", "p5"], [("-cq", 20 + mais, 1)], 6),
            ("Intel", qsv, [("-global_quality", 20 + mais, 1)], 6),
            ("Intel", qsv, [("-q:v", 21 + mais, 1)], 6),
            ("AMD", amf + AMF, [("-qp_i", 19 + mais, 1), ("-qp_p", 21 + mais, 1)], 6),
            ("Windows", mf + MF, [("-quality", 80, -2.5)], 6),
        ],
        # O reforço de áreas sensíveis (aq) gasta mais dados com o mesmo -cq, por isso o valor
        # inicial maior. AMD e Windows não têm um modo mais lento aqui.
        "caprichado": [
            ("NVIDIA", nv + NVENC_LENTO + ["-bf", "3", "-temporal-aq", "1",
                                           "-b_ref_mode", "middle"],
             [("-cq", 23.5 + mais, 1)], 5),
            ("NVIDIA", nv + NVENC_LENTO, [("-cq", 23.5 + mais, 1)], 5),
            ("NVIDIA", nv + NVENC + ["-preset", "p7"], [("-cq", 20 + mais, 1)], 6),
            ("Intel", qsv + ["-preset", "veryslow", "-look_ahead", "1"],
             [("-global_quality", 20 + mais, 1)], 6),
            ("Intel", qsv + ["-preset", "veryslow"], [("-global_quality", 20 + mais, 1)], 6),
            ("Intel", qsv + ["-preset", "veryslow"], [("-q:v", 21 + mais, 1)], 6),
            ("AMD", amf + AMF, [("-qp_i", 18 + mais, 1), ("-qp_p", 20 + mais, 1)], 6),
            ("Windows", mf + MF, [("-quality", 85, -2.5)], 6),
        ],
        "economia": [],  # só processador
    }


# Ajuste especial para placas que só aceitam taxa de bits: o valor sai do tamanho desejado.
TAXA = "taxa"
TAXA_PADRAO, TAXA_MAXIMA = 8_000_000, 80_000_000  # em bits por segundo


def montar_placas_mac(h265):
    """No Mac há um só codificador. O -q:v (1 a 100, maior é melhor) só existe no Apple
    Silicon; no Intel ele falha no teste e vale a opção seguinte, por taxa de bits.

    Valores medidos num M5 com SSIM e XPSNR: o Caprichado equivale ao x264 em CRF 18 (ou ao
    x265 em 21) e o Rápido, a uns 2 pontos de CRF a mais. No H.264, -prio_speed e -spatial_aq
    não mudaram nada. Quadros B só ajudaram no H.265 (arquivo uns 14% menor)."""
    video = ["-c:v", "hevc_videotoolbox" if h265 else "h264_videotoolbox"]
    quadros_b = ["-bf", "2"] if h265 else []
    rapido, caprichado = ([("-q:v", q, -2)] for q in ((74, 78) if h265 else (76, 80)))
    taxa = ("Apple", video, [("-b:v", TAXA, 0)], 0)
    return {
        "rapido": [
            ("Apple", video + quadros_b + ["-prio_speed", "1"], rapido, 6),
            ("Apple", video, rapido, 6),
            taxa,
        ],
        "caprichado": [
            ("Apple", video + quadros_b + ["-prio_speed", "0"], caprichado, 6),
            ("Apple", video, caprichado, 6),
            taxa,
        ],
        "economia": [],  # só processador
    }


if MAC:
    montar_placas = montar_placas_mac
PLACAS = {"h264": montar_placas(False), "h265": montar_placas(True)}
PROCESSADOR = {
    "h264": ("", ["-c:v", "libx264", "-preset", "medium"], [("-crf", 18, 1)], 5),
    "h265": ("", ["-c:v", "libx265", "-preset", "medium", "-x265-params", "log-level=error"],
             [("-crf", 21, 1)], 5),
}
# Tamanho máximo desejado em relação ao original, quando os dois têm o mesmo formato.
ALVOS = {"rapido": 1.5, "caprichado": 1.5, "economia": 1.1}
# Quanto cada formato rende em relação ao H.264: o alvo muda quando o formato muda.
RENDIMENTO = {"hevc": 1.4, "h265": 1.4, "vp9": 1.4, "av1": 1.6}
MARGEM = 0.97  # a medição é por amostragem; mira um pouco abaixo para não passar do alvo
AUDIO_KBPS = 192
FORMATOS = ("h264", "h265")
MODOS = ("rapido", "caprichado", "economia")
MODO_PADRAO, FORMATO_PADRAO = "caprichado", "h264"
# Aumente ao mudar os padrões: escolhas salvas por versões anteriores são trocadas uma vez.
VERSAO_PADROES = 2
# Impede que uma janela preta do ffmpeg apareça no Windows.
SEM_CONSOLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)

FUNDO, CARTAO, BORDA = "#f4f5f7", "#ffffff", "#d5d9e0"
TEXTO, SUAVE = "#1c2430", "#5d6878"
AZUL, AZUL_ESCURO, VERDE, VERMELHO = "#2459c9", "#1b459e", "#1a7f45", "#b3261e"


# ---------------------------------------------------------------- configuração

def pasta_downloads():
    """Pasta Downloads do usuário, mesmo que ele a tenha mudado de lugar no Windows."""
    if os.name == "nt":
        try:
            import ctypes
            import uuid
            guid = uuid.UUID("374DE290-123F-4565-9164-39C4925E467B").bytes_le
            caminho = ctypes.c_wchar_p()
            shell = ctypes.windll.shell32.SHGetKnownFolderPath
            if shell(guid, 0, None, ctypes.byref(caminho)) == 0 and caminho.value:
                return Path(caminho.value)
        except (AttributeError, OSError):
            pass
    return Path.home() / "Downloads"


def arquivo_config():
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
    elif MAC:
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path.home() / ".config"
    return base / "Unir Legendas" / "config.json"


def ler_config():
    try:
        dados = json.loads(arquivo_config().read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_config(dados):
    arquivo = arquivo_config()
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- vídeo

def ler_embutido(nome):
    """Texto embutido no .exe, ou None no script (que não traz o ffmpeg junto)."""
    try:
        return (Path(sys._MEIPASS) / nome).read_text(encoding="utf-8")
    except (AttributeError, OSError):
        return None


def achar_ffmpeg():
    """No .exe usa o ffmpeg embutido; no script, o do PATH ou o da mesma pasta."""
    nome = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    embutido = Path(getattr(sys, "_MEIPASS", "")) / nome
    if MAC:  # no .app, os programas ficam em Contents/MacOS
        embutido = Path(sys.executable).parent / nome
    if getattr(sys, "frozen", False) and embutido.is_file():
        return str(embutido)
    local = Path(__file__).resolve().parent / nome
    return shutil.which("ffmpeg") or (str(local) if local.is_file() else None)


def episodio(nome):
    """(temporada, episódio) de nomes como S01E02 ou 1x02, ou None."""
    m = re.search(r"s(\d{1,2})[ ._-]?e(\d{1,3})(?!\d)|(?<!\d)(\d{1,2})x(\d{2,3})(?!\d)",
                  nome.lower())
    return (int(m[1] or m[3]), int(m[2] or m[4])) if m else None


def compor(nome):
    """No Mac, "é" pode vir como uma letra só ou como "e" + acento; aqui vira uma letra só."""
    return unicodedata.normalize("NFC", nome) if MAC else nome


def casar_legenda(video, legendas, por_episodio=False):
    """Legenda que combina com o vídeo, ou None se nenhuma ou mais de uma combinar.

    Vale o nome idêntico e, depois, nome.<idioma>.ext. Com por_episodio, também o mesmo
    número de episódio.
    """
    nome = compor(video.stem).lower()
    regras = [lambda a: compor(a.stem).lower() == nome,
              lambda a: (compor(a.stem).lower().startswith(nome + ".")
                         and "." not in compor(a.stem)[len(nome) + 1:])]
    numero = episodio(video.stem)
    if por_episodio and numero:
        regras.append(lambda a: episodio(a.stem) == numero)
    for regra in regras:
        achadas = [a for a in legendas if regra(a)]
        if achadas:
            return achadas[0] if len(achadas) == 1 else None
    return None


def sugerir_legenda(video):
    """Procura a legenda do vídeo na pasta dele."""
    try:
        return casar_legenda(video, [a for a in video.parent.iterdir()
                                     if a.is_file() and a.suffix.lower() in LEGENDAS])
    except OSError:
        return None


def ler_texto(caminho):
    """Lê a legenda em UTF-8, UTF-16 ou na codificação antiga do idioma do app.

    Legendas fora do UTF-8 são a causa comum de acentos e letras quebradas.
    """
    dados = caminho.read_bytes()
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return dados.decode("utf-16")
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        antiga = textos.IDIOMAS[textos.atual][2]
        try:
            return dados.decode(antiga)
        except UnicodeDecodeError:
            return dados.decode("cp1252", errors="replace")


class Info:
    """O que o ffmpeg diz sobre o vídeo original."""

    def __init__(self, texto):
        m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", texto)
        self.duracao = (int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0) or None
        m = re.search(r"Stream #.*Video: (\w+).*", texto)
        linha = m[0] if m else ""
        self.formato = m[1] if m else ""
        self.dez_bits = bool(re.search(r"yuv\w*1[02]le|p01[02]", linha))
        # Curva de brilho HDR (PQ ou HLG), ou None em vídeos comuns.
        m = re.search(r"smpte2084|arib-std-b67", linha)
        self.hdr = m[0] if m else None
        self.audios = len(re.findall(r"Stream #.*Audio: ", texto))
        # O perfil 5 do Dolby Vision usa cores próprias, que o ffmpeg não sabe converter aqui.
        self.dolby5 = bool(re.search(r"DOVI configuration record:.*profile: 5\b", texto))


def ler_info(ffmpeg, video):
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-i", str(video)],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, creationflags=SEM_CONSOLE)
    return Info(r.stderr.decode(errors="replace"))


def filtro_hdr(info):
    """Filtros que convertem HDR para as cores comuns, ou lista vazia."""
    if not info.hdr:
        return []
    return ["format=yuv420p10le",
            f"setparams=color_primaries=bt2020:color_trc={info.hdr}:colorspace=bt2020nc:range=tv",
            "zscale=t=linear:npl=203", "format=gbrpf32le", "zscale=p=bt709",
            "tonemap=mobius:desat=0", "zscale=t=bt709:m=bt709:r=tv", "format=yuv420p10le"]


def opcoes_codificador(codificador, pontos=0, taxa=TAXA_PADRAO):
    """Opções do ffmpeg com a qualidade reduzida em tantos pontos."""
    _, fixas, ajustes, _ = codificador
    opcoes = list(fixas)
    for nome, inicial, passo in ajustes:
        if inicial == TAXA:
            opcoes += [nome, str(round(taxa))]
            continue
        valor = inicial + passo * pontos
        # Só -cq e -crf aceitam casas decimais.
        opcoes += [nome, f"{valor:.1f}" if nome in ("-cq", "-crf") else str(round(valor))]
    return opcoes


def formato_pixel(placa, dez_bits):
    if placa:
        return "p010le" if dez_bits else "nv12"
    return "yuv420p10le" if dez_bits else "yuv420p"


def achar_placa(ffmpeg, formato, modo, dez_bits):
    """(placa, usa 10 bits) da primeira opção que grava mesmo um trecho de teste, ou None."""
    for dez in ((True, False) if dez_bits else (False,)):
        for placa in PLACAS[formato][modo]:
            try:
                r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
                                    "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=0.5",
                                    *opcoes_codificador(placa),
                                    "-pix_fmt", formato_pixel(placa, dez), "-f", "null", "-"],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=20,
                                   creationflags=SEM_CONSOLE)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if r.returncode == 0:
                return placa, dez
    return None


def montar_faixa(ffmpeg, video, legenda, saida, idioma):
    """Comando da legenda opcional: copia tudo e acrescenta a legenda."""
    base = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            "-progress", "pipe:1", "-nostats", "-i", str(video)]
    existentes = "copy" if video.suffix.lower() == ".mkv" else "srt"
    nova = "copy" if legenda.suffix == ".ass" else "srt"
    return base + ["-i", str(legenda),
                   "-map", "0:V", "-map", "0:a?", "-map", "1:0", "-map", "0:s?", "-map", "0:t?",
                   "-c", "copy", "-c:s", existentes, "-c:s:0", nova,
                   "-disposition:s", "0", "-disposition:s:0", "default",
                   "-metadata:s:s:0", f"language={idioma}", str(saida)]


def escolher_saida(video, destino, gravar):
    """Nunca sobrescreve: se já existir, usa "nome - legendado (2)", "(3)"..."""
    base = f"{video.stem} - {T('sufixo')}"
    ext = ".mp4" if gravar else ".mkv"
    saida, n = destino / (base + ext), 2
    while saida.exists():
        saida, n = destino / f"{base} ({n}){ext}", n + 1
    return saida


def insistir(acao, segundos=10):
    """Repete a ação enquanto o Windows ou o antivírus ainda segura o arquivo."""
    limite = time.monotonic() + segundos
    while True:
        try:
            return acao()
        except FileNotFoundError:
            raise
        except OSError:
            if time.monotonic() > limite:
                raise
            time.sleep(0.3)


class Trabalho(threading.Thread):
    """Roda o ffmpeg fora da janela, para ela não travar."""

    placas_achadas = {}  # resultado de achar_placa para cada pedido; vale até fechar o app

    def __init__(self, ffmpeg, video, legenda, destino, idioma, gravar, formato, modo, avisos):
        super().__init__(daemon=True)
        self.ffmpeg, self.video, self.legenda = ffmpeg, video, legenda
        self.destino, self.idioma, self.gravar = destino, idioma, gravar
        self.formato, self.modo, self.avisos = formato, modo, avisos
        self.info = None
        self.quadros = []
        self.placa, self.dez_bits = None, False
        self.processo = None
        self.cancelado = threading.Event()

    def cancelar(self):
        self.cancelado.set()
        if self.processo and self.processo.poll() is None:
            self.processo.kill()

    def run(self):
        try:
            self.avisos.put(self._executar())
        except Exception as e:  # qualquer erro precisa chegar à janela
            self.avisos.put(("erro", str(e)))

    def _executar(self):
        self.info = ler_info(self.ffmpeg, self.video)
        if self.gravar and self.info.dolby5:
            return ("erro", T("erro_dolby"))
        saida = escolher_saida(self.video, self.destino, self.gravar)
        parcial = saida.with_name(saida.stem + ".parcial" + saida.suffix)
        tmp = Path(tempfile.mkdtemp(prefix="unir_legendas_"))
        concluido = False
        try:
            copia = tmp / ("legenda" + self.legenda.suffix.lower())
            copia.write_bytes(ler_texto(self.legenda).encode("utf-8"))
            if self.gravar:
                codigo, erro = self._gravar(tmp, copia, parcial)
            else:
                codigo, erro = self._rodar(tmp, montar_faixa(
                    self.ffmpeg, self.video, copia, parcial, self.idioma))
            if self.cancelado.is_set():
                return ("cancelado",)
            if codigo != 0:
                return ("erro", erro or T("erro_codigo", codigo=codigo))
            concluido = True  # daqui em diante, o vídeo pronto nunca é apagado
            try:
                insistir(lambda: parcial.rename(saida))
            except OSError:
                saida = parcial  # fica com o nome provisório, mas não se perde
            return ("pronto", saida, self._onde(), saida.stat().st_size,
                    self.gravar and self.info.hdr)
        finally:
            if not concluido:
                try:
                    insistir(parcial.unlink, 3)
                except OSError:
                    pass
            # Falhar ao limpar a pasta temporária não pode estragar o resultado.
            try:
                insistir(lambda: shutil.rmtree(tmp), 3)
            except OSError:
                pass

    def _onde(self):
        """Marca da placa em uso, "" para o processador ou None na legenda opcional."""
        if not self.gravar:
            return None
        return self.placa[0] if self.placa else ""

    # ---- legenda fixa

    def _gravar(self, tmp, legenda, parcial):
        """Grava a legenda na imagem: na placa, se der; senão, no processador."""
        self.avisos.put(("texto", T("analisando")))
        # H.264 de 10 bits não toca em quase nada; só o H.265 mantém os 10 bits.
        dez_bits = self.info.dez_bits and self.formato == "h265"
        pedido = (self.formato, self.modo, dez_bits)
        if pedido not in Trabalho.placas_achadas:
            Trabalho.placas_achadas[pedido] = achar_placa(self.ffmpeg, *pedido)
        self.placa, self.dez_bits = Trabalho.placas_achadas[pedido] or (None, dez_bits)
        self.quadros = self._pesar_original()
        pontos = self._medir_pontos(tmp)
        # A placa também lê o vídeo original, se souber; se isso falhar, ela só grava.
        for leitura_na_placa in ((True, False) if self.placa else ()):
            codigo, erro = self._tentar(tmp, legenda, parcial, pontos, leitura_na_placa)
            if codigo == 0 or self.cancelado.is_set():
                return codigo, erro
        if self.placa:
            self.placa, self.dez_bits = None, dez_bits  # a placa recusou este vídeo
            pontos = self._medir_pontos(tmp)
        return self._tentar(tmp, legenda, parcial, pontos, False)

    def _tentar(self, tmp, legenda, parcial, pontos, leitura_na_placa):
        comando = [self.ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                   "-progress", "pipe:1", "-nostats"]
        if leitura_na_placa:
            comando += ["-hwaccel", "auto"]
        # Nome simples e pasta temporária evitam problemas de caminho no filtro.
        filtros = filtro_hdr(self.info) + [f"subtitles={legenda.name}"]
        comando += ["-i", str(self.video), "-map", "0:V:0", "-map", "0:a?",
                    "-vf", ",".join(filtros), *self._opcoes_imagem(pontos)]
        if self.formato == "h265":
            comando += ["-tag:v", "hvc1"]  # sem isso, aparelhos da Apple não abrem
        comando += ["-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k", "-movflags", "+faststart",
                    str(parcial)]
        return self._rodar(tmp, comando)

    def _codificador(self):
        return self.placa or PROCESSADOR[self.formato]

    def _opcoes_imagem(self, pontos):
        codificador = self._codificador()
        taxa = TAXA_PADRAO if codificador[3] else self._taxa()  # sem folga: por taxa de bits
        opcoes = opcoes_codificador(codificador, pontos, taxa)
        opcoes += ["-pix_fmt", formato_pixel(self.placa, self.dez_bits)]
        if self.info.hdr:
            opcoes += ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
        return opcoes

    def _pesar_original(self):
        """[(segundo, bytes)] de cada quadro do original, sem decodificar nada."""
        if not self.info.duracao:
            return []
        self.processo = subprocess.Popen(
            [self.ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-i",
             str(self.video), "-map", "0:V:0", "-c", "copy", "-f", "framecrc", "-"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=SEM_CONSOLE)
        if self.cancelado.is_set():
            self.processo.kill()
        base, quadros = None, []
        for linha in self.processo.stdout:
            if linha.startswith(b"#tb 0:"):
                num, den = linha.split(b":")[1].split(b"/")
                base = int(num) / int(den)
            elif base and not linha.startswith(b"#"):
                campos = linha.split(b",")
                quadros.append((int(campos[2]) * base, int(campos[4])))
        return quadros if self.processo.wait() == 0 else []

    def _calcular_alvo(self):
        """Tamanho desejado para a imagem, em bytes."""
        original = self.video.stat().st_size
        fator = RENDIMENTO.get(self.info.formato, 1) / RENDIMENTO.get(self.formato, 1)
        audio = self.info.audios * AUDIO_KBPS * 125 * self.info.duracao
        return max(original * ALVOS[self.modo] * fator * MARGEM - audio, original * 0.4)

    def _taxa(self):
        """Bits por segundo que levam ao tamanho desejado."""
        if not self.info.duracao:
            return TAXA_PADRAO
        return min(self._calcular_alvo() * 8 / self.info.duracao, TAXA_MAXIMA)

    def _medir_pontos(self, tmp):
        """Grava trechos curtos e calcula quanto reduzir a qualidade para caber no alvo."""
        folga = self._codificador()[3]
        if not self.quadros or not folga:  # sem folga: a taxa de bits já mira o tamanho
            return 0
        self.avisos.put(("texto", T("analisando")))
        alvo = self._calcular_alvo()
        pontos = 0
        for _ in range(2):  # a segunda medida corrige o erro da primeira estimativa
            tamanho = self._estimar_tamanho(tmp, pontos)
            if not tamanho or (pontos == 0 and tamanho <= alvo):
                return pontos
            pontos = min(max(pontos + 6 * math.log2(tamanho / alvo), 0), folga)
        return pontos

    def _estimar_tamanho(self, tmp, pontos):
        """Bytes previstos para a imagem inteira, a partir de até 20 trechos de 4 s.

        Cada trecho é comparado com o peso dele no original. Assim, trechos mais leves ou
        mais pesados que a média do vídeo não distorcem a conta.
        """
        duracao = self.info.duracao
        trecho = min(4, duracao)
        quantos = max(1, min(20, int(duracao / 8)))
        amostra = tmp / "amostra.bin"
        filtros = filtro_hdr(self.info)
        novo = antigo = 0
        for i in range(quantos):
            if self.cancelado.is_set():
                return None
            inicio = (duracao - trecho) * (i + 0.5) / quantos
            self.processo = subprocess.Popen(
                [self.ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                 "-ss", f"{inicio:.2f}", "-t", f"{trecho:.2f}", "-i", str(self.video),
                 "-map", "0:V:0", *(["-vf", ",".join(filtros)] if filtros else []),
                 *self._opcoes_imagem(pontos),
                 "-f", "h264" if self.formato == "h264" else "hevc", str(amostra)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=SEM_CONSOLE)
            if self.cancelado.is_set():
                self.processo.kill()
            if self.processo.wait() == 0 and amostra.is_file():
                novo += amostra.stat().st_size
                antigo += sum(b for seg, b in self.quadros if inicio <= seg < inicio + trecho)
        if not (novo and antigo):
            return None
        return novo / antigo * sum(b for _, b in self.quadros)

    # ---- execução

    def _rodar(self, tmp, comando):
        """Roda o ffmpeg avisando o progresso. Devolve (código de saída, texto do erro)."""
        onde, duracao = self._onde(), self.info.duracao
        self.avisos.put(("progresso", 0, None, onde))
        with tempfile.TemporaryFile() as log:
            self.processo = subprocess.Popen(
                comando, cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log,
                creationflags=SEM_CONSOLE)
            if self.cancelado.is_set():
                self.processo.kill()
            inicio = time.monotonic()
            for linha in self.processo.stdout:
                m = re.match(rb"out_time_us=(\d+)", linha)
                if m and duracao:
                    fracao = min(int(m[1]) / 1e6 / duracao, 1.0)
                    passado = time.monotonic() - inicio
                    resta = passado / fracao - passado if fracao > 0.01 and passado > 3 else None
                    self.avisos.put(("progresso", fracao, resta, onde))
            codigo = self.processo.wait()
            log.seek(0)
            return codigo, log.read().decode(errors="replace").strip()


# ---------------------------------------------------------------- janela

def formatar_tempo(segundos):
    s = int(segundos)
    if s < 60:
        return T("seg", s=s)
    if s < 3600:
        return T("min_seg", m=s // 60, s=s % 60)
    return T("hora_min", h=s // 3600, m=s % 3600 // 60)


def formatar_tamanho(tamanho):
    if tamanho >= 2**30:
        texto = f"{tamanho / 2**30:.2f} GB"
    else:
        texto = f"{max(tamanho / 2**20, 0.1):.1f} MB"
    return texto if textos.atual in ("en", "zh", "zt") else texto.replace(".", ",")


def formatar_marca(marca):
    return "" if marca == "Windows" else f" {marca}"


def encurtar(nome, limite=52):
    if len(nome) <= limite:
        return nome
    return nome[:limite - 19] + "…" + nome[-18:]


class Par:
    """Um vídeo da lista e a legenda dele."""

    def __init__(self, video, legenda=None):
        self.video, self.legenda = video, legenda
        self.situacao = "na_fila"  # na_fila, unindo, item_pronto ou item_falhou
        self.erro = ""


class Janela:
    def __init__(self, raiz):
        self.raiz = raiz
        self.pares = []
        self.soltas = []  # legendas escolhidas antes de qualquer vídeo
        self.fila, self.posicao, self.ajustes = [], 0, None
        self.saida = self.trabalho = None
        config = ler_config()
        pasta = config.get("pasta_saida")
        self.pasta_saida = Path(pasta) if isinstance(pasta, str) and pasta else None
        # Vale a última escolha da pessoa; sem ela, os padrões.
        salvo = config if config.get("padroes") == VERSAO_PADROES else {}
        modo, formato = salvo.get("modo"), salvo.get("formato")
        self.modo = tk.StringVar(value=modo if modo in MODOS else MODO_PADRAO)
        self.formato = tk.StringVar(value=formato if formato in FORMATOS else FORMATO_PADRAO)
        self.escolheu_idioma = config.get("idioma") in textos.IDIOMAS
        textos.escolher(config["idioma"] if self.escolheu_idioma else textos.idioma_do_sistema())
        self.procurar_ao_abrir = tk.BooleanVar(value=config.get("atualizacoes") is not False)
        self.nova = None  # versão mais nova encontrada
        self.baixando = self.ja_procurou = False
        self.fechando = threading.Event()
        self.avisos = queue.Queue()
        self.gravar = tk.BooleanVar(value=True)
        self.faixa = tk.StringVar(value=textos.IDIOMAS[textos.atual][1])
        self.escala = max(raiz.winfo_fpixels("1i") / 96, 1)
        self.perguntando = None
        if MAC:
            self.criar_menu_mac()

        raiz.title("Unir Legendas")
        raiz.configure(bg=FUNDO)
        raiz.resizable(False, False)
        raiz.protocol("WM_DELETE_WINDOW", self.fechar)
        self.tela = None
        if self.escolheu_idioma:
            self.mostrar_principal()
        else:
            self.mostrar_inicio()
            self.salvar_config()  # não volta a aparecer, mesmo que a pessoa só feche a janela

    def criar_menu_mac(self):
        """Menu do alto da tela: sem ele, o Tk mostra os itens dele, em inglês."""
        barra = tk.Menu(self.raiz)
        barra.add_cascade(menu=tk.Menu(barra, name="apple", tearoff=False))
        self.raiz.configure(menu=barra)
        self.raiz.createcommand("::tk::mac::Quit", self.fechar)  # Cmd+Q também pergunta

    def salvar_config(self):
        try:
            salvar_config({"pasta_saida": str(self.pasta_saida) if self.pasta_saida else None,
                           "modo": self.modo.get(), "formato": self.formato.get(),
                           "idioma": textos.atual, "padroes": VERSAO_PADROES,
                           "atualizacoes": self.procurar_ao_abrir.get()})
        except OSError as e:
            messagebox.showerror(T("erro_salvar"), str(e), parent=self.raiz)

    def imagem(self, escalas):
        """Imagem no tamanho mais próximo do zoom da tela."""
        if MAC:
            try:
                return self.imagem_retina(escalas)
            except tk.TclError:
                pass  # Tk 8.6, ao rodar o script: vale a imagem comum
        escala = min(escalas, key=lambda e: abs(e - self.escala))
        return tk.PhotoImage(master=self.raiz, data=escalas[escala])

    def imagem_retina(self, escalas):
        """No Mac, a imagem de tamanho dobrado ocupa o espaço da comum e fica nítida (Tk 9)."""
        if not hasattr(self, "pasta_imagens"):
            self.pasta_imagens = tempfile.TemporaryDirectory(prefix="unir_legendas_")
        comum, dobrada = (base64.b64decode(escalas[e]) for e in (1, 2))
        largura, altura = (int.from_bytes(comum[i:i + 4], "big") for i in (16, 20))
        arquivo = Path(self.pasta_imagens.name) / f"{zlib.crc32(dobrada):08x}.png"
        arquivo.write_bytes(dobrada)
        return tk.Image("nsimage", master=self.raiz, cnf={
            "source": str(arquivo), "as": "file", "width": largura, "height": altura})

    def nova_tela(self):
        """Troca todo o conteúdo da janela, já no idioma atual."""
        if self.tela:
            self.tela.destroy()
        self.criar_estilos()
        self.tela = ttk.Frame(self.raiz, padding=self.px(22))
        self.tela.grid(sticky="nsew")
        self.tela.columnconfigure(0, minsize=self.px(580))
        return self.tela

    # ---- tela inicial

    def mostrar_inicio(self):
        """Aparece sozinha só na primeira abertura; depois, pela engrenagem."""
        px = self.px
        tela = self.nova_tela()
        topo = ttk.Frame(tela)
        topo.grid(sticky="w")
        self.icone_app = self.imagem(imagens.ICONE)
        ttk.Label(topo, image=self.icone_app).grid(row=0, column=0, rowspan=2, padx=(0, px(6)))
        ttk.Label(topo, text="Unir Legendas", font=self.f_titulo).grid(
            row=0, column=1, sticky="sw")
        ttk.Label(topo, text=T("lema"), foreground=SUAVE).grid(row=1, column=1, sticky="nw")

        cartao = ttk.Frame(tela, style="Cartao.TFrame", padding=px(16))
        cartao.grid(sticky="ew", pady=(px(18), px(8)))
        for i in (1, 2, 3):
            ttk.Label(cartao, text=str(i), style="Numero.TLabel").grid(
                row=i, column=0, sticky="nw", pady=px(4))
            ttk.Label(cartao, text=T(f"passo{i}"), style="Nome.TLabel", wraplength=px(500),
                      justify="left").grid(row=i, column=1, sticky="w", pady=px(4))
        ttk.Label(tela, text=T("privacidade"), foreground=SUAVE, font=self.f_pequena,
                  wraplength=px(575), justify="left").grid(sticky="w")

        ttk.Label(tela, text=T("idioma"), font=self.f_forte).grid(
            sticky="w", pady=(px(20), px(6)))
        linha = ttk.Frame(tela)
        linha.grid(sticky="ew")
        self.bandeiras = {c: self.imagem(imagens.BANDEIRAS[c]) for c in textos.IDIOMAS}
        for i, (codigo, (nome, _, _)) in enumerate(textos.IDIOMAS.items()):
            linha.columnconfigure(i, weight=1, uniform="idioma")
            ativo = codigo == textos.atual
            b = ttk.Button(linha, text=nome, image=self.bandeiras[codigo], compound="top",
                           style="IdiomaAtivo.TButton" if ativo else "Idioma.TButton",
                           command=lambda c=codigo: self.trocar_idioma(c))
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else px(4), 0))
        botao = ttk.Button(tela, text=T("comecar"), style="Principal.TButton",
                           command=self.comecar)
        botao.grid(sticky="e", pady=(px(22), 0))
        botao.focus_set()

    def trocar_idioma(self, codigo):
        textos.escolher(codigo)
        self.faixa.set(textos.IDIOMAS[codigo][1])
        self.salvar_config()
        self.mostrar_inicio()

    def comecar(self):
        self.mostrar_principal()

    # ---- tela principal

    def mostrar_principal(self):
        self.criar_tela()
        self.nova_escolha()
        if self.nova:
            self.mostrar_aviso()
        elif atualizador.disponivel() and not self.ja_procurou and self.procurar_ao_abrir.get():
            self.procurar_versao(lambda _: None)

    # ---- atualizações

    def em_segundo_plano(self, tarefa, ao_terminar):
        """Roda a tarefa fora da janela e entrega (resultado, erro) de volta a ela."""
        fim = queue.Queue()

        def rodar():
            try:
                fim.put((tarefa(), None))
            except Exception as e:  # a janela decide o que mostrar
                fim.put((None, e))

        def conferir():
            try:
                resultado = fim.get_nowait()
            except queue.Empty:
                self.raiz.after(150, conferir)
            else:
                ao_terminar(*resultado)

        threading.Thread(target=rodar, daemon=True).start()
        conferir()

    def procurar_versao(self, contar):
        """Procura uma versão nova; contar recebe a chave do texto com o resultado."""
        self.ja_procurou = True

        def terminou(nova, erro):
            if nova:
                self.nova = nova
                self.mostrar_aviso()
            contar("sem_conexao" if erro else "nova_versao" if nova else "atualizado")

        self.em_segundo_plano(atualizador.procurar, terminou)

    def mostrar_aviso(self):
        """Faixa discreta no topo da tela principal."""
        if not getattr(self, "aviso", None) or not self.aviso.winfo_exists():
            return  # a tela inicial está aberta; o aviso aparece depois dela
        px = self.px
        for w in self.aviso.winfo_children():
            w.destroy()
        # O botão e o link ficam presos à direita, e o texto ocupa o resto. Assim nada se move
        # quando o texto muda, o que no Windows deixava uma cópia do link desenhada na tela.
        self.botao_atualizar = ttk.Button(self.aviso, text=T("atualizar"), command=self.atualizar_app)
        self.botao_atualizar.pack(side="right", padx=px(6), pady=px(6))
        link = self.criar_link(self.aviso, T("novidades"),
                               lambda: webbrowser.open(atualizador.pagina()))
        link.configure(style="Aviso.TLabel")
        link.pack_configure(side="right", padx=(0, px(4)))
        self.texto_aviso = ttk.Label(self.aviso, text=T("nova_versao", v=self.nova.numero),
                                     style="Aviso.TLabel")
        self.texto_aviso.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        self.aviso.grid()
        self.atualizar()

    def atualizar_app(self):
        self.baixando = True
        self.atualizar()
        andamento = [0.0]

        def mostrar():
            if self.baixando:
                self.texto_aviso.configure(text=T("baixando_versao", pct=f"{andamento[0]:.0%}"))
                self.raiz.after(200, mostrar)

        def terminou(arquivo, erro):
            self.baixando = False
            if not erro:
                self.texto_aviso.configure(text=T("reiniciando"))
                self.raiz.update_idletasks()
                try:
                    atualizador.instalar(arquivo)
                except OSError as e:
                    erro = e
                else:
                    self.raiz.destroy()
                    return
            self.mostrar_aviso()
            if self.perguntar(T("erro_atualizar"), T("abrir_pagina", erro=erro)):
                webbrowser.open(atualizador.pagina())

        mostrar()
        self.em_segundo_plano(
            lambda: atualizador.baixar(self.nova, lambda f: andamento.__setitem__(0, f),
                                       self.fechando.is_set), terminou)

    def px(self, n):
        return round(n * self.escala)

    def criar_estilos(self):
        fonte = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
        if os.name == "nt":
            fonte = {"zh": "Microsoft YaHei UI", "zt": "Microsoft JhengHei UI"}.get(
                textos.atual, fonte)
        # No Mac, os tamanhos vão em pixels (negativos) e equivalem aos do Windows: em pontos,
        # o Tk 9 deixaria o texto um terço maior que o Tk 8.6.
        normal, titulo, pequena, miuda = (-13, -21, -12, -11) if MAC else (10, 16, 9, 8)
        if MAC:
            fonte = ".AppleSystemUIFont"
        self.f_normal, self.f_forte = (fonte, normal), (fonte, normal, "bold")
        self.f_titulo, self.f_pequena = (fonte, titulo, "bold"), (fonte, pequena)
        self.f_miuda, self.f_link = (fonte, miuda), (fonte, miuda, "underline")
        e = ttk.Style(self.raiz)
        e.theme_use("clam")
        e.configure(".", background=FUNDO, foreground=TEXTO, font=self.f_normal)
        # Folga à direita: algumas fontes ficam um pouco mais largas do que o medido.
        e.configure("TLabel", padding=(0, 0, self.px(8), 0))
        e.configure("Cartao.TFrame", background=CARTAO, bordercolor=BORDA,
                    relief="solid", borderwidth=1)
        e.configure("Dentro.TFrame", background=CARTAO)
        for nome, cor, f in (("Rotulo", TEXTO, self.f_forte), ("Nome", TEXTO, self.f_normal),
                             ("Vazio", SUAVE, self.f_normal), ("Dica", SUAVE, self.f_pequena)):
            e.configure(nome + ".TLabel", background=CARTAO, foreground=cor, font=f)
        e.configure("Aviso.TLabel", background="#e8effc")
        e.configure("Fundo.TCheckbutton", background=FUNDO, font=self.f_normal,
                    indicatorsize=self.px(13), focuscolor=AZUL)
        e.map("Fundo.TCheckbutton", background=[("active", FUNDO)],
              indicatorbackground=[("selected", AZUL)],
              indicatorforeground=[("selected", "white")])
        e.configure("Numero.TLabel", background=CARTAO, foreground=AZUL, font=self.f_forte,
                    padding=(0, 0, self.px(12), 0))
        e.configure("TRadiobutton", background=CARTAO, font=self.f_normal,
                    indicatorsize=self.px(13), focuscolor=AZUL)
        e.map("TRadiobutton", background=[("active", CARTAO)],
              indicatorbackground=[("selected", AZUL)],
              indicatorforeground=[("selected", "white")],
              foreground=[("disabled", SUAVE)])
        e.configure("Fundo.TRadiobutton", background=FUNDO)
        e.map("Fundo.TRadiobutton", background=[("active", FUNDO)])
        e.configure("TButton", background="#e9ecf1", bordercolor=BORDA, lightcolor="#e9ecf1",
                    darkcolor="#e9ecf1", padding=(self.px(14), self.px(6)), focuscolor=AZUL)
        e.map("TButton", background=[("disabled", "#eef0f3"), ("active", "#dce1e9")],
              foreground=[("disabled", "#8b94a1")])
        e.configure("Icone.TButton", background=FUNDO, bordercolor=FUNDO, lightcolor=FUNDO,
                    darkcolor=FUNDO, padding=self.px(5))
        e.map("Icone.TButton", background=[("disabled", FUNDO), ("active", "#dce1e9")])
        for nome, fundo, borda in (("Idioma", CARTAO, BORDA), ("IdiomaAtivo", "#e8effc", AZUL)):
            e.configure(nome + ".TButton", background=fundo, bordercolor=borda, lightcolor=fundo,
                        darkcolor=fundo, font=self.f_pequena, anchor="center", width=1,
                        padding=(self.px(2), self.px(8), self.px(2), self.px(6)))
            e.map(nome + ".TButton", background=[("active", "#dfe8fb")])
        e.configure("TEntry", bordercolor=BORDA, lightcolor="white", padding=self.px(5))
        e.map("TEntry", fieldbackground=[("readonly", "white")])
        e.configure("Treeview", background=CARTAO, fieldbackground=CARTAO, foreground=TEXTO,
                    bordercolor=BORDA, lightcolor=CARTAO, font=self.f_pequena,
                    rowheight=self.px(24))
        e.map("Treeview", background=[("selected", "#dfe8fb")],
              foreground=[("selected", TEXTO)])
        e.configure("Treeview.Heading", background="#e9ecf1", foreground=TEXTO,
                    bordercolor=BORDA, lightcolor="#e9ecf1", font=self.f_pequena)
        e.map("Treeview.Heading", background=[("active", "#e9ecf1")])
        e.configure("TNotebook", background=FUNDO, bordercolor=BORDA)
        e.configure("TNotebook.Tab", background="#e1e5eb", bordercolor=BORDA,
                    padding=(self.px(12), self.px(5)))
        e.map("TNotebook.Tab", background=[("selected", CARTAO)], lightcolor=[("selected", CARTAO)])
        e.configure("Principal.TButton", background=AZUL, foreground="white", bordercolor=AZUL,
                    lightcolor=AZUL, darkcolor=AZUL, font=self.f_forte, focuscolor="white",
                    padding=(self.px(22), self.px(9)))
        e.map("Principal.TButton",
              background=[("disabled", "#c3cad6"), ("active", AZUL_ESCURO)],
              bordercolor=[("disabled", "#c3cad6")], lightcolor=[("disabled", "#c3cad6")],
              darkcolor=[("disabled", "#c3cad6")], foreground=[("disabled", "white")])
        e.configure("Horizontal.TProgressbar", background=AZUL, troughcolor="#e1e5eb",
                    bordercolor="#e1e5eb", lightcolor=AZUL, darkcolor=AZUL,
                    thickness=self.px(10))
        e.map("TCombobox", fieldbackground=[("readonly", "white")])

    def criar_tela(self):
        px = self.px
        tela = self.nova_tela()
        topo = ttk.Frame(tela)
        topo.grid(sticky="ew", pady=(0, px(12)))
        topo.columnconfigure(0, weight=1)
        ttk.Label(topo, text="Unir Legendas", font=self.f_titulo).grid(row=0, column=0, sticky="w")
        self.icone = self.imagem(imagens.ENGRENAGEM)
        self.botao_config = ttk.Button(topo, image=self.icone, style="Icone.TButton",
                                       command=self.mostrar_config)
        self.botao_config.grid(row=0, column=1, sticky="e")

        self.aviso = tk.Frame(tela, bg="#e8effc", highlightbackground="#b9cdf5",
                              highlightthickness=1)
        self.aviso.grid(sticky="ew", pady=(0, px(10)))
        self.nome_video, self.botao_video = self.criar_seletor(
            tela, T("video"), self.pedir_videos)
        self.nome_legenda, self.botao_legenda = self.criar_seletor(
            tela, T("legenda"), self.pedir_legendas)
        self.criar_lista(tela)

        modo = ttk.Frame(tela, style="Cartao.TFrame", padding=px(14))
        modo.grid(sticky="ew", pady=(0, px(16)))
        modo.columnconfigure(0, weight=1)
        self.opcoes = []
        for linha, (chave, valor) in enumerate((("fixa", True), ("opcional", False))):
            r = ttk.Radiobutton(modo, text=T(chave), value=valor, variable=self.gravar,
                                command=self.mudou_ajuste)
            r.grid(row=linha * 2, column=0, sticky="w")
            ttk.Label(modo, text=T(chave + "_dica"), style="Dica.TLabel", wraplength=px(390),
                      justify="left").grid(
                row=linha * 2 + 1, column=0, sticky="w", padx=(px(22), 0),
                pady=(0, px(8) if linha == 0 else 0))
            self.opcoes.append(r)
        faixas = textos.faixas()
        self.caixa_idioma = ttk.Combobox(modo, values=[T(c) for c in faixas],
                                         state="readonly", width=13, font=self.f_normal)
        self.caixa_idioma.current(faixas.index(self.faixa.get()))
        self.caixa_idioma.bind("<<ComboboxSelected>>", lambda _: self.faixa.set(
            faixas[self.caixa_idioma.current()]))
        self.caixa_idioma.grid(row=2, column=1, rowspan=2, sticky="e")

        self.barra = ttk.Progressbar(tela, maximum=1.0)
        self.barra.grid(sticky="ew")
        self.situacao = ttk.Label(tela, foreground=SUAVE, wraplength=px(575), justify="left")
        self.situacao.grid(sticky="w", pady=(px(6), px(14)))

        botoes = ttk.Frame(tela)
        botoes.grid(sticky="ew")
        botoes.columnconfigure(0, weight=1)
        self.botao_pasta = ttk.Button(botoes, text=T("abrir_pasta"), command=self.abrir_pasta)
        self.botao_pasta.grid(row=0, column=0, sticky="w")
        self.botao_acao = ttk.Button(botoes, style="Principal.TButton")
        self.botao_acao.grid(row=0, column=1, sticky="e")

        self.licenca = ler_embutido("GPL-3.0.txt")
        if self.licenca:
            self.criar_rodape(tela)
        self.aviso.grid_remove()  # só agora, para a linha dela na grade não ser reaproveitada

    def criar_rodape(self, pai):
        px = self.px
        tk.Frame(pai, height=1, bg=BORDA).grid(sticky="ew", pady=(px(16), px(8)))
        rodape = ttk.Frame(pai)
        rodape.grid(sticky="w")
        ttk.Label(rodape, text=T("rodape", versao=FFMPEG_VERSAO),
                  foreground=SUAVE, font=self.f_miuda).pack(side="left")
        self.criar_link(rodape, T("codigo_fonte"), lambda: webbrowser.open(FFMPEG_FONTE))
        self.criar_link(rodape, T("licenca"), self.mostrar_licenca)

    def criar_link(self, pai, texto, comando):
        link = ttk.Label(pai, text=texto, foreground=AZUL, font=self.f_link,
                         cursor="hand2", takefocus=True)
        link.pack(side="left", padx=(self.px(10), 0))
        link.bind("<Button-1>", lambda _: comando())
        link.bind("<Return>", lambda _: comando())
        link.bind("<FocusIn>", lambda _: link.configure(foreground=TEXTO))
        link.bind("<FocusOut>", lambda _: link.configure(foreground=AZUL))
        return link

    def criar_dialogo(self, titulo):
        """Janela por cima da principal. Devolve (janela, área de conteúdo, mostrar)."""
        px = self.px
        j = tk.Toplevel(self.raiz, bg=FUNDO)
        j.withdraw()
        j.title(titulo)
        j.transient(self.raiz)

        def fechar(_=None):
            j.grab_release()
            self.raiz.focus_force()  # devolve o foco antes de sumir
            j.destroy()

        def mostrar():
            j.bind("<Escape>", fechar)
            j.protocol("WM_DELETE_WINDOW", fechar)
            j.geometry(f"+{self.raiz.winfo_rootx() + px(20)}+{self.raiz.winfo_rooty() + px(20)}")
            j.deiconify()
            j.grab_set()
            botao.focus_set()

        tela = ttk.Frame(j, padding=px(18))
        tela.pack(fill="both", expand=True)
        # O botão entra antes do resto para nunca sumir ao diminuir a janela.
        botao = ttk.Button(tela, text=T("fechar"), command=fechar)
        botao.pack(side="bottom", anchor="e", pady=(px(14), 0))
        return j, tela, mostrar

    def mostrar_config(self):
        px = self.px
        j, tela, mostrar = self.criar_dialogo(T("config"))
        j.resizable(False, False)
        abas = ttk.Notebook(tela)
        abas.pack(fill="both", expand=True)
        geral, video = (ttk.Frame(abas, padding=px(16)) for _ in range(2))
        abas.add(geral, text=T("aba_geral"))
        abas.add(video, text=T("aba_video"))

        # ---- aba geral
        ttk.Label(geral, text=T("idioma"), font=self.f_forte).pack(anchor="w")
        linha = ttk.Frame(geral)
        linha.pack(anchor="w", pady=(px(6), px(20)))
        self.bandeira_atual = self.imagem(imagens.BANDEIRAS[textos.atual])
        ttk.Label(linha, image=self.bandeira_atual).pack(side="left")
        ttk.Label(linha, text=textos.IDIOMAS[textos.atual][0]).pack(side="left", padx=px(4))

        def trocar():
            j.grab_release()
            j.destroy()
            self.mostrar_inicio()

        # Trocar o idioma refaz a tela, então espera a união terminar.
        ttk.Button(linha, text=T("trocar"), command=trocar,
                   state="disabled" if self.trabalho or self.baixando else "normal").pack(
                       side="left", padx=px(10))

        ttk.Label(geral, text=T("pasta_saida"), font=self.f_forte).pack(anchor="w")
        ttk.Label(geral, text=T("pasta_saida_dica"), foreground=SUAVE,
                  font=self.f_pequena).pack(anchor="w", pady=(px(2), px(8)))
        caminho = tk.StringVar(j)
        ttk.Entry(geral, textvariable=caminho, state="readonly", width=62,
                  font=self.f_normal).pack(fill="x")
        botoes = ttk.Frame(geral)
        botoes.pack(anchor="w", pady=(px(8), 0))

        def definir(pasta):
            self.pasta_saida = pasta
            self.salvar_config()
            mostrar_caminho()
            if not self.trabalho:  # durante uma união, vale só para a próxima
                self.nova_escolha()

        def mostrar_caminho():
            caminho.set(str(self.destino()))
            padrao.configure(state="normal" if self.pasta_saida else "disabled")

        def escolher():
            pasta = filedialog.askdirectory(parent=j, title=T("titulo_pasta"),
                                            initialdir=str(self.destino()), mustexist=True)
            if pasta:
                definir(Path(pasta))

        ttk.Button(botoes, text=T("escolher_pasta"), command=escolher).pack(side="left")
        padrao = ttk.Button(botoes, text=T("usar_downloads"), command=lambda: definir(None))
        padrao.pack(side="left", padx=(px(8), 0))
        mostrar_caminho()

        if atualizador.disponivel():
            ttk.Label(geral, text=T("atualizacoes"), font=self.f_forte).pack(
                anchor="w", pady=(px(20), px(2)))
            resultado = ttk.Label(geral, text=T("versao_app", v=versao.VERSAO), foreground=SUAVE,
                                  font=self.f_pequena)
            resultado.pack(anchor="w")
            ttk.Checkbutton(geral, text=T("procurar_ao_abrir"), variable=self.procurar_ao_abrir,
                            command=self.salvar_config, style="Fundo.TCheckbutton").pack(
                                anchor="w", pady=px(8))

            def contar(chave):
                if botao.winfo_exists():
                    botao.configure(state="normal")
                    resultado.configure(text=T(chave, v=self.nova.numero) if chave == "nova_versao"
                                        else T(chave))

            def procurar():
                botao.configure(state="disabled")
                resultado.configure(text=T("procurando"))
                self.procurar_versao(contar)

            botao = ttk.Button(geral, text=T("procurar_agora"), command=procurar,
                               state="disabled" if self.baixando else "normal")
            botao.pack(anchor="w")

        # ---- aba da legenda fixa
        for titulo, variavel, opcoes, acima in (("qualidade", self.modo, MODOS, 0),
                                                ("formato", self.formato, FORMATOS, px(18))):
            ttk.Label(video, text=T(titulo), font=self.f_forte).pack(
                anchor="w", pady=(acima, px(2)))
            for valor in opcoes:
                ttk.Radiobutton(video, text=T(valor), value=valor, variable=variavel,
                                command=self.mudou_qualidade,
                                style="Fundo.TRadiobutton").pack(
                                    anchor="w", pady=(px(4), 0))
                ttk.Label(video, text=T(valor + "_dica"), foreground=SUAVE, font=self.f_pequena,
                          wraplength=px(430), justify="left").pack(anchor="w", padx=(px(22), 0))
        ttk.Label(video, text=T("sem_placa"), foreground=SUAVE, font=self.f_pequena,
                  wraplength=px(450), justify="left").pack(anchor="w", pady=(px(12), 0))
        mostrar()

    def criar_caixa(self, pai, **opcoes):
        """Caixa de texto só de leitura, com barra de rolagem."""
        px = self.px
        rolagem = ttk.Scrollbar(pai)
        rolagem.pack(side="right", fill="y")
        caixa = tk.Text(pai, width=80, height=20, bg=CARTAO, fg=TEXTO, relief="flat",
                        borderwidth=0, highlightthickness=0, padx=px(10), pady=px(8),
                        yscrollcommand=rolagem.set, **opcoes)
        caixa.pack(side="left", fill="both", expand=True)
        rolagem.configure(command=caixa.yview)
        return caixa

    def mostrar_licenca(self):
        px = self.px
        _, tela, mostrar = self.criar_dialogo(T("licenca_titulo"))
        ttk.Label(tela, justify="left", wraplength=px(600),
                  text=T("licenca_texto_mac" if MAC else "licenca_texto",
                         versao=FFMPEG_VERSAO)).pack(anchor="w")
        links = ttk.Frame(tela)
        links.pack(anchor="w", pady=(px(8), px(12)))
        for texto, url in ((T("fonte_ffmpeg"), FFMPEG_FONTE),
                           (T("pagina_compilacao"), FFMPEG_PACOTE)):
            self.criar_link(links, texto, lambda u=url: webbrowser.open(u))
        links.winfo_children()[0].pack_configure(padx=0)

        abas = ttk.Notebook(tela)
        abas.pack(fill="both", expand=True)
        aba = ttk.Frame(abas)
        abas.add(aba, text=T("aba_licenca"))
        mono = ("Consolas", 9) if os.name == "nt" else ("DejaVu Sans Mono", 9)
        if MAC:
            mono = ("Menlo", -11)
        caixa = self.criar_caixa(aba, wrap="word", font=mono)
        caixa.insert("1.0", self.licenca)
        caixa.configure(state="disabled")

        aba = ttk.Frame(abas)
        abas.add(aba, text=T("aba_bibliotecas"))
        self.listar_bibliotecas(self.criar_caixa(aba, wrap="none", font=self.f_pequena,
                                                 cursor="arrow", spacing1=px(2), spacing3=px(2)))
        mostrar()

    def listar_bibliotecas(self, caixa):
        px = self.px
        caixa.configure(tabs=(px(150), px(350)))
        caixa.tag_configure("titulo", font=self.f_pequena + ("bold",))
        caixa.tag_configure("suave", foreground=SUAVE)
        caixa.tag_configure("link", foreground=AZUL, underline=True)
        caixa.tag_bind("link", "<Enter>", lambda _: caixa.configure(cursor="hand2"))
        caixa.tag_bind("link", "<Leave>", lambda _: caixa.configure(cursor="arrow"))
        caixa.insert("end", f"{T('biblioteca')}\t{T('versao')}\t{T('codigo_fonte')}\n", "titulo")
        for i, linha in enumerate((ler_embutido("bibliotecas.tsv") or "").splitlines()):
            nome, versao, url = linha.split("\t")
            caixa.insert("end", nome + "\t")
            caixa.insert("end", (versao or T("nao_informada")) + "\t", () if versao else "suave")
            caixa.insert("end", url.split("/")[2], ("link", f"url{i}"))
            caixa.insert("end", "\n")
            caixa.tag_bind(f"url{i}", "<Button-1>", lambda _, u=url: webbrowser.open(u))
        caixa.configure(state="disabled")

    def criar_seletor(self, pai, titulo, comando):
        px = self.px
        q = ttk.Frame(pai, style="Cartao.TFrame", padding=px(14))
        q.grid(sticky="ew", pady=(0, px(10)))
        q.columnconfigure(0, weight=1)
        ttk.Label(q, text=titulo, style="Rotulo.TLabel").grid(row=0, column=0, sticky="w")
        nome = ttk.Label(q, style="Vazio.TLabel")
        nome.grid(row=1, column=0, sticky="w", pady=(px(3), 0))
        botao = ttk.Button(q, text=T("escolher"), command=comando)
        botao.grid(row=0, column=1, rowspan=2, sticky="e", padx=(px(12), 0))
        return nome, botao

    def criar_lista(self, pai):
        """Lista dos pares, que só aparece com mais de um vídeo."""
        px = self.px
        self.quadro_lista = ttk.Frame(pai)
        self.quadro_lista.grid(sticky="ew", pady=(0, px(10)))
        self.quadro_lista.columnconfigure(0, weight=1)
        self.lista = ttk.Treeview(self.quadro_lista, columns=("video", "legenda", "situacao"),
                                  show="headings", height=4, selectmode="browse")
        # A fonte do Mac é um pouco mais larga: "Sans sous-titres" não caberia em 100.
        nomes, situacao = (225, 110) if MAC else (230, 100)
        for coluna, largura in (("video", nomes), ("legenda", nomes), ("situacao", situacao)):
            self.lista.heading(coluna, text=T(coluna), anchor="w")
            self.lista.column(coluna, width=px(largura), minwidth=px(60), anchor="w")
        self.lista.tag_configure("falta", foreground=VERMELHO)
        self.lista.tag_configure("feito", foreground=VERDE)
        self.lista.grid(row=0, column=0, sticky="ew")
        rolagem = ttk.Scrollbar(self.quadro_lista, command=self.lista.yview)
        rolagem.grid(row=0, column=1, sticky="ns")
        self.lista.configure(yscrollcommand=rolagem.set)
        ttk.Label(self.quadro_lista, text=T("dica_lista"), foreground=SUAVE,
                  font=self.f_pequena).grid(row=1, column=0, sticky="w", pady=(px(4), 0))
        self.lista.bind("<Double-1>", lambda e: self.trocar_legenda(self.lista.identify_row(e.y)))
        self.lista.bind("<Return>", lambda _: self.trocar_legenda(self.lista.focus()))

    def mostrar_par(self, i, andamento=""):
        """Atualiza uma linha da lista."""
        par = self.pares[i]
        if not par.legenda:
            texto, marca = T("sem_legenda"), "falta"
        elif par.situacao == "unindo":
            texto, marca = andamento or "…", ""
        else:
            texto = T(par.situacao)
            marca = {"item_pronto": "feito", "item_falhou": "falta"}.get(par.situacao, "")
        self.lista.item(str(i), tags=(marca,), values=(
            par.video.name, par.legenda.name if par.legenda else "", texto))

    def preencher_lista(self):
        self.lista.delete(*self.lista.get_children())
        if len(self.pares) < 2:
            self.quadro_lista.grid_remove()
            return
        for i in range(len(self.pares)):
            self.lista.insert("", "end", iid=str(i))
            self.mostrar_par(i)
        self.quadro_lista.grid()

    def destino(self):
        return self.pasta_saida or pasta_downloads()

    def situar(self, texto, cor=SUAVE):
        self.situacao.configure(text=texto, foreground=cor)

    def atualizar(self):
        """Deixa os botões e textos de acordo com o estado atual."""
        ocupado = self.trabalho is not None or self.baixando
        com_legenda = [p for p in self.pares if p.legenda]
        varios = len(self.pares) > 1
        if varios:
            video = T("varios_videos", n=len(self.pares))
            legenda = T("com_legenda", n=len(com_legenda), total=len(self.pares))
        else:
            video = encurtar(self.pares[0].video.name) if self.pares else ""
            escolhidas = [p.legenda for p in com_legenda] or self.soltas
            legenda = (T("varias_legendas", n=len(escolhidas)) if len(escolhidas) > 1
                       else encurtar(escolhidas[0].name) if escolhidas else "")
        for rotulo, texto in ((self.nome_video, video), (self.nome_legenda, legenda)):
            rotulo.configure(text=texto or T("nenhum_arquivo"),
                             style="Nome.TLabel" if texto else "Vazio.TLabel")
        for w in (self.botao_video, self.botao_legenda, *self.opcoes):
            w.configure(state="disabled" if ocupado else "normal")
        if self.gravar.get():
            self.caixa_idioma.grid_remove()
        else:
            self.caixa_idioma.grid()
            self.caixa_idioma.configure(state="disabled" if ocupado else "readonly")
        self.botao_pasta.configure(state="normal" if self.saida and not ocupado else "disabled")
        if self.nova and self.aviso.winfo_children():
            self.botao_atualizar.configure(state="disabled" if ocupado else "normal")
        if self.trabalho:
            self.botao_acao.configure(text=T("cancelar"), style="TButton",
                                      command=self.cancelar, state="normal")
        else:
            self.botao_acao.configure(text=T("unir"), style="Principal.TButton",
                                      command=self.iniciar,
                                      state="normal" if com_legenda and not ocupado
                                      else "disabled")

    def nova_escolha(self):
        self.barra.configure(value=0)
        self.preencher_lista()
        faltam = sum(not p.legenda for p in self.pares)
        if self.pares and faltam < len(self.pares):
            texto = T("tudo_certo", pasta=encurtar(str(self.destino())))
            self.situar(f"{texto}\n{T('vao_pular', n=faltam)}" if faltam else texto)
        elif self.pares:
            self.situar(T("falta_legenda"))
        elif self.soltas:
            self.situar(T("falta_video"))
        else:
            self.situar(T("escolha_ambos"))
        self.atualizar()

    def mudou_ajuste(self):
        """Com outro ajuste, o que já ficou pronto pode ser feito de novo."""
        if not self.trabalho:
            for par in self.pares:
                par.situacao = "na_fila"
            self.nova_escolha()

    def mudou_qualidade(self):
        self.salvar_config()
        self.mudou_ajuste()

    def pedir_arquivos(self, titulo, tipo, extensoes, vizinho, varios=True):
        opcoes = {"initialdir": str(vizinho.parent)} if vizinho else {}
        if MAC:
            opcoes["message"] = titulo  # lá a janela de escolha não mostra o título
        pedir = filedialog.askopenfilenames if varios else filedialog.askopenfilename
        escolha = pedir(parent=self.raiz, title=titulo,
                        filetypes=[(tipo, " ".join("*" + e for e in extensoes))], **opcoes)
        if not escolha:
            return []
        return [Path(c) for c in (escolha if varios else [escolha])]

    def vizinho(self):
        """Arquivo já escolhido, para o seletor abrir na mesma pasta."""
        if self.pares:
            return self.pares[0].video
        return self.soltas[0] if self.soltas else None

    def pedir_videos(self):
        videos = self.pedir_arquivos(T("titulo_video"), T("tipo_videos"), VIDEOS, self.vizinho())
        if videos:
            self.definir_videos(videos)

    def definir_videos(self, videos):
        # As legendas dos vídeos anteriores não servem para os novos.
        soltas, self.soltas = self.soltas, []
        self.pares = [Par(v) for v in sorted(videos, key=lambda v: v.name.lower())]
        self.saida = None
        if soltas:
            self.distribuir(soltas)
        for par in self.pares:
            par.legenda = par.legenda or sugerir_legenda(par.video)
        self.nova_escolha()

    def pedir_legendas(self):
        legendas = self.pedir_arquivos(T("titulo_legenda"), T("tipo_legendas"), LEGENDAS,
                                       self.vizinho())
        if legendas:
            self.definir_legendas(legendas)

    def definir_legendas(self, legendas):
        if self.pares:
            self.distribuir(legendas)
        else:
            self.soltas = legendas
        self.nova_escolha()

    def distribuir(self, legendas):
        """Dá a cada vídeo a legenda que combina com ele."""
        if len(self.pares) == len(legendas) == 1:  # um de cada: o nome não importa
            self.pares[0].legenda = legendas[0]
            self.pares[0].situacao = "na_fila"
            return
        for par in self.pares:
            achada = casar_legenda(par.video, legendas, por_episodio=True)
            if achada:
                par.legenda, par.situacao = achada, "na_fila"

    def trocar_legenda(self, linha):
        if self.trabalho or self.baixando or not linha:
            return
        par = self.pares[int(linha)]
        escolha = self.pedir_arquivos(f"{T('titulo_legenda')}: {par.video.name}",
                                      T("tipo_legendas"), LEGENDAS, par.legenda or par.video,
                                      varios=False)
        if escolha:
            par.legenda, par.situacao = escolha[0], "na_fila"
            self.nova_escolha()

    def iniciar(self):
        ffmpeg = achar_ffmpeg()
        if not ffmpeg:
            texto = T("sem_ffmpeg_texto", comando="winget install Gyan.FFmpeg")
            if MAC:  # só acontece ao rodar o script; o .app já traz o ffmpeg
                texto = T("sem_ffmpeg_texto", comando="brew install ffmpeg").replace(
                    "cmd", "Terminal")
            messagebox.showerror(T("sem_ffmpeg"), texto, parent=self.raiz)
            return
        destino = self.destino()
        if not self.pasta_saida:
            destino.mkdir(parents=True, exist_ok=True)
        elif not destino.is_dir():
            messagebox.showerror(T("sem_pasta"), T("sem_pasta_texto", pasta=destino),
                                 parent=self.raiz)
            return
        # O que já ficou pronto não é refeito, a menos que não sobre mais nada.
        prontos = [p for p in self.pares if p.legenda]
        self.fila = [p for p in prontos if p.situacao != "item_pronto"] or prontos
        for par in self.fila:
            par.situacao, par.erro = "na_fila", ""
        # Vale para a fila inteira, mesmo que a pessoa mexa na engrenagem no meio.
        self.ajustes = (destino, self.faixa.get(), self.gravar.get(), self.formato.get(),
                        self.modo.get())
        self.ffmpeg = ffmpeg
        self.saida = None
        self.posicao = 0
        self.barra.configure(value=0)
        self.preencher_lista()
        self.proximo()

    def proximo(self):
        """Começa o par atual da fila."""
        par = self.fila[self.posicao]
        par.situacao = "unindo"
        self.situar(self.numerar(T("preparando")))
        self.avisos = queue.Queue()
        self.trabalho = Trabalho(self.ffmpeg, par.video, par.legenda, *self.ajustes, self.avisos)
        self.trabalho.start()
        self.atualizar_linha(par)
        self.atualizar()
        self.acompanhar()

    def atualizar_linha(self, par, andamento=""):
        if len(self.pares) > 1:
            i = self.pares.index(par)
            self.mostrar_par(i, andamento)
            self.lista.see(str(i))

    def numerar(self, texto):
        """Põe "2 de 5." na frente quando há mais de um vídeo na fila."""
        if len(self.fila) < 2:
            return texto
        return T("posicao", i=self.posicao + 1, n=len(self.fila)) + texto

    def acompanhar(self):
        fim = None
        while True:
            try:
                aviso = self.avisos.get_nowait()
            except queue.Empty:
                break
            if aviso[0] == "texto":
                if not self.trabalho.cancelado.is_set():
                    self.situar(self.numerar(aviso[1]))
            elif aviso[0] != "progresso":
                fim = aviso
            elif not self.trabalho.cancelado.is_set():
                _, fracao, resta, onde = aviso
                self.barra.configure(value=(self.posicao + fracao) / len(self.fila))
                pct = f"{fracao:.0%}"
                if onde is None:
                    texto = T("unindo", pct=pct)
                elif onde:
                    texto = T("unindo_gpu", pct=pct, marca=formatar_marca(onde))
                else:
                    texto = T("unindo_cpu", pct=pct)
                if resta:
                    texto += T("faltam", tempo=formatar_tempo(resta))
                self.situar(self.numerar(texto))
                self.atualizar_linha(self.fila[self.posicao], pct)
        if not fim:
            self.raiz.after(150, self.acompanhar)
            return

        par = self.fila[self.posicao]
        par.situacao = {"pronto": "item_pronto", "erro": "item_falhou"}.get(fim[0], "na_fila")
        if fim[0] == "pronto":
            self.saida = fim[1]
        elif fim[0] == "erro":
            par.erro = fim[1]
        self.atualizar_linha(par)
        if fim[0] != "cancelado" and self.posicao + 1 < len(self.fila):
            self.posicao += 1
            self.proximo()
            return
        self.trabalho = None
        if len(self.fila) > 1:
            self.terminar_lote(fim[0] == "cancelado")
        else:
            self.terminar_um(fim)

    def terminar_um(self, fim):
        self.barra.configure(value=1 if fim[0] == "pronto" else 0)
        if fim[0] == "pronto":
            _, saida, onde, tamanho, hdr = fim
            detalhes = [formatar_tamanho(tamanho)]
            if onde is not None:
                detalhes.insert(0, T("onde_gpu", marca=formatar_marca(onde)) if onde
                                else T("onde_cpu"))
            if hdr:
                detalhes.append(T("hdr_convertido"))
            self.situar(T("pronto", detalhes=", ".join(detalhes),
                          nome=encurtar(saida.name)), VERDE)
        elif fim[0] == "cancelado":
            self.situar(T("cancelado"))
        else:
            self.situar(T("nao_deu"), VERMELHO)
        self.atualizar()
        if fim[0] == "erro":
            messagebox.showerror(T("erro_unir"), fim[1][-1200:], parent=self.raiz)

    def terminar_lote(self, cancelado):
        feitos = sum(p.situacao == "item_pronto" for p in self.fila)
        falhas = [p for p in self.fila if p.situacao == "item_falhou"]
        self.barra.configure(value=0 if cancelado else 1)
        texto = T("lote_cancelado" if cancelado else "lote_pronto", ok=feitos, n=len(self.fila))
        self.situar(texto, SUAVE if cancelado else VERMELHO if falhas else VERDE)
        self.atualizar()
        if falhas:
            # Só o fim de cada erro: é onde o ffmpeg diz o motivo.
            messagebox.showerror(T("erro_unir"), "\n\n".join(
                f"{p.video.name}\n{p.erro[-300:]}" for p in falhas[:4]), parent=self.raiz)

    def cancelar(self):
        self.situar(T("cancelando"))
        self.botao_acao.configure(state="disabled")
        self.trabalho.cancelar()

    def abrir_pasta(self):
        if os.name == "nt":
            # Abre o Explorer já com o arquivo selecionado.
            subprocess.Popen(f'explorer /select,"{self.saida}"')
        elif MAC:
            subprocess.Popen(["open", "-R", str(self.saida)])  # idem, no Finder
        else:
            subprocess.Popen(["xdg-open", str(self.saida.parent)])

    def perguntar(self, titulo, texto):
        """Pergunta de sim ou não."""
        if MAC:
            return self.perguntar_mac(titulo, texto)
        return messagebox.askyesno(titulo, texto, parent=self.raiz)

    def perguntar_mac(self, titulo, texto):
        """No idioma do app: no Mac, os botões da caixa pronta são sempre em inglês."""
        if self.perguntando:
            return False
        px, raiz, resposta = self.px, self.raiz, tk.BooleanVar(value=False)
        self.perguntando = j = tk.Toplevel(raiz, bg=FUNDO)
        j.title(titulo)
        j.transient(raiz)
        j.resizable(False, False)
        tela = ttk.Frame(j, padding=px(20))
        tela.pack()
        ttk.Label(tela, text=texto, wraplength=px(380), justify="left").pack(anchor="w")
        botoes = ttk.Frame(tela)
        botoes.pack(anchor="e", pady=(px(18), 0))

        def responder(valor):
            resposta.set(valor)
            j.destroy()

        nao = ttk.Button(botoes, text=T("nao"), command=lambda: responder(False))
        nao.pack(side="left", padx=(0, px(8)))
        ttk.Button(botoes, text=T("sim"), command=lambda: responder(True)).pack(side="left")
        j.bind("<Escape>", lambda _: responder(False))
        j.bind("<Return>", lambda _: j.focus_get().invoke())
        j.protocol("WM_DELETE_WINDOW", lambda: responder(False))
        j.geometry(f"+{raiz.winfo_rootx() + px(80)}+{raiz.winfo_rooty() + px(120)}")
        j.grab_set()
        nao.focus_set()
        raiz.wait_window(j)
        self.perguntando = None
        return resposta.get()

    def fechar(self):
        t = self.trabalho
        if t:
            if not self.perguntar(T("fechar"), T("fechar_ocupado")):
                return
            if MAC:  # lá a fila continua andando enquanto a pergunta está aberta
                t = self.trabalho
        if t:
            t.cancelar()
            t.join(5)  # dá tempo de apagar o arquivo incompleto
        self.fechando.set()
        self.raiz.destroy()


def autoteste(relatorio):
    """Confere o app empacotado sem ninguém na frente. Usado antes de publicar uma versão."""
    linhas, pasta = [], Path(tempfile.mkdtemp(prefix="autoteste ação "))
    try:
        ffmpeg = achar_ffmpeg()
        video, legenda = pasta / "Vídeo d'água [1].mp4", pasta / "legenda.srt"
        legenda.write_bytes("1\r\n00:00:00,000 --> 00:00:04,000\r\nOlá, coração!\r\n".encode("cp1252"))
        subprocess.run([ffmpeg, "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=black:s=640x360:r=25:d=4", "-f", "lavfi", "-i", "sine=d=4",
                        "-c:v", "libx264", "-c:a", "aac", str(video)],
                       check=True, stdin=subprocess.DEVNULL, creationflags=SEM_CONSOLE)
        textos.escolher("pt")
        for gravar, formato, modo in ((True, "h264", "economia"), (True, "h265", "economia"),
                                      (True, "h264", "caprichado"), (False, "h264", "rapido")):
            avisos = queue.Queue()
            t = Trabalho(ffmpeg, video, legenda, pasta, "por", gravar, formato, modo, avisos)
            t.start()
            t.join(300)
            fim = list(avisos.queue)[-1]
            assert fim[0] == "pronto", fim
            if gravar:  # o fundo é preto: só a legenda pode ter pontos claros
                quadro = subprocess.run(
                    [ffmpeg, "-loglevel", "error", "-ss", "2", "-i", str(fim[1]), "-frames:v", "1",
                     "-pix_fmt", "gray", "-f", "rawvideo", "-"], check=True, capture_output=True,
                    stdin=subprocess.DEVNULL, creationflags=SEM_CONSOLE).stdout
                assert max(quadro) > 180, "a legenda não apareceu na imagem"
            else:
                lida = subprocess.run(
                    [ffmpeg, "-loglevel", "error", "-i", str(fim[1]), "-map", "0:s", "-f", "srt", "-"],
                    check=True, capture_output=True, stdin=subprocess.DEVNULL,
                    creationflags=SEM_CONSOLE).stdout.decode("utf-8")
                assert "Olá, coração!" in lida, lida
            linhas.append(f"ok {fim[1].name} | {formato} {modo} | {fim[2]!r}")
        raiz = tk.Tk()
        janela = Janela(raiz)
        for codigo in textos.IDIOMAS:
            textos.escolher(codigo)
            janela.mostrar_inicio()
            janela.criar_tela()
            janela.nova_escolha()
            raiz.update()
        janela.nova = atualizador.Nova("9.9.9", "", 1, "")
        janela.mostrar_aviso()
        raiz.update()
        fim_aviso = janela.aviso.winfo_y() + janela.aviso.winfo_height()
        assert fim_aviso <= janela.nome_video.master.winfo_y(), "o aviso ficou escondido"
        raiz.destroy()
        assert ler_embutido("GPL-3.0.txt") and ler_embutido("bibliotecas.tsv")
        linhas.append(f"ok telas | versao {versao.VERSAO} | {versao.REPOSITORIO}")
        codigo = 0
    except Exception as e:  # o relatório precisa dizer o que falhou
        linhas.append(f"FALHOU {type(e).__name__}: {e}")
        codigo = 1
    shutil.rmtree(pasta, ignore_errors=True)
    Path(relatorio).write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return codigo


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--autoteste":
        sys.exit(autoteste(sys.argv[2]))
    if os.name == "nt":
        try:  # texto nítido em telas com zoom
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    raiz = tk.Tk()
    if os.name == "nt" and getattr(sys, "frozen", False):
        raiz.iconbitmap(default=sys.executable)
    if atualizador.disponivel():
        threading.Thread(target=atualizador.limpar, daemon=True).start()
    Janela(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
