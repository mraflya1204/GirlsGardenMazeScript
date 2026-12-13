# R.A.M.I. redesign plan: the moege overhaul

Status: **decided** (answers below). Phase 1, the mockup, comes first.
The Tk version stays on the `minimalist` branch (v1.1.0); this work happens on `main`.

## Decisions

| Question | Answer |
|---|---|
| Stack | **Tauri 2 + Svelte** |
| Theme | Light pastel first; dark is a toggle |
| Window | Not fullscreen: a large, normal window ("windowed but full"), resizable |
| Labels | Plain and descriptive (Start, Stop, Log, History, Settings). The VN feel comes from the look, not from VN words. No title screen. |
| Speaker name | RAMI |
| Body font | M PLUS Rounded 1c, Bold / ExtraBold |
| Dive screen | The game's own picture fills the big panel; screen name and Ore on the right; Runs as a RUN 01 badge on the picture |

## What carries over (your rules)

- No clutter: no subtitles, captions, summary lines or help paragraphs on screen. Explanations
  stay in the README and in tooltips.
- No em dashes on screen. Notices are one line.
- No Dry run in the UI.
- The title font, Mochiy Pop One, stays.
- The bot keeps its rules, log lines, `config/` files and `logs/` sessions. Its one addition: game frames
  for the Dive screen (below).

## The look

Pastel moege: white and pink panels with double borders, ribbons on headers, polka dots and
stripes, and soft blur behind panels. Background layers:
- a slow drift of faint kaomoji;
- sakura petals and sparkles;
- one big faint kanji watermark per screen (Dive 迷宮, Log 記録, History 履歴, Settings 設定);
- a vertical Japanese line along the edge.

All decoration: English is always the label you read. The Japanese is real Japanese.

| Screen | What's on it |
|---|---|
| **Dive** (opens first) | The game's picture, like a VN background CG, crossfading when the screen changes, with a RUN 01 badge on it. Right: the screen name (with a katakana tag) and Ore. At the bottom, the VN **text box**: RAMI's portrait (the sticker), her name plate, and the latest action typed out with a blinking ▼. Start ♡, Stop (˘ω˘) and Control beside it. Before the first frame: a sleeping kaomoji. |
| **Log** | The session as a backlog: time, icon, the line in plain words, grouped under RUN 01, RUN 02 badges; warnings and errors tinted. Session picker (past sessions read-only), filter chips with counts, search. "↓ N new lines" when scrolled up. Copy · Open log file · Save as… · Clear view below. |
| **History** | All-time Ore, runs and time on top; filters All / Clear / Stopped / Error. Every kept session is a save-slot card: a picture from that session, No.07, the date on the picture, a CLEAR 完了 / STOPPED 中断 / ERROR エラー stamp, and duration · runs · Ore. The newest has a NEW ribbon. Clicking a slot opens its log. |
| **Settings** | Four pages down the left: **Relics** (drag list: whole rows drag, no grip icons; add with suggestions and duplicate warning), **Shop** (menu cards: order with ▲▼ only, no card dragging; ON/OFF; Type Gear and Artifacts tabs, and Mining's items, as chips: click ✓/✕, drag or ◀ to reorder), **Support** (Borrow ON/OFF; units drag to reorder, best first; unit list beside an "Editing #1" / "New unit" form), **General** (floor step, exit early, stop key, logs to keep, as stacked option cards). A dot marks pages with unsaved changes; Save shows • until saved, then a "✓ Saved" toast; Undo after a removal. |

Fonts, all SIL OFL and bundled: Mochiy Pop One (title, full Japanese version) and **M PLUS Rounded
1c** Bold / ExtraBold for everything else. A small symbol font will cover the kaomoji glyphs these
lack (ᴗ ✧ ◝ ▿ ◜).

### Game frames (the one bot addition)

The bot already captures the game several times a second to recognise screens. New: when it
recognises a screen, it also saves a reduced copy, `preview/<screen>.jpg` (about 960 px wide), at
most once every few seconds per screen type. The file is written to a temporary name, then renamed,
so the window never reads half a file. The window shows the newest one.
- Nothing about how the bot plays changes, and it logs nothing extra.
- The frames stay on this PC, like `unknown/`; `preview/` is git-ignored.
- `--dry-run` saves frames too, so the panel can be checked without playing.
- For History, the app keeps one picture per session beside its log: `logs/<session>.jpg`, the last
  frame it saw (preferably the run results). It is deleted together with its log by `log_keep`. A
  session that never saw the game has no picture and gets a striped card.

Motion: drifting decoration, a small bounce on hover, the ▼ blink, and a counter pop when a run
finishes. All of it is off with reduced motion. Contrast stays at WCAG AA.

## The stack

- `app/`: the Tauri 2 project.
  - Rust: starts and stops the bot, reads its lines, writes the STOP file, lists and reads
    session logs, opens folders, updates the app.
  - Svelte + TypeScript: every screen.
- The bot ships beside it as today's PyInstaller `rami-bot.exe`, unchanged (a Tauri sidecar).
- Settings: a small `python -m rami.config get/set` command that reuses today's read/write code,
  so the YAML files keep their format and comments.
- `wording.py`'s rules are ported to TypeScript, with tests on the same sample lines.
- Updates: the zip keeps `RAMI.exe` + `rami-bot.exe`, so the v1.1.0 updater installs the new
  version as it is. The new app updates itself the same way (GitHub release, `.sha256`, swap).
- Linux: `cargo tauri build` for a native binary; `install-desktop.sh` points at it.
- New dependencies: Tauri crates and npm packages, local to the project. Approved.
- I develop screens in a normal browser against a mock bot that replays session logs, with
  headless Chrome screenshots, so nothing appears over your game.

## Phases (one commit each; push when you say)

1. **Mockup**: one static, clickable page with Dive, Log, History and Settings, light and dark,
   both font candidates. You pick fonts and adjust the look before anything is wired.
2. **Scaffold**: Tauri + Svelte in `app/`, bot sidecar, `rami.config`, game frames. Dive working end to end.
3. **Log** screen.
4. **History** screen.
5. **Settings** screens.
6. **Polish**: motion, reduced motion, keyboard, contrast, smaller windows.
7. **Ship**: CI Windows zip (Tauri exe + bot + Tesseract), Linux build and menu entry, updater,
   check that v1.1.0 updates to it.
8. **Docs**: DESIGN_NOTES.md and README.

## Route trail (Dive, Screen card)

One node per floor actually played, marked with what it was: ✦ event, ⚔ battle, ! risky battle,
♛ boss. Routes and floor counts vary, so nothing is planned ahead: a node is added when the bot
commits to a route (it already knows which kind it clicked), and a pale "?" stands for the next
floor. The last 6 floors stay in view; older ones scroll off behind "…". Run results turn the "?"
into a ★; the Maze Dive menu clears the trail. The bot logs the chosen route kind already, so the
app can build this from the log lines, with no new bot output.
