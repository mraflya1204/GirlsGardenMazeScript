"""Where things live, from source and in the Windows exe.

From source both are the project folder. In the exe (PyInstaller, one-folder build):
  RES_DIR  read-only files shipped inside the exe folder: templates/, assets/, the default config/
  APP_DIR  the folder RAMI.exe is in: config/ (editable), logs/, unknown/, STOP, tesseract/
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
PREVIEW_DIR = APP_DIR / "preview"  # the latest picture of each screen, for the window


def migrate_config():
    """Moving from MLGG to R.A.M.I. without losing settings. An update in place keeps config/
    where it is, so this only matters for a fresh RAMI folder: if it has no settings yet and
    an old MLGG folder sits beside it, copy that folder's config files over (never deleting
    or overwriting anything). Returns a one-line note for the log, or None."""
    if (CONFIG_DIR / "settings.yaml").exists():
        return None
    for old in (APP_DIR.parent / "MLGG" / "config", APP_DIR.parent / "mlgg" / "config"):
        if old.is_dir() and old.resolve() != CONFIG_DIR.resolve() and (old / "settings.yaml").exists():
            CONFIG_DIR.mkdir(exist_ok=True)
            copied = []
            for f in sorted(old.glob("*.yaml")):
                if not (CONFIG_DIR / f.name).exists():
                    shutil.copy2(f, CONFIG_DIR / f.name)
                    copied.append(f.name)
            if copied:
                return f"settings copied from the old MLGG folder ({old}): {', '.join(copied)}"
    return None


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
