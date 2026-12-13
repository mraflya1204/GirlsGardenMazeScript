# R.A.M.I. design notes

How the window looks and talks, and why. These are the rules to keep when changing the UI.
The code that carries them: `rami/theme.py` (tokens), `rami/ui.py` (widgets),
`rami/wording.py` (what lines say), `rami/logview.py` (Log tab), `rami/gui.py` (main window),
`rami/settings_window.py` (Settings).

## Rules of thumb

- **Quiet screens.** A label and a value, nothing under them. No subtitles, captions, summary
  lines or "how this works" texts in the window: explanations live in the README (the
  "Settings window" section) and in tooltips. Banners show one title line, no help text below.
- **No em dashes on screen.** Use a comma, colon or full stop. The bot's own log lines contain
  " — "; `wording.natural()` turns them into commas (and "— screenshot: X" into
  ". Screenshot: X") for display only. The log files keep the bot's exact wording.
- **Never colour alone.** Every state has an icon and words: the status pill (○ ● Ⅱ ◌ ■), log
  kinds (● ★ ◆ ▲ ■ ✓), shop tabs (✓ buying / ✕ skipped).
- **Disabled things say why.** A greyed button or switch keeps a tooltip with the reason
  ("Not running", "Borrowing is off", "Change it while the bot is stopped").
- **Settings apply at the next Start**, so options that affect the bot (Control) are locked while
  it runs.
- **Dry run is not in the window.** It's a developer tool: `python -m rami --dry-run`.
- **One focal point.** The pink primary button is the thing to press next (Start); `PINK_HOT`
  appears at most once per screen.
- **Friendly, not chatty.** Kaomoji only in light moments (an empty log, a finished run, a
  pause), never in errors.

Heuristics this follows (Nielsen): system status always visible (the pill, the pause banner, the
Log tab's alert badge); match the real world ("Pressed Prepare", not "click Prepare at
(1650, 826)"); user control (Stop, Esc cancels key capture, Ctrl+Z in Settings, Close asks about
unsaved changes); error prevention (duplicate relic warning, locked options, validation on Save).

## Colour

Deep plum background with "glass" cards and pink accents. Tk has no transparency or blur, so
the glass is pre-blended: `CARD_TINT #291d33` at 0.42 over `BG` gives `SURFACE #1a1220`, drawn
by Pillow with a thin light edge and a soft pink glow.

| Token | Value | Use |
|---|---|---|
| `BG` | `#0f0a12` | window |
| `SURFACE` | `#1a1220` | cards |
| `SURFACE_HI` | `#241830` | inputs, rows inside cards, hover |
| `SURFACE_LO` | `#140e19` | the log (sunken) |
| `PINK` | `#ff5fa2` | primary button, active tab, focus ring, switch on |
| `PINK_HI` / `PINK_LO` | `#ff7db4` / `#e2468a` | hover / pressed |
| `PINK_SOFT` | `#ffb3d1` | highlights, links, sparkles |
| `PINK_HOT` | `#ff2e88` | one focal point at most |
| `LAVENDER` | `#b79cff` | stops you asked for, the window's own notes, the past-session banner |
| `SKY` | `#7fd8ff` | information, screen changes |
| `MINT` | `#6ee7b7` | running, success, "Saved" |
| `PEACH` | `#ffb86b` | paused, warning |
| `CORAL` | `#ff6b81` | stopped by a problem, error |
| `TEXT` / `MUTED` / `FAINT` | `#f8eef6` / `#c4b1c9` / `#a08ca6` | text, labels, timestamps |
| `DISABLED` | `#8a7890` | disabled controls |
| `ON_PINK` | `#24081a` | text on pink (white on pink fails AA) |

Contrast: WCAG 2.2 AA, 4.5:1 for text and 3:1 for large text and control edges, measured on the
blended colours. `python -m rami.theme` prints every pair in use; all pass. Add new pairs to
`PAIRS` there when you add a colour combination.

## Type

Bundled in `assets/fonts/` (SIL OFL, licences beside them) and loaded for this process only:
fontconfig `FcConfigAppFontAddFile` on Linux, `AddFontResourceExW(FR_PRIVATE)` on Windows.
Nothing is installed on the system.

| Role | Font | Size (pt) |
|---|---|---|
| title | Mochiy Pop One | 21 |
| value (big numbers) | Rounded Mplus 1c, bold | 20 |
| head | Rounded Mplus 1c, bold | 14 |
| body / button | Rounded Mplus 1c / bold | 11 |
| log | Rounded Mplus 1c | 10 |
| small (card labels, caps) / hint | Rounded Mplus 1c bold / regular | 9 |

Sizes are scaled by the screen's DPI (`T.px`, `tk scaling × 72/96`). Linux Tk only exposes the
bold weight, so "heavy" falls back to bold there. Tk has no OpenType features: the timestamp
column is aligned with Text tab stops instead of tabular figures.

## Shape, space, motion

Radii: cards 16, inputs 10, pills fully round. Spacing: window edge 20, between cards 10, inside
cards 14 (px at 100 %). Shapes are Pillow images drawn at 3× and scaled down (smooth edges), cached
by size and colour.

Motion: 200 ms (hover, press, the number "pop" when a run finishes). Off when the system asks for
reduced motion (KDE `AnimationDurationFactor = 0`, GNOME `enable-animations`, Windows client-area
animation off). `RAMI_MOTION=1` / `0` overrides.

## Components (`rami/ui.py`)

