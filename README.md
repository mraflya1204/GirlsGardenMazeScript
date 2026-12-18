# R.A.M.I. (Routine Automation & Maze Intelligence)

R.A.M.I. plays three parts of the game **Muv-Luv Girls Garden X** for you: **Maze Dive**, the
**Main Quest** story and **Battle Simulation**. It looks at the game window and presses the
buttons, until you stop it.

![The Dive tab of R.A.M.I. while the bot plays Maze Dive](docs/images/tab-dive.webp)

> [!CAUTION]
> **Read [DISCLAIMER.md](DISCLAIMER.md) before you use R.A.M.I.**
>
> - R.A.M.I. is an **unofficial** personal project. It has **no relation** to Muv-Luv Girls
>   Garden X, to its developers or publishers, or to EROLABS, the distributor of the game.
> - Automation can **break the terms of service** of the game. It gives you an **advantage**
>   over players who play by hand.
> - The operators of the game can **suspend or ban your account**. In some countries, programs
>   like this one can also be **illegal**.
> - **You use R.A.M.I. at your own risk.** The author is not responsible for any result.

## Contents

- [Words in this document](#words-in-this-document)
- [How R.A.M.I. works](#how-rami-works)
- [Requirements](#requirements)
- [Install](#install)
- [Start and stop](#start-and-stop)
- [Control: how the bot presses the game](#control-how-the-bot-presses-the-game)
- [Maze Dive](#maze-dive)
- [Story](#story)
- [Simulation](#simulation)
- [When the bot stops or pauses](#when-the-bot-stops-or-pauses)
- [Buttons that the bot never presses](#buttons-that-the-bot-never-presses)
- [The window](#the-window)
- [Settings](#settings)
- [Files](#files)
- [Updates](#updates)
- [Build from the source code](#build-from-the-source-code)
- [Technical notes](#technical-notes)
- [Licence](#licence)

## Words in this document

| Word | Meaning |
|---|---|
| **The game** | Muv-Luv Girls Garden X (English version). |
| **The bot** | The part of R.A.M.I. that looks at the game and presses its buttons. |
| **The window** | The part of R.A.M.I. that you see: you start and stop the bot there, and read what it does. |
| **Press** | One touch or one mouse click on a button of the game. |
| **Session** | The time from one Start to the next stop. Each session has one log file. |
| **Run** | One full Maze Dive, from *Prepare* to the end-of-run shop. |
| **Node** | One step of the Main Quest, for example `7-3` (chapter 7, node 3). A node is a cutscene or a battle. |
| **Simulation** | One of the five cards on the Battle Simulation menu: All Attributes, Aggressive, Smart, Shy, Cute. |
| **Attempt** | One battle in a simulation. Each simulation has 10 attempts each day. A victory and a defeat each use one attempt. |
| **Template** | A small picture of a title or a button of the game (folder `templates/`). The bot finds templates in the game picture to recognise a screen. |
| **OCR** | Optical character recognition: the bot reads text in the game picture (for example relic names). R.A.M.I. uses Tesseract OCR. |
| **Unknown screen** | A screen that the bot does not recognise. |
| **Stop key** | A keyboard key that stops the bot. The default is **End**. |

## How R.A.M.I. works

![How R.A.M.I. works: look, recognise, decide, press, then repeat](docs/images/how-it-works.svg)

1. The bot captures a picture of the game window.
2. The bot recognises the screen: it finds templates and reads text with OCR.
3. The bot decides on an action. Each screen has one rule. Your settings change some rules.
4. The bot checks the screen again, then presses. If the screen changed, the bot cancels the press.
   Thus a press for one screen never goes to the next screen.

The bot does not change the game's files. It does not read the game's memory or its network
traffic. This does **not** make it safe: see [DISCLAIMER.md](DISCLAIMER.md).

## Requirements

- The game, at a resolution of **1920 × 1002** or a smaller size with the same shape.
- **Windows 10 or 11**, or **Linux**.
- On Windows: Microsoft Edge WebView2. Windows 11 and an up-to-date Windows 10 have it.
  Other systems: get the "Evergreen Bootstrapper" from
  <https://developer.microsoft.com/microsoft-edge/webview2/>.
- Tesseract OCR. The Windows release includes it.
- On Linux: KDE Plasma on Wayland for Automatic control, or gamescope (see
  [Control](#control-how-the-bot-presses-the-game)).

## Install

### Windows

1. Download `RAMI-<version>.zip` from the latest release on GitHub.
2. Unzip it into a folder of your choice.
3. Open `RAMI.exe`.

If the folder has no `tesseract` subfolder, install Tesseract OCR from
<https://github.com/UB-Mannheim/tesseract/wiki> into its default folder
(`C:\Program Files\Tesseract-OCR`). R.A.M.I. finds it there.

Run the game in **windowed mode**. When the bot starts, it resizes the game window to the
1920 × 1002 shape. To stop this, set `fit_game_window: false` in `config\settings.yaml`.

The folders `config\`, `logs\` and `unknown\` are next to `RAMI.exe`.

### Linux

R.A.M.I. runs from the source code on Linux. See [Build from the source code](#build-from-the-source-code).
Then:

```sh
./gui.sh                # open the window
./install-desktop.sh    # optional: add R.A.M.I. to the app menu, with its name and icon
```

Run `./install-desktop.sh` again after you move the folder.

## Start and stop

### Start

1. Open the game.
2. For Maze Dive: go to any Maze Dive screen. For Story: open the Main Quest menu or the Story
   Event menu. For Simulation: open the Battle Simulation menu.
3. Put the window **next to** the game, not on top of it. If the window covers the game, the bot
   pauses. It does not press a window that is not the game.
4. Select the **Dive**, **Story** or **Simulation** tab, then press **Start** (Ctrl+Enter).

### Stop

Do one of these:

- Press **Stop** in the window. The bot finishes its current step, then stops. If the bot does
  not stop in 15 seconds, the window ends it.
- Press the **stop key** (default: End) while the game window or the R.A.M.I. window is active.
  To change the key, go to Settings → General.
- Run `./stop.sh` (Linux) or `stop.bat` (Windows). On KDE, you can bind `stop.sh` to a global
  shortcut: System Settings → Keyboard → Shortcuts → Add New → Command or Script.
- Press Ctrl+C in the terminal, if you started the bot from a terminal.

### From a terminal

```sh
.venv/bin/python -m rami            # play Maze Dive
.venv/bin/python -m rami --story    # play the Main Quest
.venv/bin/python -m rami --simulation  # play every open Battle Simulation
.venv/bin/python -m rami --dry-run  # recognise screens and log the presses, but do not press
```

## Control: how the bot presses the game

Select **Automatic** or **Cursor** next to the Stop button. You can also set `input_mode` in
`config/settings.yaml`. The change applies at the next Start.

- **Automatic** (default): the bot presses the game with touch input. It does not move your
  mouse, so you can use the computer at the same time.
  - The spots that the bot presses must be visible.
  - On Linux, the bot pauses while another window covers a spot.
  - On Windows, the bot shows the game for a short time, but does not take the keyboard focus.
  - If touch input does not work, or stops working, the bot writes this in the log and uses
    the mouse cursor.
- **Cursor**: the bot moves your real mouse pointer. Do not use the mouse while the bot runs.

### In the background (Linux with gamescope)

If the game runs inside gamescope, the bot plays it without any effect on your desktop. You can
cover or minimise the gamescope window. The Automatic | Cursor switch has no effect then.

Set up gamescope in Heroic:

1. Open the game's Settings → Gamescope.
2. Select *Enables Upscaling*.
3. Set the game resolution and the upscale resolution to **1920 × 1002**.
4. Keep *Force Grab Cursor* off.

The bot finds the game inside gamescope automatically. The log then shows `control: background …`.
This mode needs `gst-launch-1.0` with the PipeWire plugin (package `gst-plugin-pipewire`).
The stop key works while the gamescope window has the focus.

## Maze Dive

![One Maze Dive run: Prepare, Explore, then route, battle and relic on each floor, then results and shop](docs/images/maze-run.svg)

The bot plays one run after the other. On each screen, it does this:

| Screen | Action |
|---|---|
| Maze Dive | Press *Prepare*. |
| Quest Preparation | Press *Explore*. |
| Battle | Set the speed to x3. Press *Skip* when it is available. Otherwise, wait. |
| Victory, Defeat, Search Results | Press *Next*. |
| Select Relic | Take the first relic from your relic list (Settings → Relics). If no relic from the list is offered, take the middle card. |
| Select Route | See [Route choice](#route-choice). |
| Event with SELECT buttons | Press the top option (for example "Take it", not "Leave"). |
| Tune-up shop | See [Tune-up shop](#tune-up-shop). |
| "Quit with Tatsumiya Ore remaining?" | Press *OK*. Never *Cancel*. |
| Select type for Support (after a boss in the maze) | See [Support units](#support-units). |
| Helper list (Join buttons) | See [Support units](#support-units). |
| Select Helper (after Join) | See [Support units](#support-units). |
| Relic shop in the maze ("Choose a Relic to purchase for Ore") | Press *Leave*. The bot never buys there. |
| Loading screen (the "ZG" logo) | Wait. |
| Pop-up with *Close* | Press *Close*. |
| A "…Refreshed" notice (for example "Daily Exchange Refreshed") | Press its *Close* or *OK* button. |

### Route choice

1. **Exit early.** If the set number of allies died in this run, the bot ends the run:
   it presses *Suspend*, then *End Dive*. The game then goes to the end-of-run shop.
   The default number is 1. Settings → General changes it or switches it off.
   A support unit that joins the team does not count as a revival.
2. **Route type.** In the column that you can select, the bot takes, in this order:
   1. the EVENT with the glowing crystal picture,
   2. a RISKY BATTLE,
   3. a BATTLE.

   The bot never takes another node type while one of these is offered. If the column has only
   the boss, the bot keeps the game's selection.
3. **Relic icons.** If two or more nodes have the same type, the relic icons under each node
   decide (Settings → Routes).
4. The bot presses *Select Route*.

### Tune-up shop

- The bot first sets the multiplier to **MAX** in Type Gear. This is the only menu where the
  multiplier can change. The setting then applies to the whole shop.
- The bot visits the menus and tabs in the order of Settings → Shop. It skips the menus and
  tabs that are switched off. It never visits Daily.
- If you have 0 Ore, the bot presses *Done* immediately.
- If the game shows "Not enough materials", the bot finishes the current tab, then presses *Done*.
- If every switched-on item is at its maximum, the next Maze Dive screen raises the
  **Start Area** by the set number of floors (Settings → General).

### Support units

A **support unit** is a unit that you borrow from another player after a boss in the maze.

- **Select type:** if borrowing is off (Settings → Support), the bot presses *Leave*. Otherwise,
  it selects the type (or the attribute) of the first unit in your support list that is offered.
  If no unit is offered, it presses *Leave*.
- **Helper list:** the bot checks the first 4 cards only. It does not scroll. It joins the first
  unit from your support list that matches by name, owner and rarity. If no card matches, it
  presses *Leave*.
- **Select Helper:** the bot puts the support unit in an empty slot. The front row comes first.
  If there is no empty slot, the bot puts the unit in place of the same character on the team
  (matched by colours). If two characters look the same, the bot stops. If there is no empty
  slot and no match, the bot presses *OK* without placing the unit.

## Story

![One Story node: a cutscene plays fast, a battle gets a helper; a lost battle is retried](docs/images/story-node.svg)

![The Story tab of R.A.M.I.](docs/images/tab-story.webp)

The Story mode plays the Main Quest, one node after the other. It plays the story of an event
(the **Story Event** menu) in the same way.

1. Open the Main Quest menu or the Story Event menu in the game. Select Normal or Hard yourself: the bot never changes
   the difficulty.
2. Select the **Story** tab in the window, then press **Start**.

| Screen | Action |
|---|---|
| Main Quest, Story Event | Press *Play Scenario* (cutscene node) or *Start Quest* (battle node). If the button shows *CLEAR* (the next node is locked), stop. |
| Cutscene | Open the "‹" menu, then switch on fast play (⏭). The ⏭ icon is pink when fast play is on. Fast play does not skip the cutscene: it plays it fast. |
| Dialogue choice | Press the top choice. |
| "Obtained reward(s) below:" | Press *OK*. |
| Quest Preparation | If a slot is empty (Normal mode), press *Add Helper*. Otherwise, press *Deploy*. |
| Squad | Select a helper (see below), then press *OK*. |
| Battle, Victory | The same as in Maze Dive (x3, *Skip*, *Next*). |
| Defeat | Press *Retry*. |
| LEVEL UP | Press outside the pop-up. |
| Next chapter preview ("Tap to continue") | Press *Tap to continue*. |

**Helper choice.** A red ▼ on a helper card means that the helper has a stat debuff.

1. The bot counts the elements of the girls on your team. It does not count the mechs.
2. It takes a helper with the most common element. If two or more helpers have that element,
   it takes the first one without a ▼. If all of them have a ▼, it takes the first one.
3. If no helper matches the team, it takes a **Yellow** helper, then a **Purple** helper, with
   the same ▼ rule.
4. If no helper is Yellow or Purple, it takes the first helper without a ▼. If all helpers
   have a ▼, it takes the first helper.

**Lost battles.** The bot stops when it loses the same battle **10 times in a row**. Some battles
depend mostly on luck. A victory resets the count. To change the number, go to
Settings → Story.

## Simulation

![The Simulation tab of R.A.M.I.](docs/images/tab-simulation.webp)

The Simulation mode plays each open simulation in turn: first the elemental simulations
(Aggressive, Smart, Shy, Cute), then All Attributes (the top card).

1. Open the Battle Simulation menu in the game.
2. Select the **Simulation** tab in the window.
3. Set **All Attr.** to ON or OFF. OFF skips the All Attributes simulation (the top card), and
   the bot plays only the elemental simulations (Aggressive, Smart, Shy, Cute). The bot reads
   this switch at Start.
4. Press **Start**.

| Screen | Action |
|---|---|
| Battle Simulation menu | Press the first open simulation that is not finished. A closed simulation is dark and shows "Unlocks on …": the bot skips it. |
| Stage screen of a simulation | Read the attempts left. If the simulation is finished (see below), press *Back* (‹). Otherwise, press *Ready*. |
| Quest Preparation | If the simulation is finished, press *Back*. Otherwise, press *Deploy* (*Add Helper* first, if the game shows it). |
| Battle, Victory | The same as in Maze Dive (x3, *Skip*, *Next*). *Next* goes back to the stage screen, with the next stage. |
| Defeat | Press *Retry*. The screen has no *Next*. When the bot has lost the stage the set number of times, it still presses *Retry*, then *Back* on Quest Preparation. |
| LEVEL UP | Press outside the pop-up. |

**A simulation is finished for today** when:

- it has **0 attempts left**, or
- the bot lost **the same stage 5 times in a row**. A victory resets the count. To change the
  number (1–10), go to Settings → Simulation. This number is separate from the Story number.

When every open simulation is finished, the bot stops.

The bot presses *Back* only in a simulation (the stage screen and Quest Preparation), to go to
the next simulation. It never presses *Back* in Story.

## When the bot stops or pauses

The bot **stops** when:

- you press Stop, press the stop key, or run `stop.sh` / `stop.bat`,
- it finds an **unknown screen** that does not change for 15 seconds (`unknown_timeout`).
  It saves a screenshot in `unknown/`. Examples: a new pop-up, or a relic that is not in the list,
- an unknown screen continues to change for more than 2 minutes (`loading_timeout`),
- the game shows **"Under Maintenance"**. It saves no screenshot,
- the game hangs on the empty cave background (a server reset). It saves no screenshot,
- in Story: it lost the same battle 10 times in a row (the number is a setting).
- in Story: the button on the menu shows **CLEAR**. This means that you cleared every open node,
  and the next node is still locked ("Unlocks in …"). Press Start again after the node unlocks.
- in Simulation: every open simulation is finished for today.

The bot **pauses** when:

- another window covers the game. It continues when the game is visible again,
- the game window disappears. It looks for the window for 1 minute.

The bot **waits** on loading screens. The loading logo fades in and out; the bot recognises it
also when it is faint.

## Buttons that the bot never presses

- The top bar: premium currency (the "+" next to the gems), Home, mail, menu.
- The bottom bar: Shop, Recruit.
- *Purchase* in any shop of the maze.
- On result screens: *Home*, *Battle Report*, *Student Info*, *Item List*.
- In Story: *Difficulty*, *Rewards*, *Ranking*, *Winning Form.*, *Formations*, *Auto*, *Reset*,
  and the Log, Auto, Settings and Fullscreen buttons of a cutscene.
- In Simulation: *Ranking*, the bottom bar (Home … Shop), the group chat, *Winning Form.*,
  *Formations* and *Auto*.

## The window

The window has six tabs. Ctrl+1 to Ctrl+6 select them. Changes in Settings apply at the next Start.

### Dive

The latest picture of the game, the screen that the bot is on, and the route of the current run.
The route shows one node for each floor: ✦ event, ⚔ battle, ! risky battle, ♛ boss, ? the floor
that the bot is choosing, ★ run cleared. It shows the last 6 floors. The Ore counter shows the
Ore of this session. The tab also has Start, Stop and the Control switch.

### Story

The same layout for the Main Quest: the picture of the game, the screen, the current node, and
the number of nodes cleared in this session. After a lost battle, the node card shows the try
count (for example `TRY 3/10`).

### Simulation

The same layout for Battle Simulation: the picture of the game, the screen, the current
simulation and stage, the attempts left today, and the number of stages cleared in this session.
A row of five chips shows each simulation: it glows while the bot plays it, it is hollow when
the simulation is finished, and it is grey and crossed out when the simulation is closed today.
After a lost battle, the stage card shows the try count (for example `TRY 2/5`). The
**All Attr.** switch above the Control switch selects whether the bot plays All Attributes; with
OFF, its chip has an outline only.

### Log

![The Log tab](docs/images/tab-log.webp)

The current session in plain words, or a past session (read-only; select it in the list).

- Filter by Actions, Screens or Warnings. Search with Ctrl+F.
- A badge on the tab shows new warnings while you look at another tab.
- The buttons below copy, open or save the log file.

### History

![The History tab](docs/images/tab-history.webp)

The totals of all kept sessions (Ore, runs, time), and one card for each session with the
picture of its last results screen. Click a card to read its log. The seal on a card shows how
the session ended:

- **CLEAR**: you stopped it.
- **STOPPED**: the bot stopped by itself (for example at an unknown screen). Move the pointer
  over the seal to see the reason.
- **ERROR**: the bot crashed, or the session has no end.

### Settings

![Settings → Routes](docs/images/tab-settings.webp)

See [Settings](#settings).

### Light and dark

The ☾ / ☀ button at the top right switches between the light and the dark theme.

![The dark theme](docs/images/theme-dark.webp)

## Settings

- **Save** (Ctrl+S) writes the files in `config/`. A dot marks a page with unsaved changes.
  If you close Settings with unsaved changes, the window asks you first.
- Drag a row to change the order. ✕ (or Delete) removes a row. *Undo* restores it.

| Page | What it sets |
|---|---|
| **Relics** | The relic order on Select Relic, best first. The bot compares the names with the card title, and accepts small typing errors. If no relic from the list is offered, the bot takes the middle card. When you type a name, the page suggests relics from the game and warns you about duplicates. You can add any name. |
| **Routes** | The relic icon order that decides between routes of the same type. Each battle on Select Route shows up to 3 relic icons (Jewel, Skull, Boots, Heart, Sword, Flash, Shield). The bot takes the node with the most of the first icon in the list, then the most of the second icon, and so on. Thus 2 Jewels beat 1 Jewel, and 1 Jewel beats any node without a Jewel. If the nodes are equal, the bot takes the top node. Drag a row, or use Alt+↑ / Alt+↓, to change the order. OFF: the bot keeps the game's selected node. Default order: Jewel, Skull, Boots, Heart, Sword, Flash, Shield. |
| **Shop** | The order of the Tune-up shop menus (▲ ▼ change it; Daily is never visited). OFF skips a menu. Click a tab (in Mining: an item) to skip it (✕) or to buy there again (✓). Drag a tab sideways, or press ◀, to buy there earlier. "Every item maxed" counts only the switched-on items. |
| **Support** | Borrow ON or OFF, and the units to borrow after a boss, best first. Click a unit to edit it. On "Select type", the bot selects the unit's type. On "Select attribute", it selects the unit's attribute. Then it joins the unit by name (the card title) from the first 4 helpers. If no helper matches, it presses *Leave*. The owner is optional: an empty owner accepts any owner. With borrowing off, the bot always presses *Leave*. |
| **Story** | *Retry a lost battle up to N times* (1–999, default 10). A victory resets the count. |
| **Simulation** | *Retry a lost stage up to N times* (1–10, default 5). Then the bot goes to the next open simulation. A victory resets the count. |
| **General** | *Raise the Start Area by*: when every switched-on Tune-up item is at its maximum, the Start Area goes up by this number of floors (1–200). *Exit a run early*: on Select Route, end the run (*Suspend*, then *End Dive*) after this number of allies died. *Stop key*: press *Change…*, then press the new key. Esc cancels. *Keep session logs*: the number of logs to keep. At the next Start, the bot deletes the oldest logs and their pictures. It never deletes other files in `logs/`. |

## Files

| Path | Content |
|---|---|
| `config/settings.yaml` | Timings, timeouts, `area_step`, `exit_after_deaths`, `stop_key`, `log_keep`, `input_mode`, `story_attempts`, `sim_attempts`, `sim_all_attributes`, `check_updates`. |
| `config/relic_priority.yaml` | The relic order. |
| `config/route_priority.yaml` | The relic icon order for routes, and `enabled`. |
| `config/shop_priority.yaml` | The order of the shop menus and tabs. `enabled: false` switches a menu off. `skip_tabs` skips tabs. For Mining, `items` sets the buying order and `skip_items` skips items. The bot checks this file at start. |
| `config/support.yaml` | `borrow`, and the support units: name (card title), owner, rarity, type (Physical, EN, Agile) and attribute (Cute, Aggressive, Smart, Shy). |
| `logs/` | One log file for each session, named by its start time (for example `logs/2026-12-14_01-10-17.log`; dry runs end in `_dry.log`). The bot keeps the newest 50 (`log_keep`). An old single `logs/bot.log` stays as it is. |
| `unknown/` | Screenshots of unknown screens. |
| `templates/` | The templates that the bot finds in the game picture. |
| `rami/` | The bot (Python). |
| `app/` | The window (Tauri and Svelte). `DESIGN_NOTES.md` explains its design. |

## Updates

`RAMI.exe` checks the latest GitHub release when it opens. If a newer version exists, the
window shows **Update vX** at the top. When you press it, R.A.M.I.:

1. downloads the zip,
2. compares it with its SHA-256 checksum,
3. closes, replaces the program files, and opens again.

The update keeps `config/`, `logs/` and `unknown/`. It deletes the zip after it unpacks it.
If R.A.M.I. or the bot still runs, the update stops after 1 minute and changes nothing.
To switch off the check, set `check_updates: false` in `config/settings.yaml`.
Installs of v1.1.0 (the last version with the old window) update the same way.

### From MLGG to R.A.M.I.

MLGG is the old name of R.A.M.I.

- An MLGG install updates itself as before. While the workflow setting `MLGG_BRIDGE` is
  `"true"`, each release also has `MLGG-windows.zip`. It is the same build, with copies named
  `MLGG.exe` and `mlgg-bot.exe` that the old updater accepts.
- After that update, `MLGG.exe` starts `RAMI.exe`. `RAMI.exe` then deletes the two old files.
  Change your shortcuts from `MLGG.exe` to `RAMI.exe`.
- `config/`, `logs/` and `unknown/` stay in their place.
- If you unzip a new `RAMI` folder next to an old `MLGG` folder, R.A.M.I. copies the settings
  from `MLGG` at the first start. It deletes nothing.

## Build from the source code

### Linux

You need Python 3.12, Node.js 22 or newer, Rust, Tesseract OCR and the WebKitGTK 4.1
development package.

```sh
python -m venv .venv && .venv/bin/pip install -r windows/requirements.txt
cd app && npm ci && npx tauri build --no-bundle && cd ..
./gui.sh
```

The window starts the bot with `.venv/bin/python -m rami`.

### Windows

1. Install Python 3.12, Node.js 22 or newer, Rust (<https://rustup.rs>) and Tesseract OCR.
2. Run `windows\build.bat`. The result is `dist\RAMI-dev.zip`.

`RAMI.exe` is the window. `rami-bot.exe` is the bot. Only `rami/game_windows.py` (capture,
mouse, stop key) is different from Linux (`rami/game_linux.py`). All other code is shared.

### Releases

Push a version tag, for example:

```sh
git tag v2.1.0 && git push origin v2.1.0
```

The GitHub workflow "Windows build" then builds R.A.M.I. and publishes a release with the zip
and its SHA-256 checksum. A build from a tag knows its version.

### Build output

A build makes large folders, for example `app/src-tauri/target/` (several GB). Git ignores them.
You can delete them: the next build makes them again. On Windows, delete
`app\src-tauri\target\debug` to free most of the space, or run `cargo clean` in `app\src-tauri`.

### Tests

`tests/regression.py` replays screenshots offline and prints what the bot would do. Compare
the output before and after a change. The screenshots (`reference/`) are not in the repository,
because they show account data. Put your own screenshots in `reference/` (Story screenshots
in `reference/story/`, Battle Simulation screenshots in `reference/simulation/`).

## Technical notes

- **Linux, Automatic control** (`rami/touch_linux.py`): a virtual touchscreen on `/dev/uinput`.
  KWin ties it to the monitor of the game. Before each press, a small KWin script checks that
  the game is the top window at that spot. If the game took the focus, the bot gives it back.
  This needs KDE Plasma on Wayland. (KDE Wayland ignores `xdotool` clicks, so the Cursor mode
  also uses a virtual mouse on `/dev/uinput`.)
- **Windows, Automatic control** (`rami/touch_windows.py`): touch injection with an anchor
  finger on an invisible window of the bot. This is the "AnchoredTouch" technique from
  MaaFramework.
- **gamescope** (`rami/gamescope_linux.py`): the game has its own Xwayland. The bot presses
  with XTest there. It gets the pictures from the PipeWire video stream of gamescope, because
  the game's X window reads black (gamescope draws it with Vulkan).

## Licence

- The code and the documentation of R.A.M.I.: [MIT License](LICENSE).
- The images of the game in `templates/` and in `docs/images/` belong to the owners of the
  game. The MIT License does not cover them.
- Third-party software and fonts: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- [DISCLAIMER.md](DISCLAIMER.md) applies to all use of R.A.M.I.
