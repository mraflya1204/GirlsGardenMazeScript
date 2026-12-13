"""Where things live, from source and in the Windows exe.

From source both are the project folder. In the exe (PyInstaller, one-folder build):
  RES_DIR  read-only files shipped inside the exe folder: templates/, assets/, the default config/
  APP_DIR  the folder MLGG.exe is in: config/ (editable), logs/, unknown/, STOP, tesseract/
"""
import shutil
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
if FROZEN:
    RES_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    APP_DIR = Path(sys.executable).resolve().parent
else:
    RES_DIR = APP_DIR = Path(__file__).resolve().parent.parent

TEMPLATE_DIR = RES_DIR / "templates"
ASSET_DIR = RES_DIR / "assets"  # logo / window icon
CONFIG_DIR = APP_DIR / "config"
LOG_DIR = APP_DIR / "logs"
UNKNOWN_DIR = APP_DIR / "unknown"
STOP_FILE = APP_DIR / "STOP"


def ensure_config():
    """First start of the exe: copy the default config next to it, so it can be edited."""
    if FROZEN:
        CONFIG_DIR.mkdir(exist_ok=True)
        for f in (RES_DIR / "config").glob("*.yaml"):
            if not (CONFIG_DIR / f.name).exists():
                shutil.copy(f, CONFIG_DIR / f.name)


def setup_tesseract():
    """Point pytesseract at a Tesseract shipped next to the exe, or the usual Windows install."""
    if sys.platform != "win32":
        return
    import os
    import pytesseract
    for exe in (APP_DIR / "tesseract" / "tesseract.exe",
                Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe"):
        if exe.exists():
            pytesseract.pytesseract.tesseract_cmd = str(exe)
            os.environ.setdefault("TESSDATA_PREFIX", str(exe.parent / "tessdata"))
            return
