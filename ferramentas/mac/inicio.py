"""Primeiro código a rodar no .app: diz onde estão os arquivos embutidos e abre a janela."""
import sys
import traceback
from pathlib import Path

RECURSOS = Path(sys.executable).resolve().parents[1] / "Resources"
sys.frozen = True
sys._MEIPASS = str(RECURSOS)  # mesmo nome que o PyInstaller usa no Windows

try:
    import unir_legendas_app
    unir_legendas_app.main()
except Exception:
    # Sem terminal, um erro ao abrir sumiria sem deixar rastro.
    registro = Path.home() / "Library" / "Logs" / "Unir Legendas.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    registro.write_text(traceback.format_exc(), encoding="utf-8")
    raise
