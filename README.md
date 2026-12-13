# R.A.M.I. — Routine Automation & Maze Intelligence

A Maze Dive bot for Muv-Luv Girls Garden X: plays Maze Dive on its own, run after run, until you
press the stop key.

## Run

**With a window** (Start / Stop buttons, live log, current screen, runs and Ore earned):

```sh
./gui.sh                            # or: .venv/bin/python -m rami.gui
```

`./install-desktop.sh` adds R.A.M.I. to the app menu, with its name and icon in the taskbar
(run it again after moving the folder).

Keep the window beside the game, not on top of it: if it covers the game, the bot pauses
rather than click it. Each session (Start → stop) is saved as its own file in `logs/`, named by
its start time (`logs/2026-12-14_01-10-17.log`, `…_dry.log` for dry runs); the newest 50 are
kept (`log_keep` in `config/settings.yaml`). The single `logs/bot.log` from before R.A.M.I. is left
as it was.

**From a terminal:**

```sh
.venv/bin/python -m rami            # play
.venv/bin/python -m rami --dry-run  # only watch and log what it would click
```

Start it from any Maze Dive screen.

**Control** (Automatic | Cursor beside the Stop button, or `input_mode` in `config/settings.yaml`; applies at the next Start):

- **Automatic** (the default): the bot presses the game by touch and leaves your mouse alone,
  so you can use the PC meanwhile. The spots it presses must be visible: on Linux the bot pauses
  while another window covers one; on Windows it briefly brings the game up without taking the
  focus. The mouse is the fallback: if touch can't work on the PC, or stops working during a run,
  the bot says so in the log and uses the cursor.
- **Cursor**: the bot moves your real mouse pointer, so don't use the mouse while it runs.

**In the background (Linux, gamescope):** run the game inside gamescope and the bot plays it
without touching your desktop at all: the gamescope window can be covered or minimised while you
use the PC. In Heroic: the game's Settings → Gamescope → tick *Enables Upscaling*, set the game
and upscale resolution to 1920 × 1002, and leave *Force Grab Cursor* off. The bot finds the game
inside gamescope by itself (the log says `control: background …`); the Control switch doesn't
matter then. It needs `gst-launch-1.0` with the PipeWire plugin (`gst-plugin-pipewire`). The stop
key works while the gamescope window is focused.

## Windows

The same bot runs on Windows: download `RAMI-<version>.zip` (GitHub: Actions → **Windows build**,
or a release), unzip it anywhere and open `RAMI.exe`. Its `README.txt` has the details:
the game in windowed mode (the bot resizes it to the 1920x1002 shape it was made for; turn
off with `fit_game_window: false`), Tesseract OCR, and `stop.bat`. Config, logs and
`unknown/` live next to `RAMI.exe`.

**Releases and updates:** push a version tag (`git tag v1.1 && git push origin v1.1`) and the
workflow publishes a release with the zip and its SHA-256 checksum. Builds from a tag know their
version; `RAMI.exe` checks the latest release when it opens and offers **Update to vX** — it
downloads the zip, checks it against the checksum, deletes it once unpacked, closes, swaps the
program files (keeping `config/`, `logs/`, `unknown/`) and reopens (`rami/updater.py`). If R.A.M.I.
or the bot is still running, the swap gives up after a minute and changes nothing.
`check_updates: false` turns the check off.

**Moving from MLGG** (the name before R.A.M.I.): an MLGG install updates itself as before. While
the workflow's `MLGG_BRIDGE` is `"true"`, each release also carries `MLGG-windows.zip`, the same
build plus copies named `MLGG.exe` / `mlgg-bot.exe` that the old updater accepts. After that
update, `MLGG.exe` hands over to `RAMI.exe`, which deletes the two old names, so shortcuts to
`MLGG.exe` must be pointed at `RAMI.exe`. `config/`, `logs/` and `unknown/` stay where they are.
A fresh `RAMI` folder unzipped next to an old `MLGG` folder copies its settings over on first
start (nothing is deleted).

To build it yourself on Windows: install Python 3.12 and Tesseract OCR, then run
`windows\build.bat` (result: `dist\RAMI-dev.zip`). Only `rami/game_windows.py`
(capture, mouse, stop key) differs from Linux (`rami/game_linux.py`); everything else is shared.

## Stop

- Press **Stop** in the window (the bot finishes its current step; it's killed if it hasn't stopped after 15 s).
- Press **End** while the game window is focused (change it with `stop_key` in `config/settings.yaml`).
- Or run `./stop.sh` (bindable to a global shortcut: System Settings → Keyboard → Shortcuts →
  Add New → Command or Script), or press Ctrl+C in the terminal.

## What it does

