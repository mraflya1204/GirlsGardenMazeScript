# PyInstaller build of the Windows version: one folder with MLGG.exe (the window) and
# mlgg-bot.exe (the bot, started by the window). Run from the project folder:
#     pyinstaller windows/mlgg.spec
from pathlib import Path

root = Path(SPECPATH).parent
datas = [(str(root / "templates"), "templates"), (str(root / "config"), "config"),
         (str(root / "assets"), "assets")]
hidden = ["mlgg.game_windows", "mlgg.touch_windows", "mlgg.settings_window", "mlgg.bot", "mlgg.updater", "mlgg.version"]
excludes = ["evdev", "Xlib", "mlgg.game_linux", "mlgg.touch_linux", "matplotlib", "scipy", "pandas"]  # PIL: pytesseract needs it

gui_a = Analysis([str(root / "windows" / "mlgg_gui.py")], pathex=[str(root)], datas=datas,
                 hiddenimports=hidden, excludes=excludes)
bot_a = Analysis([str(root / "windows" / "mlgg_bot.py")], pathex=[str(root)], datas=[],
                 hiddenimports=hidden, excludes=excludes + ["tkinter"])

gui_exe = EXE(PYZ(gui_a.pure), gui_a.scripts, [], exclude_binaries=True, name="MLGG",
              console=False, upx=False, icon=str(root / "assets" / "mlgg.ico"))
bot_exe = EXE(PYZ(bot_a.pure), bot_a.scripts, [], exclude_binaries=True, name="mlgg-bot",
              console=True, upx=False, icon=str(root / "assets" / "mlgg.ico"))

COLLECT(gui_exe, gui_a.binaries, gui_a.datas, bot_exe, bot_a.binaries, bot_a.datas,
        upx=False, name="MLGG")
