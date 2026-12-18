// What the bot's log lines mean, for the window: their kind (colours, icons, filters), friendly
// screen names, and what RAMI says about them in the text box. Port of rami/wording.py.
//
// The log lines themselves never change (the log files keep the bot's own wording); this only
// reads them. Voice: RAMI is a kusogaki: smug, teasing, bratty ("zako♡", "~"), but every line
// still says what happened. Kaomoji next to the words, never instead.

export const SCREEN_NAMES: Record<string, string> = {
  maze_dive: "Maze Dive menu",
  quest_prep: "Getting ready",
  sim_menu: "Battle Simulation",
  sim_stage: "Choosing a stage",
  sim_prep: "Getting ready",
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
  maintenance: "Under maintenance",
  story_menu: "Main Quest",
  story_scene: "Cutscene",
  story_choice: "Choosing a reply",
  story_reward: "Reward",
  squad: "Choosing a helper",
  level_up: "Level up!",
  chapter_preview: "Next chapter",
  unknown: "Detecting…",
};

// The katakana tag on the Screen card: decoration, the English name is what you read
export const SCREEN_TAGS: Record<string, string> = {
  maze_dive: "メニュー", quest_prep: "準備", sim_menu: "シミュ", sim_stage: "ステージ", sim_prep: "準備", loading: "ロード", battle: "バトル", victory: "勝利",
  defeat: "敗北", select_relic: "レリック", select_route: "ルート選択", event_result: "イベント",
  shop: "ショップ", mid_shop: "ショップ", support_select: "サポート", select_helper: "ヘルパー",
  helper_list: "ヘルパー", search_results: "リザルト", exit_dialog: "終了", quit_ore_dialog: "確認",
  sale_popup: "セール", unknown: "検出中", maintenance: "メンテ",
  story_menu: "メインクエスト", story_scene: "シナリオ", story_choice: "選択肢", story_reward: "報酬",
  squad: "編成", level_up: "レベルアップ", chapter_preview: "次章",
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
// The bot stopped because there was nothing left to play: a normal end, not a problem
export const FINISHED = ["every open simulation is done", "every open node is cleared"];
const WARN_WORDS = ["PAUSED", "stopped working", "couldn't", "didn't", "won't", "px wide",
  "battle lost", "cancelled", "Traceback", "killing"];
const TIME = /^(\d\d:\d\d:\d\d)  (.*)$/;
const SCREEN = /^screen: (\S+)/;
const CLICK = /^(?:\[dry-run\] would )?click (.+?) at (\(\d+, \d+\).*)$/;
export const RUN = /^=== run (\d+) finished — Tatsumiya Ore final total: (\S+) ===/;
export const NODE_CLEARED = /^=== node (\S+) cleared · nodes (\d+) ===/;   // Story
export const STORY_NODE = /^story node (\S+) \((cutscene|battle)\)/;
export const STORY_LOST = /^battle lost on (.+?) \((\d+) of (\d+) tries\)/;   // Story and Simulation
export const SIM_STAGE = /^simulation (.+?) \((\d+|\?) attempts left\)/;           // "Smart 92", attempts
export const SIM_STATE = /^simulation (.+?): (done|closed|skipped)/;
export const STAGE_CLEARED = /^=== stage (.+?) cleared · stages (\d+) ===/;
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
  if (RUN.test(msg) || NODE_CLEARED.test(msg) || STAGE_CLEARED.test(msg)) return "run";
  if (CLICK.test(msg)) return "action";
  if (msg.startsWith("STOPPED:")) return [...ASKED, ...FINISHED].some((k) => msg.includes(k)) ? "stopped" : "error";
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
    const n = NODE_CLEARED.exec(msg);
    if (n) return [`Node ${n[1]} cleared · ${n[2]} so far`, ""];
    const sg = STAGE_CLEARED.exec(msg);
    if (sg) return [`Stage ${sg[1]} cleared · ${sg[2]} so far`, ""];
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

// [what the press was, her kaomoji, her quips]: the quips take turns so she doesn't repeat herself
const ACTIONS: [RegExp, string, string[]][] = [
  // Simulation
  [/ simulation at /, "(•̀ᴗ•́)و", ["This one next~", "Let's go, simulation time♡"]],
  [/^click Ready /, "(๑˃ᴗ˂)ﻭ", ["Ready! Obviously~", "Another stage? Easy♡"]],
  [/Back \(to the simulations\)|Back \(leave this simulation\)/, "(￣ー￣)", ["Done here. Next one~", "Moving on, keep up♡"]],
  // Story
  [/Skip \(fast play\)/, "(￣▽￣)", ["Fast-forwarding the boring talking part~", "Reading is for slowpokes♡"]],
  [/scene menu/, "(・ω・)", ["Let's see that menu~"]],
  [/top choice/, "(￣ー￣)", ["I picked for you, you'd take forever♡", "Obviously this one~"]],
  [/^click helper /, "(｡•ᴗ•｡)", ["Borrowing someone strong. Unlike you♡", "Same element, see? I pay attention~"]],
  [/Add Helper/, "(・ω・)", ["We need a helper. You're not enough~"]],
  [/Deploy/, "(๑˃ᴗ˂)ﻭ", ["Deploy! Watch me carry♡", "Off we go~"]],
  [/Play Scenario/, "♪", ["Story time~ I'll read it super fast♡"]],
  [/Start Quest/, "(•̀ᴗ•́)و", ["Battle time! Easy~", "Let's beat them up♡"]],
  [/OK \(reward\)/, "☆", ["Free gems! Mine~", "Yoink♡"]],
  [/OK \(squad\)/, "(｡•ᴗ•｡)", ["Team's ready~"]],
  [/next chapter/, "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧", ["New chapter! Thanks to me, obviously♡", "Next chapter~ Keep up, zako♡"]],
  [/LEVEL UP/, "✧", ["Level up! Thank me later♡"]],
  [/relic/i, "♡", ["Mine now♡", "Shiny~ I'm keeping it", "Good pick. Obviously"]],
  [/Skip|speed/i, "(￣▽￣)", ["Boring. Skip~", "Too slow, skipping♡", "Who watches all that?"]],
  [/node|Select Route/i, "(・ω・)", ["This way, follow me~", "I know where I'm going♡"]],
  [/Prepare|Explore/i, "(๑˃ᴗ˂)ﻭ", ["Watch a pro work~", "Let's go! Keep up♡"]],
  [/Use|item|Multiplier|MAX/i, "♪", ["Easy~", "See? Not hard at all♡"]],
  [/support|helper|Place/i, "(｡•ᴗ•｡)", ["Borrowing a friend. You do have friends, right?♡", "Someone has to carry you~"]],
  [/Free|claim/i, "☆", ["Free stuff! Mine~", "Yoink♡"]],
];
const QUIPS = ["Too easy~", "Heh♡", "Did you see that? Of course not~", "Bet you'd miss that one♡", "Fufu~"];
let turn = 0;
const quip = (list: string[]) => list[turn++ % list.length];

/** What RAMI says about a line in the text box, or null for lines she lets pass. */
export function voice(e: Entry): Line | null {
  const msg = e.msg;
  switch (e.kind) {
    case "divider":
      return START.test(msg) ? { text: "Leave it to me~ Just sit there and watch♡", kao: "(๑˃ᴗ˂)ﻭ" } : null;
    case "action": {
      if (/Select Route/.test(msg)) return null; // the route itself was already said
      const hit = ACTIONS.find(([re]) => re.test(msg));
      return { text: `${e.text}. ${quip(hit?.[2] ?? QUIPS)}`, kao: hit?.[1] ?? "(｡•ᴗ•｡)" };
    }
    case "run": {
      const n = NODE_CLEARED.exec(msg);
      if (n) return { text: `Node ${n[1]} cleared! That's ${n[2]} already. Too easy♡`, kao: "✧◝(⁰▿⁰)◜✧" };
      const sg = STAGE_CLEARED.exec(msg);
      if (sg) return { text: `Stage ${sg[1]} down! ${sg[2]} already. Simulations are child's play♡`, kao: "✧◝(⁰▿⁰)◜✧" };
      const m = RUN.exec(msg)!;
      const ore = (+m[2] || 0).toLocaleString("en");
      return { text: `Run ${m[1]} clear! +${ore} Ore. Way better than you'd do♡`, kao: "✧◝(⁰▿⁰)◜✧" };
    }
    case "resumed":
      return { text: "Finally! Don't hide the game from me again, zako♡", kao: "(ﾉ◕ヮ◕)ﾉ" };
    case "stopped": {
      const [kind, title, help, brat] = explainStop(msg.slice(9));
      if (kind === "done") return { text: brat ?? title ?? "All done", kao: "✧◝(⁰▿⁰)◜✧", tip: [title, help].filter(Boolean).join(". ") };
      return { text: "Ehh, done already? Fine~ You owe me♡", kao: "( ˘ω˘ )" };
    }
    case "error": {
      if (!msg.startsWith("STOPPED:")) return { text: `Ow! ${natural(msg)}`, kao: "(；・∀・)" };
      const [, title, help, brat] = explainStop(msg.slice(9));
      return { text: brat ?? title ?? "Stopped", kao: "(｡•́︿•̀｡)", tip: [title, help].filter(Boolean).join(". ") || undefined };
    }
    case "warning": {
      const lost = STORY_LOST.exec(msg);
      if (lost) return { text: `Lost on ${lost[1]}... try ${lost[2]} of ${lost[3]}. Again! Don't cry~`, kao: "(｀ε´)" };
      if (msg.startsWith("PAUSED")) return { text: "Hey! Something's covering the game. Move it~", kao: "(￢_￢)" };
      if (msg.endsWith("— waiting for it")) return { text: "Waiting for the game window… you're so slow~", kao: "(￢_￢)" };
      return { text: `Hmm? ${natural(msg)}`, kao: "(・_・;)" };
    }
    case "info": {
      if (msg.startsWith("mode: simulation")) return { text: "Simulations? I'll do every one that's open. Watch and learn~", kao: "(￣▽￣)" };
      const sim = SIM_STATE.exec(msg);
      if (sim) return sim[2] === "skipped"
        ? { text: `Skipping ${sim[1]}, like you told me. Straight to the elements~`, kao: "(￣ー￣)" }
        : sim[2] === "closed"
        ? { text: `${sim[1]} is closed today. Lucky you, less work~`, kao: "(￣ー￣)" }
        : { text: `${sim[1]} is done for today. Next!`, kao: "(•̀ᴗ•́)و" };
      if (msg.startsWith("mode: story")) return { text: "Story mode~ I'll skip through it all, you just watch♡", kao: "(￣▽￣)" };
      const route = /^(event|risky battle|battle battle) node selected$/.exec(msg);
      if (route) {
        const say: Record<string, Line> = {
          event: { text: "Event route. Let's see what we get~", kao: "✧" },
          "risky battle": { text: "Risky battle next. Scared? I'm not♡", kao: "(・ω・)" },
          "battle battle": { text: "Battle route. Easy peasy~", kao: "(•̀ᴗ•́)و" },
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
// [words in the reason, headline, what to do, what RAMI says]
const STOP_HELP: [string[], string, string, string][] = [
  [["No window titled"], "Couldn't find the game window",
    "Start the game in windowed mode and open Maze Dive, then press Start.", "Where's the game? I can't play what isn't open, zako♡"],
  [["isn't visible", "minimised", "has no size", "can't capture"], "The game window went out of sight",
    "Restore the game window (not minimised, on this desktop), then press Start.", "Hey! Where did the game go? Bring it back~"],
  [["stayed covered"], "The game stayed covered for too long",
    "Keep the game visible: put R.A.M.I. beside it, not on top. Then press Start.", "You covered the game for ages, so I quit. Hmph♡"],
  [["every open simulation is done"], "Every open simulation is done",
    "Each open simulation is out of attempts for today, or lost one stage too often. Closed ones unlock on their days.", "Done with all of them~ Come back tomorrow, zako♡"],
  [["every open node is cleared"], "Every open node is cleared",
    "The next node is still locked (the game shows when it unlocks). Press Start again after that.", "All done~ The next part is still locked, so we wait. Patience, zako♡"],
  [["under maintenance"], "The game is under maintenance",
    "Wait for the maintenance to end (the game shows the end time), then restart the game and press Start.", "Maintenance~ Even the game needs a nap. So do I♡"],
  [["server reset"], "The game is stuck on an empty cave (server reset)",
    "Restart the game and go back to Maze Dive, then press Start.", "The cave is empty. Server reset, not my fault~"],
  [["unrecognised screen"], "I didn't recognise this screen",
    "Close any pop-up or go back to a Maze Dive screen, then press Start. A screenshot was saved.", "What even is this screen? You fix it~"],
  [["stuck on"], "The game seemed stuck",
    "Check the game (a screenshot was saved), then press Start to carry on.", "The game froze. Don't look at me♡"],
  [["refused to click"], "Stopped before pressing a protected button",
    "A safety stop: nothing was pressed. Check the game, then press Start.", "Nope, not pressing that one. Check it yourself~"],
  [["config error"], "A settings file has a mistake",
    "Open Settings and fix the value named here, then press Start.", "Your settings have a mistake. Seriously?♡"],
  [["error:"], "Something went wrong inside R.A.M.I.",
    "The last lines in the Log say what happened. Pressing Start usually carries on.", "Ow, something broke inside me. Look at the Log~"],
  [["times in a row"], "Lost the same battle too many times",
    "Make the team stronger, or raise the limit in Settings → Story, then press Start.", "We lost that one over and over. Your team, not me♡"],
  [["didn't stop within"], "The bot didn't stop in time and was ended",
    "Nothing is lost: the log file is complete. Press Start to carry on.", "I got cut off before I could stop. Rude~"],
];

/** ["asked", null, null, null] for a stop you asked for; ["done", …] when nothing was left to play;
 *  otherwise ["problem", headline, what to do, RAMI's line]. */
export function explainStop(reason: string): ["asked" | "done" | "problem", string | null, string | null, string | null] {
  const r = (reason || "").trim();
  if (ASKED.some((k) => r.includes(k)) && !r.includes("didn't stop within")) return ["asked", null, null, null];
  const kind = FINISHED.some((k) => r.includes(k)) ? "done" : "problem";
  for (const [words, title, help, brat] of STOP_HELP) if (words.some((w) => r.includes(w))) return [kind, title, help, brat];
  const title = "The bot stopped: " + natural(r.split(" — screenshot:")[0]);
  return ["problem", title, "Check the game, then press Start. The Log has the details.", `Ehh? ${title}`];
}
