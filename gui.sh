#!/bin/sh
# Open R.A.M.I.'s window (the app in app/). Can be bound to a desktop shortcut.
# Build it once first:  cd app && npm ci && npx tauri build --no-bundle
here="$(dirname "$(readlink -f "$0")")"
bin="$here/app/src-tauri/target/release/rami"
if [ ! -x "$bin" ]; then
    echo "R.A.M.I. isn't built yet. Build it with:  cd app && npm ci && npx tauri build --no-bundle" >&2
    exit 1
fi
cd "$here" && exec "$bin"
