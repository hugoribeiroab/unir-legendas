#!/usr/bin/env python3
"""Monta o Unir Legendas.app para um chip. É chamado por ferramentas/gerar_mac.sh.

Uso: python montar.py arm64|x86_64 pasta_de_saida

O app leva tudo dentro: Python 3.13 e Tk 9 (conda-forge), ffmpeg (Jellyfin) e certificados
(certifi), com versão e soma fixas. O PyInstaller não serve aqui: ele usaria o Tk 8.6, que
desenha a engrenagem e as bandeiras borradas em telas Retina.
"""
import hashlib
import io
import os
import plistlib
import py_compile
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import zstandard

AQUI = Path(__file__).resolve().parent
PROJETO = AQUI.parents[1]
GUARDADOS = PROJETO / "build" / "downloads-mac"
MACOS_MINIMO = "12.0"  # exigência do ffmpeg
NOME = "Unir Legendas"
MODULOS = ("unir_legendas_app.py", "atualizador.py", "versao.py", "textos.py", "imagens.py")

CONDA = "https://conda.anaconda.org/conda-forge/"
PACOTES = {
    "arm64": (
        ("osx-arm64/python-3.13.18-h7ab1b9b_101_cp313.conda",
         "132c882d488b6db48d3e4221b82561c562e11be355bba4225000df6e2d0585ec"),
        ("osx-arm64/libpython-3.13.18-h356d4a8_101_cp313.conda",
         "7b93f71d205f97a2fc9e701b9a35a12791cd69060d650f92171ddcc6cba271ea"),
        ("osx-arm64/libtcl-9.0.4-hbeba79b_2.conda",
         "f756e815640d1b33554cdd2dfacf875936d1896e9e5c991a28d3f8db18a1f0f9"),
        ("osx-arm64/libtk-9.0.4-hbeba79b_2.conda",
         "af7da81cf8ae866159625bdf2b1351995b156db34c636e7f62f3e930142f4717"),
        ("osx-arm64/libtommath-1.3.0-h74c22ad_3.conda",
         "6b61dcb6a2a1340eca4c5d76a9b06b043cb59fee3703e081db592419a529acfc"),
        ("osx-arm64/libzlib-1.3.2-hd9a3630_4.conda",
         "0e4f1c06ab6a229b88e87ae0bb0359303cd6ee0d61e26bdeb93fd63e4c321d6e"),
        ("osx-arm64/openssl-3.5.10-hbc83236_0.conda",
         "f0505bc05209132b50f7256f3c8a379748fcbe5b0d22bf5c7b08825adca28322"),
    ),
    "x86_64": (
        ("osx-64/python-3.13.18-hb2b8c3f_101_cp313.conda",
         "a97e0cbeb33dae412685f590bf969ce9d7f88f2bf43dff6502199da9d2547920"),
        ("osx-64/libpython-3.13.18-h2aeb2e1_101_cp313.conda",
         "fcac207d2fd4756ee86147aeb0cc617ebcd7932a2b069b715a97d0a8dff0edf5"),
        ("osx-64/libtcl-9.0.4-ha6c374e_2.conda",
         "61f77e655b106a7a08bb9881679ee7e083af4546a4edd63e16120dd5d4748b34"),
        ("osx-64/libtk-9.0.4-ha6c374e_2.conda",
         "9607cae515e9a621dc32f0a6dcd2bc26f129046e8948c370a21dfc6a8b6adcc1"),
        ("osx-64/libtommath-1.3.0-had63097_3.conda",
         "742f64cbaee76f002330b316fcf8d4202a6669f9ad7b75530298a28a3096c11c"),
        ("osx-64/libzlib-1.3.2-ha1762fc_4.conda",
         "6251fd09aed83011533d5ad3aa5ea3734a4f6bf930284129bc95c7963cb45e05"),
        ("osx-64/openssl-3.5.10-hcf23c39_0.conda",
         "b97cefd33152d7d6b5444a7a2fd0a35f9199168cbf5a81fed21bffdd18e24ec2"),
    ),
}
JELLYFIN = ("https://github.com/jellyfin/jellyfin-ffmpeg/releases/download/v8.1.4-1/"
            "jellyfin-ffmpeg_8.1.4-1_portable_")
