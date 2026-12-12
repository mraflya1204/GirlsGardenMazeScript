# MLGG Maze Dive bot

Plays Maze Dive in Muv-Luv Girls Garden X on its own, run after run, until you press the stop key.

## Run

**With a window** (Start / Stop buttons, live log, current screen, runs and Ore earned):

```sh
./gui.sh                            # or: .venv/bin/python -m mlgg.gui
```

Keep the window beside the game, not on top of it: if it covers the game, the bot pauses
rather than click it. The full log is also in `logs/bot.log`.

**From a terminal:**

```sh
.venv/bin/python -m mlgg            # play
.venv/bin/python -m mlgg --dry-run  # only watch and log what it would click
```

Start it from any Maze Dive screen. The bot moves your real mouse pointer, so don't use the mouse while it runs.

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
| Select Route | If fewer than 5 characters are left of Info: Suspend, then End Dive (goes to the end-of-run shop). Otherwise, in the selectable column: RISKY_BATTLE, else BATTLE; never other node types while a battle is offered (only-boss columns: game's default). Then Select Route |
| Shop (Tune-up) | Multiplier set to MAX on each tab first; menus and tabs in the order of `config/shop_priority.yaml` (now Type Gear → Artifacts, each Physical → Agile → EN; Mining is skipped) → Done (Daily is skipped); straight to Done when Ore is 0. If every item is maxed, the next Maze Dive screen raises the Start Area by 20 |
| "Quit with Tatsumiya Ore remaining?" (after Done, nothing left to buy) | OK (never Cancel) |
| Select type for Support (after a mid-maze boss) | First type from `config/support_priority.yaml` (Physical, Cute); Leave if none |
| Mid-maze relic shop ("Choose a Relic to purchase for Ore") | Leave (never buys) |
| Helper list (Join buttons) | Checks the first 4 cards (no scrolling); Joins the best match from `config/helper_priority.yaml` (True Childhood Friend, LR, by Shiibi); Leave if none |
| Select Helper (after Join) | Puts the SUPPORT unit in an empty slot (front row first); if none, in place of the same character on the team (matched by colours; stops if unsure). Then OK |
| Pop-ups | Clicks "Close" |

Right before every press the bot re-checks the screen; if it changed during the hover, the click is cancelled
(so a click meant for one screen never lands on the next). Loading screens (the "ZG" logo) are waited out. If another window covers the game, the bot pauses
instead of clicking it, and resumes when the game is in front again. If the game window disappears
it keeps looking for it for a minute. After pressing Done in the shop it confirms an "OK" prompt if one appears.

It never clicks the top bar (premium currency "+", home, mail, menu) or the bottom bar (Shop, Recruit).

If the game hangs on the empty cave background (server reset), it just stops, without a screenshot.
A "…Refreshed" notice (e.g. Daily Exchange Refreshed) over any screen is closed with its Close/OK button.
When it meets something it doesn't know (a new pop-up, relics that aren't in the list) it stops and saves a
screenshot in `unknown/`. Every action is logged to `logs/bot.log`.

## Files

- `tests/regression.py`: replays every screenshot in `reference/` offline and prints what the bot would do; compare its output before and after a change
- `config/settings.yaml`: timings and timeouts
- `config/relic_priority.yaml`: relic order (edit freely)
- `config/support_priority.yaml`: support type order (edit freely)
- `config/helper_priority.yaml`: which helpers to Join (card title, owner, rarity)
- `config/shop_priority.yaml`: order of shop menus and their tabs (checked at start-up)
- `templates/`: cropped buttons and titles the bot matches against
- `reference/`: full screenshots each rule was made from
- `mlgg/`: the code (`game.py` capture and input, `vision.py` matching and OCR, `bot.py` the rules)

Input goes through a virtual mouse on `/dev/uinput`, because KDE Wayland ignores `xdotool` clicks.
