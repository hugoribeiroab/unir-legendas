#!/bin/bash
# Gera o app do chip deste Mac em dist/. Rode depois de ferramentas/preparar.py.
# Precisa do Python 3.13. Os nomes dos .zip são fixos: o app procura por eles ao se atualizar.
set -euo pipefail
cd "$(dirname "$0")/.."

case "$(uname -m)" in
    arm64) chip=arm64 zip=Unir-Legendas-Mac-Apple-Silicon.zip ;;
    x86_64) chip=x86_64 zip=Unir-Legendas-Mac-Intel.zip ;;
    *) echo "Chip desconhecido: $(uname -m)" >&2; exit 1 ;;
esac

python3.13 -m venv build/venv-mac
build/venv-mac/bin/python -m pip install --quiet --disable-pip-version-check \
    zstandard==0.26.0 ziglang==0.17.1
mkdir -p dist
build/venv-mac/bin/python ferramentas/mac/montar.py "$chip" dist
codesign --verify --deep --strict "dist/Unir Legendas.app"
rm -f "dist/$zip"
ditto -c -k --keepParent "dist/Unir Legendas.app" "dist/$zip"
echo "dist/$zip"
