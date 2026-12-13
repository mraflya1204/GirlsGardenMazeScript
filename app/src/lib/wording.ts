// What the bot's log lines mean, for the window: their kind (colours, icons, filters), friendly
// screen names, and what RAMI says about them in the text box. Port of rami/wording.py.
//
// The log lines themselves never change (the log files keep the bot's own wording); this only
// reads them. Voice: short, plain, a little cheerful; kaomoji next to the words, never instead.

export const SCREEN_NAMES: Record<string, string> = {
  maze_dive: "Maze Dive menu",
  quest_prep: "Getting ready",
  loading: "Loading…",
  battle: "Battle",
  victory: "Victory!",
  defeat: "Defeat",
  select_relic: "Choosing a relic",
  select_route: "Choosing a route",
  event_result: "Event",
  shop: "Tune-up shop",
  mid_shop: "Mid-run shop",
  support_select: "Choosing support",
  select_helper: "Choosing a helper",
  helper_list: "Helper list",
  search_results: "Run results",
  exit_dialog: "Ending the dive",
  quit_ore_dialog: "Quit with Ore left?",
  sale_popup: "Sale pop-up",
  unknown: "Detecting…",
};

// The katakana tag on the Screen card: decoration, the English name is what you read
export const SCREEN_TAGS: Record<string, string> = {
  maze_dive: "メニュー", quest_prep: "準備", loading: "ロード", battle: "バトル", victory: "勝利",
  defeat: "敗北", select_relic: "レリック", select_route: "ルート選択", event_result: "イベント",
  shop: "ショップ", mid_shop: "ショップ", support_select: "サポート", select_helper: "ヘルパー",
  helper_list: "ヘルパー", search_results: "リザルト", exit_dialog: "終了", quit_ore_dialog: "確認",
  sale_popup: "セール", unknown: "検出中",
};

export type Kind = "action" | "run" | "screen" | "warning" | "error" | "stopped" | "resumed" | "info" | "divider" | "note";
export type Group = "action" | "screen" | "warning" | null;

export const KINDS: Record<Kind, [string, Group]> = {
  action: ["●", "action"],
  run: ["★", "action"],
  screen: ["◆", "screen"],
  warning: ["▲", "warning"],
  error: ["■", "warning"],
  stopped: ["■", null],   // a stop you asked for: not a warning
  resumed: ["✓", null],
  info: ["·", null],
  divider: ["✦", null],   // session start / end
  note: ["", null],       // the window's own "--- … ---" lines
};

export const ASKED = ["stop requested", "key pressed", "Ctrl+C", "app closed"];
const WARN_WORDS = ["PAUSED", "stopped working", "couldn't", "didn't", "won't", "px wide",
  "battle lost", "cancelled", "Traceback", "killing"];
