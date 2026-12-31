"""Preenche a versão antes de gerar o app. Uso: python ferramentas/preparar.py 2.0.0 dono/nome"""
import re
import sys
from pathlib import Path

numero, repositorio = sys.argv[1].lstrip("v"), sys.argv[2]
if not re.fullmatch(r"\d+\.\d+\.\d+", numero):
    sys.exit(f"Versão inválida: {numero}. Use três números, como 2.0.1.")
if not re.fullmatch(r"[\w.-]+/[\w.-]+", repositorio):
    sys.exit(f"Repositório inválido: {repositorio}")

raiz = Path(__file__).resolve().parent.parent
arquivo = raiz / "versao.py"
texto = arquivo.read_text(encoding="utf-8")
texto = re.sub(r'^VERSAO = ".*"', f'VERSAO = "{numero}"', texto, flags=re.M)
texto = re.sub(r'^REPOSITORIO = "[^"]*"', f'REPOSITORIO = "{repositorio}"', texto, flags=re.M)
arquivo.write_text(texto, encoding="utf-8")

partes = ",".join(numero.split(".")) + ",0"
(raiz / "versao-windows.txt").write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({partes}), prodvers=({partes})),
  kids=[StringFileInfo([StringTable('041604B0', [
          StringStruct('FileDescription', 'Unir Legendas'),
          StringStruct('FileVersion', '{numero}'),
          StringStruct('ProductName', 'Unir Legendas'),
          StringStruct('ProductVersion', '{numero}'),
          StringStruct('OriginalFilename', 'Unir Legendas.exe')])]),
        VarFileInfo([VarStruct('Translation', [0x416, 1200])])])
""", encoding="utf-8")
print(f"versão {numero}, {repositorio}")