| Screen | Action |
|---|---|
| Maze Dive | Prepare |
| Quest Preparation | Explore |
| Battle | Speed to x3; Skip when unlocked, otherwise wait |
| Victory / Defeat / Search Results | Next |
| Select Relic | First relic from `config/relic_priority.yaml`; the middle card if none of them is offered |
| Select Route | Once `exit_after_deaths` allies have died this run (default 1; Settings → Exit early, can be switched off): Suspend, then End Dive (goes to the end-of-run shop). Otherwise, in the selectable column: the EVENT with the glowing-crystal picture, else RISKY_BATTLE, else BATTLE; never other node types while one of these is offered (only-boss columns: game's default). Then Select Route |
| Event choice (buttons with a SELECT label, stacked) | The top option (e.g. "Take it" over "Leave") |
| Shop (Tune-up) | Multiplier set to MAX first, in Type Gear (the only menu where it can be changed; it then applies to the whole shop); menus and tabs in the order of `config/shop_priority.yaml`, skipping any switched off (now Type Gear → Artifacts, each Physical → Agile → EN; Mining off) → Done (Daily is skipped); straight to Done when Ore is 0. If every item is maxed, the next Maze Dive screen raises the Start Area by `area_step` (now 20) |
| "Quit with Tatsumiya Ore remaining?" (after Done, nothing left to buy) | OK (never Cancel) |
| Select type for Support (after a mid-maze boss) | Leave if borrowing is switched off (`borrow: false` in `config/support.yaml`). Otherwise the type (or attribute) of the first unit in `config/support.yaml` that's on offer (now Physical / Cute); Leave if none |
| Mid-maze relic shop ("Choose a Relic to purchase for Ore") | Leave (never buys) |
| Helper list (Join buttons) | Checks the first 4 cards (no scrolling); Joins the first unit from `config/support.yaml` by name, owner and rarity (now True Childhood Friend, LR, by Shiibi); Leave if none |
| Select Helper (after Join) | Puts the SUPPORT unit in an empty slot (front row first); if none, in place of the same character on the team (matched by colours; stops if two look alike). If there is no empty slot and nobody matches, OK without placing it. Then OK |
| Pop-ups | Clicks "Close" |

Right before every press the bot re-checks the screen; if it changed during the hover, the click is cancelled
(so a click meant for one screen never lands on the next). Loading screens (the "ZG" logo) are waited out. If another window covers the game, the bot pauses
instead of clicking it, and resumes when the game is in front again. If the game window disappears
it keeps looking for it for a minute. After pressing Done in the shop it confirms an "OK" prompt if one appears.

It never clicks the top bar (premium currency "+", home, mail, menu) or the bottom bar (Shop, Recruit).

If the game hangs on the empty cave background (server reset), it just stops, without a screenshot.
A "…Refreshed" notice (e.g. Daily Exchange Refreshed) over any screen is closed with its Close/OK button.
When it meets something it doesn't know (a new pop-up, relics that aren't in the list) it stops and saves a
screenshot in `unknown/`. Every action is logged to the session's own file in `logs/`.

## Files

- `tests/regression.py`: replays every screenshot in `reference/` offline and prints what the bot would do; compare its output before and after a change
- `config/settings.yaml`: timings and timeouts
- `config/relic_priority.yaml`: relic order (edit freely)
- `config/support.yaml`: support units to rent, best first: name (card title), owner, rarity,
  type (Physical / EN / Agile) and attribute (Cute / Aggressive / Smart / Shy)
- `config/shop_priority.yaml`: order of shop menus and their tabs; switch a menu off with
  `enabled: false` or tabs with `skip_tabs` (checked at start-up)
- `config/settings.yaml` `area_step`: how far the Start Area is raised once the shop is maxed
- `templates/`: cropped buttons and titles the bot matches against
- `reference/`: full screenshots each rule was made from
- `rami/`: the code (`game.py` capture and input, `vision.py` matching and OCR, `bot.py` the rules)

## Settings window

Everything above can also be edited in the window: **⚙ Settings** (top right of the tabs). Save
(Ctrl+S) writes the files in `config/`; the bot uses them from the next Start. In the lists, drag a
row by its ≡ (or Alt+↑/↓, Alt+Home for the top), Delete removes it, Ctrl+Z undoes any edit.

- **Relics**: pick order on SELECT RELIC, best first. Names are matched against the card title
  (typos tolerated); if no listed relic is offered, the bot takes the middle card. While typing a
  new name it suggests relic names seen in the game (Tab takes the first) and warns if the name is
  already listed. Any name can be added.
- **Shop**: the Tune-up shop is visited top to bottom (Daily never). A menu's switch turns it off.
  Click a tab to skip it (✕) or buy there again (✓); drag a tab, or press ◀, to buy there earlier.
  "Every item maxed" only counts what's switched on.
- **Support**: units to rent after a boss, best first. The bot picks the unit's type on "Select
  type", its attribute on "Select attribute", then joins it by name (card title) from the first 4
  helpers; no match: Leave. Owner is optional (empty accepts any owner). With borrowing off it
  always presses Leave.
- **Floor step**: once every switched-on Tune-up item is maxed, the Start Area is raised by this
  many floors (1–200, one arrow press each).
- **Exit early**: on Select Route, end the run (Suspend, then End Dive) once this many allies have
  died in it, counted from the most characters seen in the run (a support unit joining isn't a
  revival). Off: never.
- **Stop key**: stops the bot while the game or the R.A.M.I. window is active, like the Stop
  button. Change… then press the key; Esc cancels.
- **Logs**: how many session logs to keep in `logs/` (`log_keep`, default 50). The oldest are
  deleted at the next Start; other files there are never touched.

On the Dive tab, hovering the Ore number shows the all-time total: every session still kept in `logs/`.

Input goes through a virtual mouse on `/dev/uinput`, because KDE Wayland ignores `xdotool` clicks.
Automatic mode (`rami/touch_linux.py`) uses a virtual touchscreen there instead: KWin ties it
to the game's monitor, and before each press a small KWin script checks the game is the topmost
window at that spot (and hands the focus back afterwards if the game took it). It needs KDE Plasma
on Wayland. On Windows (`rami/touch_windows.py`) it is touch injection with an anchor finger on an
invisible window of the bot's own, the "AnchoredTouch" technique from MaaFramework.
Inside gamescope (`rami/gamescope_linux.py`) the game has its own Xwayland: presses go there with
XTest, and pictures come from gamescope's PipeWire video stream (the game's X window reads black,
since gamescope draws it with Vulkan).
