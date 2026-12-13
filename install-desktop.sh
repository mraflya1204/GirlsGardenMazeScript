#!/bin/sh
# Adds R.A.M.I. to the app menu and gives its window the R.A.M.I. name and icon in the taskbar
# (KDE, GNOME, …): a .desktop entry and the icon, for this user only. Typing "rami" (no dots)
# finds it too (Keywords). Run it again after moving or renaming this folder.
# Remove: delete rami.desktop and rami.png from the two
# folders below.
here="$(dirname "$(readlink -f "$0")")"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$data/applications" "$data/icons/hicolor/256x256/apps"
cp "$here/assets/logo.png" "$data/icons/hicolor/256x256/apps/rami.png"
cat > "$data/applications/rami.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=R.A.M.I.
GenericName=Routine Automation & Maze Intelligence
Comment=Maze Dive bot for Muv-Luv Girls Garden X
Keywords=RAMI;rami;Maze Dive;Muv-Luv;Girls Garden;MLGG;bot;
Exec="$here/gui.sh"
Icon=rami
Terminal=false
Categories=Game;
StartupWMClass=Rami
DESKTOP
command -v update-desktop-database >/dev/null && update-desktop-database "$data/applications" 2>/dev/null
echo "Added: $data/applications/rami.desktop"
