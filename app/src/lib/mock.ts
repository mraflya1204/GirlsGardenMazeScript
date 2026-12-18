// Development only (`npm run dev` in a normal browser): a pretend bot that writes made-up lines
// in the real log format, with the game screenshots from reference/ as its pictures. Nothing
// here is in the built app. URL options: ?speed=300 (ms per line), ?autostart=1.
import type { Backend, Config, SessionInfo } from "./backend.ts";

const FRAMES: Record<string, string> = {
  maze_dive: "maze_main_menu.png", quest_prep: "maze_prepare.png", battle: "battle_skip_unlocked.png",
  victory: "battle_victory.png", select_relic: "select_relic.png", select_route: "maze_route.png",
  event_result: "event_result.png", search_results: "maze_finish.png", shop: "shop_typegear.png",
  loading: "loading.png", support_select: "support_select.png",
  story_menu: "story/menu_battle.png", story_scene: "story/scene_skip_on.png", story_choice: "story/choice.png",
  story_reward: "story/reward.png", squad: "story/squad_helper_picked.png", level_up: "story/level_up.png",
};
const SIM_FRAMES: Record<string, string> = {
  sim_menu: "simulation/menu.png", sim_stage: "simulation/after_next.png", sim_prep: "simulation/prep.png",
  battle: "story/battle.png", victory: "simulation/victory.png",
};
const STORY_FRAMES: Record<string, string> = { quest_prep: "story/prep_ready.png", battle: "story/battle.png", victory: "story/victory.png" };
const RELICS = ["Omega Mineral", "Tatsumiya Collector", "Silent Device", "Battle Sync", "Vital Core", "Phase Shift"];
const pick = <T>(a: T[]) => a[Math.floor(Math.random() * a.length)];
const at = (x: number, y: number) => `at (${x}, ${y}) (pressed (${x + 3}, ${y - 2}))`;

function runScript(n: number, floors = 15): string[] {
  const s = ["screen: maze_dive", `click Prepare ${at(1650, 826)}`, "screen: quest_prep", `click Explore ${at(1687, 945)}`, "screen: unknown"];
  const battle = () => {
    s.push("screen: battle", `click Skip ${at(1809, 93)}`, "screen: unknown", "screen: victory", `click Next ${at(1677, 938)}`,
      "screen: select_relic", `relics offered: ['${pick(RELICS)}', '${pick(RELICS)}', '${pick(RELICS)}']`,
      `click relic "${pick(RELICS)}" ${at(460, 340)}`);
  };
  battle();
  for (let f = 2; f <= floors; f++) {
    s.push("screen: select_route");
    const k = f === floors ? "boss" : pick(["event", "battle", "battle", "risky"]);
    if (k === "event") s.push(`click event node ${at(812, 402)}`, "event node selected");
    else if (k === "risky") s.push(`click risky battle node ${at(640, 512)}`, "risky battle node selected");
    else s.push(`keeping highlighted node (${k === "boss" ? "other" : "battle"})`);
    s.push(`click Select Route ${at(1690, 915)}`, "screen: unknown");
    if (k === "event") s.push("screen: event_result", `click Next (event result) ${at(1677, 931)}`);
    else battle();
  }
  const ore = 1100 + Math.floor(Math.random() * 400);
  s.push("screen: search_results", `=== run ${n} finished — Tatsumiya Ore final total: ${ore} ===`, `click Next ${at(1668, 943)}`,
    "screen: shop", `shop: ${ore} Ore to spend`, `click type_gear Physical item 1 (ore ${ore}) ${at(896, 329)}`,
    "multiplier didn't reach MAX after 4 presses — leaving it", `click Done ${at(1700, 925)}`);
  return s;
}

