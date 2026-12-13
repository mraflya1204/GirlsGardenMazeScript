# PyInstaller build of the Windows version: one folder with RAMI.exe (the window) and
# rami-bot.exe (the bot, started by the window). Run from the project folder:
#     pyinstaller windows/rami.spec
from pathlib import Path

root = Path(SPECPATH).parent
datas = [(str(root / "templates"), "templates"), (str(root / "config"), "config"),
         (str(root / "assets"), "assets")]
hidden = ["rami.game_windows", "rami.touch_windows", "rami.settings_window", "rami.bot", "rami.updater", "rami.version"]
excludes = ["evdev", "Xlib", "rami.game_linux", "rami.touch_linux", "matplotlib", "scipy", "pandas"]  # PIL: pytesseract needs it

gui_a = Analysis([str(root / "windows" / "rami_gui.py")], pathex=[str(root)], datas=datas,
                 hiddenimports=hidden, excludes=excludes)
bot_a = Analysis([str(root / "windows" / "rami_bot.py")], pathex=[str(root)], datas=[],
                 hiddenimports=hidden, excludes=excludes + ["tkinter"])

gui_exe = EXE(PYZ(gui_a.pure), gui_a.scripts, [], exclude_binaries=True, name="RAMI",
              console=False, upx=False, icon=str(root / "assets" / "rami.ico"))
bot_exe = EXE(PYZ(bot_a.pure), bot_a.scripts, [], exclude_binaries=True, name="rami-bot",
              console=True, upx=False, icon=str(root / "assets" / "rami.ico"))

COLLECT(gui_exe, gui_a.binaries, gui_a.datas, bot_exe, bot_a.binaries, bot_a.datas,
        upx=False, name="RAMI")
