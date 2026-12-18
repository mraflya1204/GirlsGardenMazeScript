# R.A.M.I. design notes

How the window looks and talks, and why. These are the rules to keep when changing the UI.
The window is a Tauri 2 + Svelte 5 app in `app/`:

| Where | What |
|---|---|
| `app/src/app.css` | every style and the colour tokens, carried over from the approved mockup |
| `app/src/lib/wording.ts` | what lines say: screen names, log kinds, plain-word sentences, the RAMI lines |
| `app/src/lib/store.svelte.ts` | the window's state: status, run, Ore, route trail, the live session |
| `app/src/lib/backend.ts` | the native side (Tauri commands); in `npm run dev`, a mock bot (`mock.ts`) |
| `app/src/pages/` | Dive, Story, Simulation, Log, History, Settings (its seven pages in `settings/`) |
| `app/src-tauri/src/lib.rs` | starts and stops the bot, passes its lines and pictures on, reads `logs/` and `config/` |

The look is a visual-novel / moege "save screen": pastel glass panels, a pink accent, a ribbon
on every panel, kaomoji, and katakana, hiragana and kanji splashes in the background. Light
first, with a dark theme (the ☾ / ☀ button, remembered).

## Rules of thumb

- **Quiet screens.** A label and a value, nothing under them. No subtitles, captions, summary
  lines or "how this works" texts in the window: explanations live in the README ("The window")
  and in tooltips. Banners show one title line.
- **No em dashes on screen.** Use a comma, colon or full stop. The bot's own log lines contain
  " — "; `natural()` in `wording.ts` turns them into commas for display only. The log files keep
  the bot's exact wording.
- **Never colour alone.** Every state has an icon and words: the status pill, log kinds
  (● actions, ◆ screens, ▲ warnings), shop chips (✓ buying / ✕ skipped), History seals
  (CLEAR 完了, STOPPED 中断, ERROR エラー).
- **Buttons say what they do.** Start (•̀ᴗ•́)و, Stop (˘ω˘), Save, Close, Copy, Open log file.
  A kaomoji decorates a word, it never replaces it.
- **Settings apply at the next Start.** The Save bar says so when the bot is running.
- **Dry run is not in the window.** It's a developer tool: `python -m rami --dry-run`.
- **One focal point.** The pink gradient button is the thing to press next (Start, Save).
- **Friendly, not chatty.** Kaomoji in light moments (the RAMI text box, an empty list, a
  finished run), never inside an error message.

Heuristics this follows (Nielsen): system status always visible (the pill, the RAMI line, the
Log tab's alert badge); match the real world ("Pressed Prepare", not "click Prepare at
(1650, 826)"); user control (Stop, Undo after a removal, Esc cancels key capture, Close asks
about unsaved changes); error prevention (the duplicate relic warning, and the bot program checks
every value before it writes anything).

## Colour

Tokens in `app.css` (`[data-theme="light"]` / `[data-theme="dark"]`):

| Token | Light | Dark | Use |
|---|---|---|---|
| `--ink` / `--ink-soft` / `--ink-faint` | `#3a2140` / `#6b5174` / `#7a6481` | `#fbeff6` / `#d6bfdc` / `#b49cbc` | text, labels, timestamps |
| `--pink` | `#ff5fa2` | `#ff6fae` | accent: active tab, ribbons, focus ring, icons, big numbers |
| `--pink-deep` | `#c81d6e` | `#ff6fae` | pink text at normal size |
| `--sky` | `#2770a8` | `#8fd3ff` | screens, information |
| `--lav` | `#7357cb` | `#c3abff` | katakana tags, the update button, the past-session banner |
| `--mint` | `#157a55` | `#6ee7b7` | running, success, "Saved", CLEAR |
| `--peach` | `#a1590a` | `#ffb86b` | paused, warning, STOPPED |
| `--coral` | `#c8304a` | `#ff7b8f` | a problem, error, Stop |

Contrast: WCAG 2.2 AA, 4.5:1 for text on every background the theme uses. Light `--pink` is
2.5:1, so it is kept to icons, borders and text of 24 px and up; smaller pink text uses
`--pink-deep`.

## Type

Bundled in `assets/fonts/` (SIL OFL, licences beside them):

| Role | Font |
|---|---|
| titles, big numbers, ribbons, seals | Mochiy Pop One |
| everything else | M PLUS Rounded 1c, bold (700) and extra bold (800) |
| kaomoji and symbols | the system's symbol fonts (`--symbols`: Noto Sans Symbols 2, Segoe UI Symbol, Segoe UI, Yu Gothic UI) |

## Shape, space, motion

Panels have a radius of 26, a soft shadow, a white inner edge and a ribbon label at the top
left. Pills and buttons are fully round. Below 1280 × 820 a compact layout takes over, so every
screen fits the 1024 × 700 minimum window.

Motion: screens fade up (0.35 s), the game picture crossfades, and the RAMI line types out. A
finished run pops the RUN badge and Ore and stamps 完了. Dragged rows slide aside (FLIP) and
flash "→ #N" on drop. Kaomoji and petals drift in the background. All of this stops when the
system asks for reduced motion (`prefers-reduced-motion`); the RAMI line then appears at once.

## Screens

**Header**: logo, R.A.M.I., version, the tabs (Ctrl+1–4), "Update vX" when a newer release is
out, the status pill (Idle, Running, Paused, Stopping…, Stopped, Needs a look), light / dark.

**Dive**: the game's latest picture with the RUN badge (the bot saves one per screen in
`preview/`); the Screen card (name, katakana tag, route trail); Ore earned this session; the RAMI
text box with Start (Ctrl+Enter), Stop (or the stop key) and Automatic / Cursor.

