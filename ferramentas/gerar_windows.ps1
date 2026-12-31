# Gera dist\Unir Legendas.exe. Rode na pasta principal, depois de ferramentas/preparar.py.
$ErrorActionPreference = "Stop"
$zip = "ffmpeg-9.0.2-essentials_build.zip"
$soma = "60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba"
if (-not (Test-Path ffmpeg.exe)) {
    curl.exe -fsSL -o $zip "https://github.com/GyanD/codexffmpeg/releases/download/9.0.2/$zip"
    if ($LASTEXITCODE) { throw "Falha ao baixar o ffmpeg" }
    if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $soma) { throw "O ffmpeg baixado nao confere" }
    Expand-Archive $zip ffmpeg-tmp
    Copy-Item ffmpeg-tmp\*\bin\ffmpeg.exe ffmpeg.exe
}
python -m pip install --disable-pip-version-check pyinstaller==6.22.3
if ($LASTEXITCODE) { throw "Falha ao instalar o PyInstaller" }
python -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name "Unir Legendas" `
    --icon icone.ico --version-file versao-windows.txt --add-binary "ffmpeg.exe;." `
    --add-data "GPL-3.0.txt;." --add-data "bibliotecas.tsv;." unir_legendas_app.py
if ($LASTEXITCODE) { throw "Falha ao gerar o app" }