FFMPEG = {
    "arm64": (JELLYFIN + "macarm64-gpl.tar.xz",
              "351dd6c83ddf1645faf00e837160ee8f63f64b34722baf593aa10c84c6471d7f"),
    "x86_64": (JELLYFIN + "mac64-gpl.tar.xz",
               "e91cdda8946919856b37df984298dedd7ef5ee41ab1f763236179af131e23cb5"),
}
CERTIFI = ("https://files.pythonhosted.org/packages/6d/39/"
           "5eec3296860b94ac20bb8ed807725b88f6adfab3f343df592afd975f5f86/"
           "certifi-2026.11.20-py3-none-any.whl",
           "7422df25243767b9877031a2248cb14d09ddac9beee846f4cef3d5c9191d488f")
# Fontes da ponte entre o Python e o Tk: a que vem pronta só serve para o Tk 8.6.
FONTES = (
    ("python/cpython", "v3.13.18", "0d4bd512fc429e3d4eacdd113c975e161f21644d", "Modules"),
    ("tcltk/tcl", "core-9-0-4", "b68a376288c31fda7ec6b0ff8c41d33e39be095f",
     "generic libtommath"),
    ("tcltk/tk", "core-9-0-4", "584f8fcf62c320d7c341e77171188cb4d79c3725", "generic xlib"),
)
BIBLIOTECAS = ("libpython3.13.dylib", "libtcl9.0.dylib", "libtcl9tk9.0.dylib",
               "libtommath.1.dylib", "libz.1.dylib", "libssl.3.dylib", "libcrypto.3.dylib")
# Partes do Python que o app não usa. Os módulos ligados a outras bibliotecas ficam de fora.
SEM_MODULOS = ("_tkinter", "_test", "_xxtest", "_ctypes", "xx", "_hashlib", "_sqlite3",
               "_curses", "_dbm", "_bz2", "_lzma", "_decimal", "pyexpat", "readline",
               "_elementtree")
SEM_PASTAS = {"test", "idlelib", "ensurepip", "site-packages", "turtledemo", "pydoc_data",
              "lib-dynload", "config-3.13-darwin", "__pycache__", "sqlite3", "curses", "dbm",
              "unittest", "venv", "_pyrepl", "ctypes"}


def baixar(url, soma):
    arquivo = GUARDADOS / url.rsplit("/", 1)[1]
    if not arquivo.is_file():
        GUARDADOS.mkdir(parents=True, exist_ok=True)
        print("Baixando", arquivo.name, flush=True)
        with urllib.request.urlopen(url) as r:
            arquivo.write_bytes(r.read())
    dados = arquivo.read_bytes()
    if hashlib.sha256(dados).hexdigest() != soma:
        arquivo.unlink()
        sys.exit(f"O arquivo baixado não confere: {arquivo.name}")
    return dados


def baixar_fontes():
    pastas = []
    for repositorio, versao, commit, partes in FONTES:
        pasta = GUARDADOS / f"{repositorio.split('/')[1]}-{versao}"
        if not pasta.is_dir():
            subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth",
                            "1", "-b", versao, "--sparse", "--filter=blob:none",
                            f"https://github.com/{repositorio}", str(pasta)], check=True)
        baixado = subprocess.run(["git", "-C", str(pasta), "rev-parse", "HEAD"], check=True,
                                 capture_output=True, text=True).stdout.strip()
        if baixado != commit:
            sys.exit(f"O código-fonte baixado não confere: {repositorio}")
        subprocess.run(["git", "-C", str(pasta), "sparse-checkout", "set", *partes.split()],
                       check=True)
        pastas.append(pasta)
    return pastas