Route trail: one node per floor of the current run, joined by a dotted line: ✦ event,
⚔ battle, ! risky battle, ♛ boss, ? the floor being chosen, ★ when the run clears. Floors are
read from the log ("… node selected" lines). A run can have any number of floors, so only the
last 6 are drawn, behind "…".

**Log**: the session picker (this session, or a past one, read-only, with "Back to this
session"), filters with counts, and search (Ctrl+F; Esc clears). RUN 01, RUN 02 headers mark
where each run begins. "↓ N new lines" appears when scrolled up. Below: Copy, Open log file,
Save as…, Clear view.

**History**: all-time Ore, runs and time, filters, and one save-slot card per session kept in
`logs/`. A card shows the session's picture (the results screen, kept as `logs/<session>.jpg`),
its number, date, seal, duration, runs and Ore. The newest has a NEW ribbon. Clicking a card
opens that session in the Log.

**Settings**: seven pages down the left (Relics, Routes, Shop, Support, Story, Simulation, General), a dot on pages with
unsaved changes, and one Save (Ctrl+S) for all of them.

Reordering by drag: the dragged item leaves a dashed slot where it will land and the others
slide aside. On drop it flashes with "→ #N" and the Save bar says "Moved X from #1 to #4".
Shop menus move with ▲▼ only, because dragging a whole card that holds draggable chips is
confusing; the chips inside it drag sideways.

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
oldest first, keeping `log_keep` (default 50; Settings › General). History's totals are the sums
of the footers of the files still kept. Each session's picture (`<session>.jpg`) goes with it.

Lines the window parses (`wording.ts`, `store.svelte.ts`, `lib.rs`; keep them if you change the bot): `screen: X`,
`=== run N finished — Tatsumiya Ore final total: N ===`, `runs completed: N, Tatsumiya Ore earned: N`,
`STOPPED: reason[ — screenshot: path]`, `PAUSED: …`, `… — waiting for it`, `resumed`, the route
lines (`event node selected`, `risky battle node selected`, `battle battle node selected`,
`keeping highlighted node (…)`), `click Explore` (floor 1) and the session start / end lines.
When the window has to end a bot that won't stop, it writes the missing footer itself
(`code killed`).

## The rename (MLGG → R.A.M.I.)

R.A.M.I. = Routine Automation & Maze Intelligence. References to the game itself
("Muv-Luv Girls Garden X", its window title, screens) were not renamed.

| Before | After |
|---|---|
| package `mlgg/` | `rami/` |
| `MLGG.exe`, `mlgg-bot.exe` | `RAMI.exe`, `rami-bot.exe` |
| release asset `MLGG-windows.zip` | `RAMI-<tag>.zip` (+ `.sha256`) |
| `windows/mlgg.spec`, `mlgg_gui.py`, `mlgg_bot.py` | `windows/rami.spec`, `rami_bot.py` (the window is now `app/`) |
| `assets/mlgg.ico` | `assets/rami.ico` |
| logger `mlgg`, uinput / KWin / Windows names `mlgg-…`, `MLGGTouchAnchor` | `rami`, `rami-…`, `RAMITouchAnchor` |
| window class `MLGG` | `rami` (`.desktop` `StartupWMClass=rami`, search keyword `RAMI`) |
| GitHub repo `GirlsGardenMazeScript` | `RAMI` (GitHub redirects the old name) |

Moving existing installs, without deleting anything of the user's:

- **Windows exe.** Old updaters only know `MLGG-windows.zip` with `MLGG.exe` inside. While
  `MLGG_BRIDGE: "true"` in the workflow, every release also carries that bridge zip: the R.A.M.I.
  build plus copies named `MLGG.exe` / `mlgg-bot.exe`. Started as `MLGG.exe`, the app opens
  `RAMI.exe` and quits; `RAMI.exe` then deletes the two old exes (`finish_legacy` in `lib.rs`). Set
  `MLGG_BRIDGE` to `"false"` once no old installs are left.
- **Settings.** A fresh `RAMI` folder next to an old `MLGG` folder copies its `config/` on first
  start, if it has no settings yet (`paths.migrate_config`). The old folder is left as it is.

## Builds

`windows/build.bat <version>` makes `dist\RAMI\` and `dist\RAMI-<version>.zip`: `rami-bot.exe` with
`_internal\` (PyInstaller, `windows/rami.spec`), `RAMI.exe` (the window: `npx tauri build
--no-bundle` in `app/`, its version from `RAMI_VERSION`), Tesseract, `README.txt`, `stop.bat`. The
zip keeps the layout v1.1.0 expects (`RAMI\RAMI.exe`, `RAMI\rami-bot.exe`), so its updater installs
the new window as it would any update. Pushing a `v*` tag runs the "Windows build" workflow (it
can also be run by hand from the Actions tab): it writes `rami/_version.py`, builds, adds the
bridge zip (see above) and a `.sha256` for every zip, and attaches them to the release.

Updates: the window asks the bot (`rami-bot update check`, then `update install`, which prints
progress as JSON lines), so the download, checksum and swap script stay in `rami/updater.py`.
Only release builds check; a `dev` build never offers one.

On Linux: `cd app && npm ci && npx tauri build --no-bundle` makes `app/src-tauri/target/release/rami`,
which `gui.sh` and the menu entry from `install-desktop.sh` open. From source, the window finds
the project folder and runs the bot with `.venv/bin/python -m rami`.

Developing the window: `cd app && npm run dev` serves it at http://127.0.0.1:5173 against a mock
bot (`?autostart=1&speed=150`, `?theme=dark`, `?tab=log|history|settings`, `?update=1`).
`npm test` checks the wording against the bot's log format; `npm run check` type-checks;
`cargo test` in `app/src-tauri` runs the native side against a fake bot.
