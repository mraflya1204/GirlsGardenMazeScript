"""rami-bot.exe: the bot itself. RAMI.exe (the window) starts it, and asks it for the settings
(rami-bot.exe config get | set) and updates (rami-bot.exe update check | install). It can
also be run on its own from a terminal:  rami-bot.exe  or  rami-bot.exe --dry-run"""
from rami.__main__ import main

if __name__ == "__main__":
    main()
