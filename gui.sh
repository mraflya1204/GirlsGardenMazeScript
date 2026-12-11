#!/bin/sh
# Open the bot's window (Start / Stop / live log). Can be bound to a desktop shortcut.
cd "$(dirname "$(readlink -f "$0")")" && exec .venv/bin/python -m mlgg.gui
