MLGG Maze Dive bot - Windows
============================

Plays Maze Dive in Muv-Luv Girls Garden X on its own, run after run.

Needs
-----
Tesseract OCR (reads relic and helper names). If there is no "tesseract" folder next
to MLGG.exe, install it from https://github.com/UB-Mannheim/tesseract/wiki into the
default folder (C:\Program Files\Tesseract-OCR); MLGG finds it there.

Run
---
1. Start the game in WINDOWED mode. The bot was made for the game's inside at
   1920x1002 (or the same shape, smaller): it resizes the game window to that
   shape when it starts (turn off with fit_game_window: false in
   config\settings.yaml).
2. Open MLGG.exe, put it beside the game (not on top of it: the bot pauses rather
   than click another window), go to any Maze Dive screen and press Start.
3. Control (the switch beside Dry run; applies at the next Start):
   Automatic - (the default) the bot presses the game by touch: your mouse and
               the window you work in are left alone. If another window covers a
               spot, the game is brought up for that moment without taking the
               focus. Needs Windows 8 or newer. The mouse is the fallback: if touch
               can't work, or stops working, the log says so and the cursor is used.
   Cursor    - the bot moves the real mouse pointer: don't use the mouse meanwhile.

Stop: the Stop button, End while the game is the active window, or stop.bat.

Settings (relics, shop, support units, floor step): the Settings button, or the
files in config\. Changes apply from the next Start.

Logs: logs\bot.log. Screens the bot didn't know: unknown\ (the Screenshots link).

Updates: when a newer version is on GitHub, MLGG shows "Update to vX" at the top.
Click it (with the bot stopped): MLGG downloads it, checks it, closes, installs it
and opens again. Your config\, logs\ and unknown\ are kept, and the downloaded zip
is deleted. Turn the check off with check_updates: false in config\settings.yaml.

If clicks do nothing: if the game runs as administrator, run MLGG.exe as
administrator too (Windows blocks input from a normal program to an elevated one).