| Widget | What it is |
|---|---|
| `Card` | glass card with edge and glow; put content in `.body` |
| `PillButton` | kinds `primary`, `danger`, `quiet`, `selected`, `ghost`; `set_enabled(on, reason)` puts the reason in its tooltip |
| `Badge` | small coloured pill (status, alert count, "Saved") |
| `Toggle` | on/off switch with its label; Space / Enter flip it |
| `Segmented` | one of a few options, all visible (Automatic / Cursor, LR / Any) |
| `Field` | rounded text field with placeholder; Esc clears |
| `Banner` | one-line notice in a meaning colour (the pause banner) |
| `Tooltip` | hover text; takes a string or a function |

## Main window

Header (mascot, title, version, status pill) · tabs **Dive** / **Log** (Ctrl+1 / Ctrl+2, Ctrl+F
searches the log) with Settings and Screenshots on the right · control bar at the bottom: Start
(Ctrl+Enter), Stop (shows the stop key), Control.

Status pill: ○ Idle, ● Running, Ⅱ Paused, ◌ Stopping…, ■ Stopped, ■ Stopped · needs a look.
The pause banner sits above the tabs so it is seen on both. The Dive tab has three stat cards
(Screen, Runs, Ore earned; hover Ore for the all-time total) and the last three activities.

Every output line carries the bot process it came from, so after a quick restart an old bot's
last lines can't land on the new session. At the end, Runs and Ore take the bot's own totals.

## Log tab

Toolbar: session picker (current or a past one, read-only), filters All / Actions / Screens /
Warnings, search. The log shows a time column, a kind icon and the line in plain words
(clicks as "Pressed X" with the coordinates muted). New lines don't steal the scroll position:
a "Jump to latest" pill appears instead. Footer: Copy, Open log file, Save as…, Clear view, line
count. Warnings and errors raise a badge on the Log tab while it isn't shown.

## Session logs

One file per bot process in `logs/`:

```
logs/2026-12-14_01-10-17.log        a session started at that time
logs/2026-12-14_01-10-17_dry.log    a dry run
logs/bot.log                        the single log from before R.A.M.I.: never written or deleted
```

Each line is the bot's format, `HH:MM:SS  message`. First lines and last line:

```
01:10:17  === session start 2026-12-14 01:10:17 · R.A.M.I. v1.1.0 · dry run off · file 2026-12-14_01-10-17.log ===
01:10:17  settings: control automatic · exit early after 2 deaths · floor step 10 · stop key End · keep 50 logs
01:40:29  === session end 2026-12-14 01:40:29 · duration 0:30:12 · runs 3 · Ore 1200 · code 0 · exit: stop requested (Stop button or stop.sh) ===
```

A file with no footer ended unexpectedly. Only files named like a session are deleted, the
oldest first, keeping `log_keep` (default 50; Settings › Logs). The all-time Ore is the sum of the
footers of the files still kept.

Lines the window parses (keep them if you change the bot): `screen: X`,
`=== run N finished — Tatsumiya Ore final total: N ===`, `runs completed: N, Tatsumiya Ore earned: N`,
`STOPPED: reason[ — screenshot: path]`, `PAUSED: …`, `… — waiting for it`, `resumed`, and the
session start / end lines.

## The rename (MLGG → R.A.M.I.)

R.A.M.I. = Routine Automation & Maze Intelligence. References to the game itself
("Muv-Luv Girls Garden X", its window title, screens) were not renamed.

| Before | After |
|---|---|
| package `mlgg/` | `rami/` |
| `MLGG.exe`, `mlgg-bot.exe` | `RAMI.exe`, `rami-bot.exe` |
| release asset `MLGG-windows.zip` | `RAMI-<tag>.zip` (+ `.sha256`) |
| `windows/mlgg.spec`, `mlgg_gui.py`, `mlgg_bot.py` | `windows/rami.spec`, `rami_gui.py`, `rami_bot.py` |
| `assets/mlgg.ico` | `assets/rami.ico` |
| logger `mlgg`, uinput / KWin / Windows names `mlgg-…`, `MLGGTouchAnchor` | `rami`, `rami-…`, `RAMITouchAnchor` |
| window class `MLGG` | `RAMI` (WM_CLASS class `Rami`; `.desktop` `StartupWMClass=Rami`, search keyword `RAMI`) |
| GitHub repo `GirlsGardenMazeScript` | `RAMI` (GitHub redirects the old name) |

Moving existing installs, without deleting anything of the user's:

- **Windows exe.** Old updaters only know `MLGG-windows.zip` with `MLGG.exe` inside. While
  `MLGG_BRIDGE: "true"` in the workflow, every release also carries that bridge zip: the R.A.M.I.
  build plus copies named `MLGG.exe` / `mlgg-bot.exe`. Started as `MLGG.exe`, the app opens
  `RAMI.exe` and quits; `RAMI.exe` then deletes the two old exes (`updater.finish_legacy`). Set
  `MLGG_BRIDGE` to `"false"` once no old installs are left.
- **Settings.** A fresh `RAMI` folder next to an old `MLGG` folder copies its `config/` on first
  start, if it has no settings yet (`paths.migrate_config`). The old folder is left as it is.

## Builds

`windows/build.bat <version>` makes `dist\RAMI\` and `dist\RAMI-<version>.zip`. Pushing a `v*` tag
runs the "Windows build" workflow: it writes `rami/_version.py`, builds, adds the bridge zip
(see above) and a `.sha256` for every zip, and attaches them to the release. Tesseract is
bundled in the zip.
