#!/bin/sh
# Bind this to a keyboard shortcut (KDE: System Settings → Keyboard → Shortcuts →
# Add New → Command or Script). The bot checks for this file several times a second.
touch "$(dirname "$(readlink -f "$0")")/STOP"
