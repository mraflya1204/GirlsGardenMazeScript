R.A.M.I. (Routine Automation & Maze Intelligence) - Windows
==========================================================

A bot for Muv-Luv Girls Garden X: it plays Maze Dive, the Main Quest story and Battle
Simulation for you.

IMPORTANT - read DISCLAIMER.md (in this folder) before you use R.A.M.I.
- R.A.M.I. is an unofficial personal project. It has no relation to Muv-Luv Girls
  Garden X, its developers or publishers, or EROLABS, the distributor of the game.
- Automation can break the terms of service of the game, and gives an advantage over
  players who play by hand. Your account can be suspended or banned. In some
  countries, programs like this one can be illegal.
- You use R.A.M.I. at your own risk. It comes without any warranty (MIT License,
  see LICENSE.txt). The author is not responsible for any result.

Needs
-----
Windows 10 or 11 with Microsoft Edge WebView2 (already part of Windows 11 and of an
up-to-date Windows 10; otherwise get the "Evergreen Bootstrapper" from
https://developer.microsoft.com/microsoft-edge/webview2/).

Tesseract OCR (reads relic and helper names). If there is no "tesseract" folder next
to RAMI.exe, install it from https://github.com/UB-Mannheim/tesseract/wiki into the
default folder (C:\Program Files\Tesseract-OCR); R.A.M.I. finds it there.

Run
---
1. Start the game in WINDOWED mode. The bot was made for the game's inside at
   1920x1002 (or the same shape, smaller): it resizes the game window to that
   shape when it starts (turn off with fit_game_window: false in
   config\settings.yaml).
2. Open RAMI.exe, put it beside the game (not on top of it: the bot pauses rather
   than click another window), go to any Maze Dive screen and press Start.
3. Control (Automatic | Cursor, beside the Stop button; applies at the next Start):
   Automatic - (the default) the bot presses the game by touch: your mouse and
               the window you work in are left alone. If another window covers a
               spot, the game is brought up for that moment without taking the
               focus. Needs Windows 8 or newer. The mouse is the fallback: if touch
               can't work, or stops working, the log says so and the cursor is used.
   Cursor    - the bot moves the real mouse pointer: don't use the mouse meanwhile.

Stop: the Stop button, End (or the key set in Settings) while the game is the active
window, or stop.bat.

Settings (relics, shop, support units, floor step): the Settings tab, or the files
in config\. Changes apply from the next Start.

Logs: one file per session in logs\ (named by start time; the newest 50 are kept),
shown in the Log and History tabs. Screens the bot didn't know: unknown\.

Updates: when a newer version is on GitHub, R.A.M.I. shows "Update vX" at the top.
Click it (with the bot stopped): R.A.M.I. downloads it, checks it, closes, installs it
and opens again. Your config\, logs\ and unknown\ are kept, and the downloaded zip
is deleted. Turn the check off with check_updates: false in config\settings.yaml.

Moving from MLGG (the old name): "Update to vX" in MLGG installs R.A.M.I. in the
same folder, keeps your settings and reopens as RAMI.exe. MLGG.exe is then removed,
so point any shortcut at RAMI.exe. If you unzip R.A.M.I. into a new RAMI folder
next to your old MLGG folder instead, it copies the old settings on first start.

If clicks do nothing: if the game runs as administrator, run RAMI.exe as
administrator too (Windows blocks input from a normal program to an elevated one).