function storyScript(chapter: number, node: number, cleared: number): string[] {
  const id = `${chapter}-${node}`;
  const s = ["screen: story_menu"];
  if (cleared) s.push(`=== node ${chapter}-${node === 1 ? 8 : node - 1} cleared · nodes ${cleared} ===`);
  if (node % 3 === 1) {
    s.push(`story node ${id} (cutscene)`, `click Play Scenario ${at(1670, 935)}`, "screen: loading", "screen: story_scene",
      `click the scene menu ${at(1860, 60)}`, `click Skip (fast play) ${at(1303, 60)}`);
    if (Math.random() < 0.5) s.push("screen: story_choice", `click top choice "Never mind that, just rest for now." ${at(1440, 443)}`, "screen: story_scene");
    s.push("screen: loading", "screen: story_reward", `click OK (reward) ${at(960, 904)}`);
  } else {
    s.push(`story node ${id} (battle)`, `click Start Quest ${at(1670, 935)}`, "screen: quest_prep", `click Add Helper ${at(854, 836)}`,
      "screen: squad", "team elements: Orange 3, Purple 1, Yellow 1 — helper 1 (Orange)", `click helper 1 (Orange) ${at(1112, 383)}`,
      `click OK (squad) ${at(1685, 940)}`, "screen: quest_prep", `click Deploy ${at(1685, 946)}`, "screen: battle", `click Skip ${at(1809, 93)}`);
    if (Math.random() < 0.3) s.push("screen: defeat", `battle lost on ${id} (1 of 10 tries)`, `click Next (defeat) ${at(1677, 931)}`, "screen: story_menu",
      `story node ${id} (battle)`, `click Start Quest ${at(1670, 935)}`, "screen: quest_prep", `click Deploy ${at(1685, 946)}`, "screen: battle");
    s.push("screen: victory", `click Next ${at(1677, 931)}`);
    if (Math.random() < 0.2) s.push("screen: level_up", `click outside the LEVEL UP pop-up ${at(1750, 130)}`);
  }
  return s;
}

// One simulation: a few stages until its attempts run out (now and then a lost battle)
function simScript(name: string, stage: number, left: number, cleared: { n: number }): string[] {
  const s = ["screen: sim_menu", `click ${name} simulation ${at(1772, 595)}`];
  let losses = 0;
  while (left > 0) {
    s.push("screen: sim_stage", `simulation ${name} ${stage} (${left} attempts left)`, `click Ready ${at(1757, 945)}`,
      "screen: sim_prep", `click Deploy ${at(1685, 946)}`, "screen: loading", "screen: battle", `click Skip ${at(1809, 93)}`);
    left--;
    if (Math.random() < 0.25) {
      losses++;
      s.push("screen: defeat", `battle lost on ${name} ${stage} (${losses} of 5 tries)`, `click Retry ${at(1677, 933)}`);
      continue;
    }
    losses = 0;
    s.push("screen: victory", `=== stage ${name} ${stage} cleared · stages ${++cleared.n} ===`, `click Next ${at(1677, 931)}`);
    stage++;
  }
  s.push("screen: sim_stage", `simulation ${name}: done (no attempts left today)`, `click Back (to the simulations) ${at(78, 52)}`);
  return s;
}

