# PyInstaller build of the bot for Windows: rami-bot.exe and its _internal\ folder. The window,
# RAMI.exe, is the Tauri app in app\ (windows\build.bat builds both into dist\RAMI). Run from
# the project folder:
#     pyinstaller windows/rami.spec
from pathlib import Path

root = Path(SPECPATH).parent
datas = [(str(root / "templates"), "templates"), (str(root / "config"), "config"),
         (str(root / "assets"), "assets")]
hidden = ["rami.game_windows", "rami.touch_windows", "rami.config", "rami.bot", "rami.updater", "rami.version"]
excludes = ["evdev", "Xlib", "rami.game_linux", "rami.touch_linux", "matplotlib", "scipy", "pandas",
            "tkinter"]  # PIL stays: pytesseract needs it

bot_a = Analysis([str(root / "windows" / "rami_bot.py")], pathex=[str(root)], datas=datas,
                 hiddenimports=hidden, excludes=excludes)
bot_exe = EXE(PYZ(bot_a.pure), bot_a.scripts, [], exclude_binaries=True, name="rami-bot",
              console=True, upx=False, icon=str(root / "assets" / "rami.ico"))

COLLECT(bot_exe, bot_a.binaries, bot_a.datas, upx=False, name="RAMI")