const TIME = /^(\d\d:\d\d:\d\d)  (.*)$/;
const SCREEN = /^screen: (\S+)/;
const CLICK = /^(?:\[dry-run\] would )?click (.+?) at (\(\d+, \d+\).*)$/;
export const RUN = /^=== run (\d+) finished — Tatsumiya Ore final total: (\S+) ===/;
const NOTE = /^--- (.*) ---$/;
export const START = /=== session start (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · (.*?) ===/;
export const END = /=== session end (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · duration (\S+) · runs (\d+) · Ore (\d+) · code (\S+) · exit: (.*) ===/;
export const TOTALS = /runs completed: (\d+), Tatsumiya Ore earned: (\d+)/;

export function screenName(sid: string | null | undefined): string {
  const s = (sid || "").trim();
  if (!s || s === "–" || s === "-") return "–";
  return SCREEN_NAMES[s] ?? s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
}

export interface Entry {
  raw: string;
  time: string;
  msg: string;
  kind: Kind;
  text: string;   // main text, as shown
  muted: string;  // smaller, muted tail (coordinates, screen id)
  group: Group;
  icon: string;
}

export function entry(raw: string, kind?: Kind): Entry {
  const m = TIME.exec(raw);
  const [time, msg] = m ? [m[1], m[2]] : ["", raw];
  const k = kind ?? classify(msg);
  const [text, muted] = render(k, msg);
  return { raw, time, msg, kind: k, text, muted, group: KINDS[k][1], icon: KINDS[k][0] };
}

export function classify(msg: string): Kind {
  if (START.test(msg) || END.test(msg)) return "divider";
  if (NOTE.test(msg)) return "note";
  if (SCREEN.test(msg)) return "screen";
  if (RUN.test(msg)) return "run";
  if (CLICK.test(msg)) return "action";
  if (msg.startsWith("STOPPED:")) return ASKED.some((k) => msg.includes(k)) ? "stopped" : "error";
  if (msg.startsWith("resumed")) return "resumed";
  if (msg.includes("Error") || msg.includes("Traceback") || msg.startsWith("  File ")) return "error";
  if (WARN_WORDS.some((w) => msg.includes(w))) return "warning";
  return "info";
}

/** The bot's log lines use em dashes ("… — leaving"); on screen they read as plain punctuation. */
export function natural(text: string): string {
  return text.replace(/ — screenshot: (\S+)/g, ". Screenshot: $1").replaceAll(" — ", ", ").replaceAll("—", ", ");
}

export function render(kind: Kind, msg: string): [string, string] {
  const [main, tail] = renderRaw(kind, msg);
  return [natural(main), natural(tail)];
}

function renderRaw(kind: Kind, msg: string): [string, string] {
  if (kind === "divider") {
    const s = START.exec(msg);
    if (s) return [`Dive started · ${s[1].slice(11, 16)}`, ""];
    const e = END.exec(msg)!;
    const runs = +e[3], ore = +e[4];
    return [`Dive ended · ${e[2]} · ${runs} run${runs === 1 ? "" : "s"} · ${ore.toLocaleString("en")} Ore`, e[6]];
  }
  if (kind === "note") return [NOTE.exec(msg)![1], ""];
  if (kind === "run") {
    const m = RUN.exec(msg)!;
    return [`Run ${m[1]} finished · ${(+m[2] || 0).toLocaleString("en")} Tatsumiya Ore`, ""];
  }
  if (kind === "screen") {
    const sid = SCREEN.exec(msg)![1];
    return [screenName(sid), sid];
  }
  if (kind === "action") {
    const m = CLICK.exec(msg)!;
    return [(msg.startsWith("[dry-run]") ? "Would press " : "Pressed ") + m[1], m[2]];
  }
  if (kind === "stopped" || kind === "error") return [msg.replace(/^STOPPED: /, "Stopped: "), ""];
  return [msg, ""];
}

// ---------------------------------------------------------------- RAMI's voice
export interface Line { text: string; kao: string; tip?: string }

const ACTION_KAO: [RegExp, string][] = [
  [/relic/i, "♡"],
  [/Skip|speed/i, "(•̀ᴗ•́)و"],
  [/node|Select Route/i, "(・ω・)"],
  [/Prepare|Explore/i, "(๑˃ᴗ˂)ﻭ"],
  [/Use|item|Multiplier|MAX/i, "♪"],
  [/support|helper|Place/i, "(｡•ᴗ•｡)"],
  [/Free|claim/i, "☆"],
];

/** What RAMI says about a line in the text box, or null for lines she lets pass. */
export function voice(e: Entry): Line | null {
  const msg = e.msg;
  switch (e.kind) {
    case "divider":
      return START.test(msg) ? { text: "Here we go! Diving in", kao: "(๑˃ᴗ˂)ﻭ" } : null;
    case "action": {
      if (/Select Route/.test(msg)) return null; // the route itself was already said
      const kao = ACTION_KAO.find(([re]) => re.test(msg))?.[1] ?? "(｡•ᴗ•｡)";
      return { text: e.text, kao };
    }
    case "run": {
      const m = RUN.exec(msg)!;
      return { text: `Run ${m[1]} clear! +${(+m[2] || 0).toLocaleString("en")} Ore`, kao: "✧◝(⁰▿⁰)◜✧" };
    }
    case "resumed":
      return { text: "Back to it! The game is visible again", kao: "(ﾉ◕ヮ◕)ﾉ" };
    case "stopped":
      return { text: "Stopped as you asked. Good work today", kao: "( ˘ω˘ )" };
    case "error": {
      if (!msg.startsWith("STOPPED:")) return { text: natural(msg), kao: "(；・∀・)" };
      const [, title, help] = explainStop(msg.slice(9));
      return { text: title ?? "Stopped", kao: "(｡•́︿•̀｡)", tip: help ?? undefined };
    }
    case "warning":
      if (msg.startsWith("PAUSED")) return { text: "Paused: another window is covering the game", kao: "(・_・;)" };
      if (msg.endsWith("— waiting for it")) return { text: "Waiting for the game window…", kao: "(・_・;)" };
      return { text: natural(msg), kao: "(・_・;)" };
    case "info": {
      const route = /^(event|risky battle|battle battle) node selected$/.exec(msg);
      if (route) {
        const say: Record<string, Line> = {
          event: { text: "Event route this time", kao: "✧" },
          "risky battle": { text: "Risky battle next. We've got this", kao: "(・ω・)" },
          "battle battle": { text: "Battle route. Let's go", kao: "(•̀ᴗ•́)و" },
        };
        return say[route[1]];
      }
      return null;
    }
    default:
      return null;
  }
}

// ---------------------------------------------------------------- the route trail
export type Floor = "event" | "battle" | "risky" | "boss" | "other";

/** A floor the bot has just committed to, from its log line (null: not a route line). */
export function floorOf(msg: string): Floor | null {
  if (/, try \d+\)$/.test(msg)) return null; // a retried click: the same floor
  if (/^click Explore at /.test(msg) || /^\[dry-run\] would click Explore at /.test(msg)) return "battle"; // the first floor
  const sel = /^(event|risky battle|battle battle) node selected$/.exec(msg);
  if (sel) return sel[1] === "event" ? "event" : sel[1] === "risky battle" ? "risky" : "battle";
  const keep = /^keeping highlighted node \((\w+)\)$/.exec(msg);
  if (keep) return keep[1] === "risky" ? "risky" : keep[1] === "battle" ? "battle" : keep[1] === "event" ? "event" : "other";
  return null;
}

// ---------------------------------------------------------------- why it stopped
const STOP_HELP: [string[], string, string][] = [
  [["No window titled"], "Couldn't find the game window",
    "Start the game in windowed mode and open Maze Dive, then press Start."],
  [["isn't visible", "minimised", "has no size", "can't capture"], "The game window went out of sight",
    "Restore the game window (not minimised, on this desktop), then press Start."],
  [["stayed covered"], "The game stayed covered for too long",
    "Keep the game visible: put R.A.M.I. beside it, not on top. Then press Start."],
  [["server reset"], "The game is stuck on an empty cave (server reset)",
    "Restart the game and go back to Maze Dive, then press Start."],
  [["unrecognised screen"], "I didn't recognise this screen",
    "Close any pop-up or go back to a Maze Dive screen, then press Start. A screenshot was saved."],
  [["stuck on"], "The game seemed stuck",
    "Check the game (a screenshot was saved), then press Start to carry on."],
  [["refused to click"], "Stopped before pressing a protected button",
    "A safety stop: nothing was pressed. Check the game, then press Start."],
  [["config error"], "A settings file has a mistake",
    "Open Settings and fix the value named here, then press Start."],
  [["error:"], "Something went wrong inside R.A.M.I.",
    "The last lines in the Log say what happened. Pressing Start usually carries on."],
  [["didn't stop within"], "The bot didn't stop in time and was ended",
    "Nothing is lost: the log file is complete. Press Start to carry on."],
];

/** ["asked", null, null] for a stop you asked for; otherwise ["problem", headline, what to do]. */
export function explainStop(reason: string): ["asked" | "problem", string | null, string | null] {
  const r = (reason || "").trim();
  if (ASKED.some((k) => r.includes(k)) && !r.includes("didn't stop within")) return ["asked", null, null];
  for (const [words, title, help] of STOP_HELP) if (words.some((w) => r.includes(w))) return ["problem", title, help];
  return ["problem", "The bot stopped: " + natural(r.split(" — screenshot:")[0]),
    "Check the game, then press Start. The Log has the details."];
}