const now = () => new Date().toTimeString().slice(0, 8);
const stamp = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${d.toTimeString().slice(0, 8)}`;

const PAST: [string, string, number, number, string, string | null][] = [
  ["2026-12-14 01:10:17", "0:30:12", 2, 2706, "unrecognised screen — screenshot: unknown/20261214-014029.png", null],
  ["2026-12-13 22:41:03", "2:04:55", 11, 15230, "stop requested (Stop button or stop.sh)", "maze_finish.png"],
  ["2026-12-13 19:02:44", "0:12:40", 1, 1270, "End key pressed", "battle_victory.png"],
  ["2026-12-13 17:55:10", "0:00:04", 0, 0, "No window titled 'Muv-Luv Girls Garden X' found", null],
  ["2026-12-12 23:30:31", "3:15:20", 17, 22408, "stop requested (Stop button or stop.sh)", "shop_typegear.png"],
  ["2026-12-12 20:14:00", "0:48:09", 4, 5200, "error: RuntimeError: capture failed", "select_relic.png"],
  ["2026-12-12 15:02:51", "0:58:30", 5, 6106, "stop requested (Stop button or stop.sh)", "maze_route_event.png"],
];
const fileOf = (start: string) => start.replace(" ", "_").replaceAll(":", "-") + ".log";

let progressCb: ((done: number, total: number) => void) | undefined;

export function mockBackend(): Backend {
  const q = new URLSearchParams(location.search);
  const speed = +(q.get("speed") || 700);
  const lines: ((l: string) => void)[] = [], exits: ((c: number | null) => void)[] = [], frames: ((s: string, u: string) => void)[] = [];
  let timer: ReturnType<typeof setInterval> | null = null, queue: string[] = [], run = 0, runs = 0, ore = 0, started = new Date();
  let story = false, sim = false, node = 2, simQueue: string[] = [];
  const cleared = { n: 0 };
  const emit = (msg: string) => {
    const line = msg.startsWith("--- ") ? msg : `${now()}  ${msg}`;
    lines.forEach((cb) => cb(line));
    const sc = /^screen: (\S+)/.exec(msg);
    const pic = sc && ((story && STORY_FRAMES[sc[1]]) || (sim && SIM_FRAMES[sc[1]]) || FRAMES[sc[1]]);
    if (sc && pic) setTimeout(() => frames.forEach((cb) => cb(sc[1], `/dev-reference/${pic}`)), 150);
    const r = /=== run (\d+) finished — Tatsumiya Ore final total: (\d+)/.exec(msg);
    if (r) { runs = +r[1]; ore += +r[2]; }
  };
  const finish = (reason: string) => {
    if (timer) clearInterval(timer);
    timer = null;
    emit(`STOPPED: ${reason}`);
    emit(sim ? `simulation stages cleared: ${cleared.n}` : story ? `story nodes cleared: ${run}` : `runs completed: ${runs}, Tatsumiya Ore earned: ${ore}`);
    if (story) { runs = run; ore = 0; }
    if (sim) { runs = cleared.n; ore = 0; }
    const secs = Math.round((Date.now() - started.getTime()) / 1000);
    emit(`=== session end ${stamp(new Date())} · duration ${Math.floor(secs / 3600)}:${String(Math.floor(secs % 3600 / 60)).padStart(2, "0")}:${String(secs % 60).padStart(2, "0")} · runs ${runs} · Ore ${ore} · code 0 · exit: ${reason} ===`);
    exits.forEach((cb) => cb(0));
  };
  const config: Config = {
    relics: ["Omega Mineral", "Tatsumiya Collector", "Tatsumiya Core", "Silent Device", "Battle Sync", "Energy Link", "Enigma Sphere", "Eraser", "Elite Boost", "Worm Crush", "Gravion", "X-tome"],
    known_relics: ["Absolute Force", "Armor Gear", "Boost Gear", "Double Strike", "Elite Boost", "Energy Cell", "Hull Shield", "Life Force", "Omega Gate", "Phase Shift", "Power Force", "Pulse Field", "Restore", "Vital Core"],
    route: { enabled: true, order: ["Jewel", "Skull", "Boots", "Heart", "Sword", "Flash", "Shield"] },
    shop: [
      { menu: "type_gear", enabled: true, tabs: ["Physical", "Agile", "EN"], skip: ["Agile"], items: [], skip_items: [] },
      { menu: "artifacts", enabled: true, tabs: ["Physical", "Agile", "EN"], skip: [], items: [], skip_items: [] },
      { menu: "mining", enabled: false, tabs: [], skip: [], items: ["Funds", "Training Report", "Technical Report"], skip_items: [] },
    ],
    borrow: true,
    units: [
      { name: "True Childhood Friend", owner: "Shiibi", rarity: "LR", type: "Physical", attribute: "Cute" },
      { name: "Midsummer Mermaid", owner: "", rarity: "Any", type: "EN", attribute: "Shy" },
    ],
    area_step: 20, exit_early: true, exit_after_deaths: 2, stop_key: "End", log_keep: 50, input_mode: "automatic", check_updates: true,
    story_attempts: 10, sim_attempts: 5, sim_all_attributes: true,
  };
  const b: Backend = {
    info: async () => ({ version: "dev", root: "(mock)", platform: "browser" }),
    start: async (mode) => {
      if (timer) return;
      started = new Date(); run = 0; runs = 0; ore = 0; story = mode === "story"; sim = mode === "sim"; node = 2;
      cleared.n = 0;
      simQueue = config.sim_all_attributes ? ["Aggressive", "Smart", "All Attributes"] : ["Aggressive", "Smart"];
      const name = fileOf(stamp(started));
      queue = [`=== session start ${stamp(started)} · R.A.M.I. dev · dry run off · file ${name} ===`,
        "settings: control automatic · exit early after 2 deaths · floor step 20 · stop key End · keep 50 logs",
        ...(story ? ["mode: story — Main Quest, node after node (gives up after 10 lost battles on one node)"] : []),
        ...(sim ? ["mode: simulation — Battle Simulation, every open one in turn (moves on after 5 lost battles on one stage)"] : []),
        ...(sim && !config.sim_all_attributes ? ["screen: sim_menu", "simulation All Attributes: skipped (switched off)"] : []),
        "bot started — press End in the game (or run stop.sh / Ctrl+C) to stop"];
      timer = setInterval(() => {
        if (!queue.length && sim) {
          const next = simQueue.shift();
          if (!next) { finish("every open simulation is done"); return; }
          queue = simScript(next, 91 + Math.floor(Math.random() * 10), 3 + Math.floor(Math.random() * 4), cleared);
          if (next === "Smart") queue.push("screen: sim_menu", "simulation Shy: closed today", "simulation Cute: closed today");
        }
        if (!queue.length && story) { queue = storyScript(7, node, run); run++; node = node % 8 + 1; }
        if (!queue.length && !story && !sim) queue = runScript(++run);
        emit(queue.shift()!);
      }, speed);
    },
    stop: async () => {
      if (!timer) return;
      emit("--- stop requested ---");
      setTimeout(() => finish("stop requested (Stop button or stop.sh)"), 800);
    },
    running: async () => !!timer,
    onLine: (cb) => void lines.push(cb),
    onExit: (cb) => void exits.push(cb),
    onFrame: (cb) => void frames.push(cb),
    getConfig: async () => structuredClone(config),
    setConfig: async (v) => void Object.assign(config, structuredClone(v)),
    sessions: async () => PAST.map(([start, duration, r, o, reason, pic]): SessionInfo => ({
      name: fileOf(start), start, dry: false, complete: true, end: start, duration, runs: r, ore: o, code: reason.startsWith("error") ? "1" : "0",
      reason, picture: !!pic })),
    readSession: async (name) => {
      const p = PAST.find(([s]) => fileOf(s) === name);
      const start = p ? p[0] : stamp(new Date());
      const body = runScript(1, 6).concat(runScript(2, 5)).map((l, i) => `${start.slice(11, 17)}${String(10 + i % 50).padStart(2, "0")}  ${l}`);
      return [`${start.slice(11)}  === session start ${start} · R.A.M.I. v1.1.0 · dry run off · file ${name} ===`, ...body,
        `${start.slice(11)}  === session end ${start} · duration ${p?.[1] ?? "0:01:00"} · runs ${p?.[2] ?? 0} · Ore ${p?.[3] ?? 0} · code 0 · exit: ${p?.[4] ?? "finished"} ===`].join("\n");
    },
    picture: async (name) => { const p = PAST.find(([s]) => fileOf(s) === name); return p?.[5] ? `/dev-reference/${p[5]}` : null; },
    openFolder: async () => {},
    openLog: async () => {},
    saveLogAs: async () => true,
    // ?update=1: a newer release is out; ?update=fail: installing it fails halfway
    updateCheck: async () => (q.get("update") ? { tag: "v1.2.0", size: 90_000_000 } : null),
    updateInstall: async () => {
      for (let done = 0; done <= 90; done += 15) { progressCb?.(done * 1e6, 90e6); await new Promise((r) => setTimeout(r, 300)); }
      if (q.get("update") === "fail") throw "the download doesn't match the release's checksum, so it wasn't installed";
    },
    onUpdateProgress: (cb) => { progressCb = cb; },
    ask: async (message) => window.confirm(message),
  };
  if (q.get("autostart")) setTimeout(() => b.start(q.get("tab") === "story" ? "story" : q.get("tab") === "sim" ? "sim" : "dive"), 300);
  return b;
}