def extrair_base(chip, pasta):
    for nome, soma in PACOTES[chip]:
        with zipfile.ZipFile(io.BytesIO(baixar(CONDA + nome, soma))) as z:
            parte = next(n for n in z.namelist() if n.startswith("pkg-"))
            with z.open(parte) as f, tarfile.open(
                    fileobj=zstandard.ZstdDecompressor().stream_reader(f), mode="r|") as t:
                t.extractall(pasta, filter="tar")


def compactar(destino, arquivos):
    """Zip sem compressão com os .pyc: [(caminho do .py, nome dentro do zip)]."""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_STORED) as z, \
            tempfile.TemporaryDirectory() as tmp:
        for origem, nome in arquivos:
            pyc = Path(tmp) / "m.pyc"
            py_compile.compile(str(origem), cfile=str(pyc), dfile=nome, doraise=True,
                               invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
            z.writestr(zipfile.ZipInfo(nome + "c"), pyc.read_bytes())


def modulos_python(lib):
    for f in sorted(lib.rglob("*.py")):
        rel = f.relative_to(lib)
        if not SEM_PASTAS & set(rel.parts) and not rel.name.startswith("_sysconfigdata"):
            yield f, rel.as_posix()


def compilar(chip, destino, *opcoes):
    """O zig traz os cabeçalhos do macOS: não é preciso ter o Xcode."""
    alvo = {"arm64": "aarch64", "x86_64": "x86_64"}[chip] + f"-macos.{MACOS_MINIMO}"
    subprocess.run([sys.executable, "-m", "ziglang", "cc", "-target", alvo, "-O2", "-s", "-w",
                    "-Wl,-headerpad,0x4000", *map(str, opcoes), "-o", str(destino)], check=True)


def compilar_tudo(chip, base, lancador, tkinter):
    cabecalhos = base / "include/python3.13"
    compilar(chip, lancador, f"-I{cabecalhos}", AQUI / "lancador.c", f"-L{base / 'lib'}",
             "-lpython3.13", "-Wl,-rpath,@executable_path/../Frameworks")
    python, tcl, tk = baixar_fontes()
    inclui = (cabecalhos, cabecalhos / "internal", python / "Modules", tcl / "generic",
              tcl / "libtommath", tk / "generic", tk / "xlib")
    compilar(chip, tkinter, "-shared", "-DMAC_OSX_TK", "-DWITH_APPINIT=1",
             "-DPy_BUILD_CORE_MODULE", "-DTCL_WITH_EXTERNAL_TOMMATH",
             *(f"-I{p}" for p in inclui), python / "Modules/_tkinter.c",
             python / "Modules/tkappinit.c", f"-L{base / 'lib'}", "-ltcl9.0", "-ltcl9tk9.0",
             "-ltommath", "-Wl,-undefined,dynamic_lookup", "-Wl,-rpath,@loader_path/../../",
             # Sem isto, o arquivo guardaria o caminho da pasta em que foi compilado.
             f"-ffile-prefix-map={GUARDADOS}=.", "-Wl,-install_name,@rpath/_tkinter.so")


def ler_versao():
    valores = {}
    exec((PROJETO / "versao.py").read_text(encoding="utf-8"), valores)
    return valores["VERSAO"]


def montar(chip, saida):
    app = Path(saida) / f"{NOME}.app"
    if app.exists():
        shutil.rmtree(app)
    conteudo = app / "Contents"
    executaveis, bibliotecas, recursos = (
        conteudo / p for p in ("MacOS", "Frameworks", "Resources"))
    modulos = bibliotecas / "python/modulos"
    for p in (executaveis, modulos, recursos / "lib"):
        p.mkdir(parents=True)

    with tempfile.TemporaryDirectory() as t:
        base = Path(t)
        extrair_base(chip, base)
        lib = base / "lib"
        for b in BIBLIOTECAS:
            shutil.copyfile((lib / b).resolve(), bibliotecas / b)
        for so in sorted((lib / "python3.13/lib-dynload").glob("*.so")):
            if not so.name.startswith(SEM_MODULOS):
                shutil.copyfile(so, modulos / so.name)
        compactar(recursos / "python.zip", modulos_python(lib / "python3.13"))
        for p in ("tcl9.0", "tcl9", "tk9.0"):
            shutil.copytree(lib / p, recursos / "lib" / p,
                            ignore=shutil.ignore_patterns("demos", "*.c", "tcltest*"))
        shutil.copytree(AQUI / "licencas", recursos / "licencas")
        shutil.copyfile(lib / "python3.13/LICENSE.txt", recursos / "licencas/Python.txt")
        compilar_tudo(chip, base, executaveis / NOME, modulos / "_tkinter.so")

    with tarfile.open(fileobj=io.BytesIO(baixar(*FFMPEG[chip])), mode="r:xz") as t:
        (executaveis / "ffmpeg").write_bytes(t.extractfile("ffmpeg").read())
    with zipfile.ZipFile(io.BytesIO(baixar(*CERTIFI))) as z:
        (recursos / "cacert.pem").write_bytes(z.read("certifi/cacert.pem"))
        licenca = next(n for n in z.namelist() if n.endswith("LICENSE"))
        (recursos / "licencas/certifi.txt").write_bytes(z.read(licenca))
    for f in (*executaveis.iterdir(), *bibliotecas.rglob("*")):
        f.chmod(0o755)

    compactar(recursos / "app.zip", [(AQUI / "inicio.py", "inicio.py")]
              + [(PROJETO / f, f) for f in MODULOS])
    shutil.copyfile(PROJETO / "GPL-3.0.txt", recursos / "GPL-3.0.txt")
    linhas = (PROJETO / "bibliotecas-mac.tsv").read_text(encoding="utf-8").splitlines(True)
    (recursos / "bibliotecas.tsv").write_text("".join(  # a Ne10 só entra no ffmpeg arm64
        x for x in linhas if chip == "arm64" or not x.startswith("Ne10\t")), encoding="utf-8")
    shutil.copyfile(PROJETO / "icone.icns", recursos / "icone.icns")

    versao = ler_versao()
    (conteudo / "PkgInfo").write_text("APPL????")
    with open(conteudo / "Info.plist", "wb") as f:
        plistlib.dump({
            "CFBundleName": NOME, "CFBundleDisplayName": NOME, "CFBundleExecutable": NOME,
            "CFBundleIdentifier": "app.unirlegendas", "CFBundleIconFile": "icone",
            "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0",
            "CFBundleShortVersionString": versao, "CFBundleVersion": versao,
            "CFBundleDevelopmentRegion": "en",
            # Sem isso, os botões das janelas do sistema (Abrir, Cancelar) ficam em inglês.
            "CFBundleLocalizations": ["pt-BR", "de", "en", "es", "fr", "ru", "zh-Hans", "zh-Hant"],
            "LSMinimumSystemVersion": MACOS_MINIMO, "LSArchitecturePriority": [chip],
            "LSApplicationCategoryType": "public.app-category.video",
            "NSHighResolutionCapable": True,
            # As cores do app são claras: assim a barra e as janelas do sistema combinam.
            "NSRequiresAquaSystemAppearance": True,
        }, f)
    assinar(app)
    print("Pronto:", app)


def assinar(app):
    """Assinatura local: sem conta de desenvolvedor da Apple, não há notarização."""
    if sys.platform != "darwin":  # RCODESIGN permite montar num Linux, para testes
        subprocess.run([os.environ["RCODESIGN"], "sign", str(app)], check=True)
        return
    # De dentro para fora: primeiro cada biblioteca e programa, depois o pacote inteiro.
    dentro = [f for p in ("Frameworks", "MacOS") for f in (app / "Contents" / p).rglob("*")
              if f.is_file() and f.name != NOME]
    subprocess.run(["codesign", "--force", "-s", "-", *map(str, dentro)], check=True)
    subprocess.run(["codesign", "--force", "--deep", "-s", "-", str(app)], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in PACOTES:
        sys.exit(__doc__)
    if sys.version_info[:2] != (3, 13):
        sys.exit("Use o Python 3.13: o código compilado precisa ser da mesma versão do app.")
    montar(sys.argv[1], sys.argv[2])
