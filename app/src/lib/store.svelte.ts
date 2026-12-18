// The window's state, fed by the bot's output lines. Each screen reads from here.
import { backend, type Config, type Mode } from "./backend.ts";
import { NODE_CLEARED, RUN, SIM_STAGE, SIM_STATE, STAGE_CLEARED, START, STORY_LOST, STORY_NODE, TOTALS, entry, explainStop, floorOf, voice, type Entry, type Floor, type Line } from "./wording.ts";

// What RAMI says before a start, on each tab
export const GREETING: Line = { text: "Ehh~ you want ME to do your Maze Dive? Fine. Open it and press Start, zako♡", kao: "(￣▽￣)" };
export const STORY_GREETING: Line = { text: "Story? You can't even tap through it yourself? Open Main Quest and press Start~", kao: "(￢‿￢)" };
export const SIM_GREETING: Line = { text: "Simulations~ Open Battle Simulation and press Start. I'll do every open one♡", kao: "(￣▽￣)" };
const GREETINGS = [GREETING.text, STORY_GREETING.text, SIM_GREETING.text];
/** A tab's greeting, said when the tab opens while RAMI is still just greeting. */
export function greet(l: Line) { if (!app.running && GREETINGS.includes(app.line.text)) app.say(l); }

export type Status = "idle" | "running" | "paused" | "stopping" | "stopped" | "problem";
export const STATUS_TEXT: Record<Status, string> = {
  idle: "Idle", running: "Running", paused: "Paused", stopping: "Stopping…", stopped: "Stopped", problem: "Needs a look",
};

class AppState {
  status = $state<Status>("idle");
  screen = $state<string>("");               // the bot's screen id ("" before the first one)
  frame = $state<string | null>(null);       // the game's latest picture
  runs = $state(0);
  ore = $state(0);
  floors = $state<Floor[]>([]);
  cleared = $state(false);
  floorSeq = $state(0);                       // bumps when a floor is added (pop animation)
  runSeq = $state(0);                         // bumps when a run finishes (stamp, counter pop)
  line = $state<Line & { seq: number }>({ ...GREETING, seq: 0 });
  mode = $state<Mode>("dive");                // what the bot is (or was last) playing
  node = $state("");                          // Story: the node it's on ("7-3")
  nodeKind = $state("");                      // "cutscene" or "battle"
  nodes = $state(0);                          // Story: nodes cleared this session
  losses = $state(0);                         // Story: battles lost on this node in a row
  // Simulation: node is "Smart 92", nodes the stages cleared, losses on that stage
  simLeft = $state<number | null>(null);      // attempts left today in the current simulation
  sims = $state<Record<string, "current" | "done" | "closed" | "skipped">>({});
  entries = $state<Entry[]>([]);              // this session's lines, for the Log
  liveSession = $state<string | null>(null); // this session's log file name
  config = $state<Config | null>(null);
  version = $state("");
  tab = $state<"dive" | "story" | "sim" | "log" | "history" | "settings">("dive");
  alerts = $state(0);
  logRequest = $state<string | null>(null);   // History asks the Log to open this session                         // warnings since the Log was last looked at
  private problem = false;

  constructor() {
    backend.onLine((l) => this.handle(l));
    backend.onExit((code) => this.exited(code));
    backend.onFrame((_screen, url) => { this.frame = url; });
    backend.info().then((i) => { this.version = i.version; });
    this.reloadConfig();
    backend.running().then((r) => { if (r) this.status = "running"; });
    backend.onUpdateProgress((done, total) => { if (this.update) this.update.pct = total ? Math.floor((done / total) * 100) : 0; });
  }

  // ---- updates: a newer release shows as a button in the header
  update = $state<{ tag: string; busy: boolean; pct: number; error: string } | null>(null);
  private checkedUpdates = false;
  async checkUpdates() {
    if (this.checkedUpdates || !this.config?.check_updates) return;
    this.checkedUpdates = true;
    try {
      const r = await backend.updateCheck();
      if (r) this.update = { tag: r.tag, busy: false, pct: 0, error: "" };
    } catch { /* offline or GitHub unreachable: try again next time */ }
  }
  async installUpdate() {
    const u = this.update;
    if (!u || u.busy) return;
    if (this.running) { u.error = "Stop the bot first"; return; }
    const ok = await backend.ask(`Update to ${u.tag}? R.A.M.I. closes, updates and opens again. Your settings and logs stay.`, "Update R.A.M.I.", "Update");
    if (!ok) return;
    u.busy = true; u.error = ""; u.pct = 0;
    try { await backend.updateInstall(); }
    catch (err) { u.error = String(err); }
    finally { u.busy = false; }
  }

  async reloadConfig() {
    try { this.config = await backend.getConfig(); this.checkUpdates(); } catch (err) { this.say({ text: `Ehh? I couldn't read the settings: ${err}`, kao: "(・_・;)" }); }
  }

  get running() { return this.status === "running" || this.status === "paused" || this.status === "stopping"; }

  say(l: Line) { this.line = { ...l, seq: this.line.seq + 1 }; }

  async start(mode: Mode = "dive") {
    if (this.running) return;
    this.mode = mode;
    this.node = ""; this.nodeKind = ""; this.nodes = 0; this.losses = 0; this.simLeft = null; this.sims = {};
    this.entries = []; this.runs = 0; this.ore = 0; this.floors = []; this.cleared = false;
    this.screen = ""; this.frame = null; this.problem = false; this.liveSession = null;
    this.status = "running";
    try { await backend.start(mode); } catch (err) {
      this.status = "problem";
      this.say({ text: `Ehh? I couldn't start: ${err}`, kao: "(｡•́︿•̀｡)" });
    }
  }

  async stop() {
    if (!this.running || this.status === "stopping") return;
    this.status = "stopping";
    this.say({ text: "Hmph, okay. Let me finish this step first~", kao: "( ˘ω˘ )" });
    await backend.stop();
  }

  handle(raw: string) {
    const e = entry(raw);
    this.entries.push(e);
    const msg = e.msg;
    const s = START.exec(msg);
    if (s) {
      this.liveSession = /· file (\S+) ===/.exec(msg)?.[1] ?? null;
      if (!this.running) this.status = "running";   // a bot started some other way
    }
    const sc = /^screen: (\S+)/.exec(msg);
    if (sc && sc[1] !== "unknown") this.screen = sc[1];
    const f = floorOf(msg);
    if (f) {
      if (/Explore at /.test(msg)) { this.floors = []; this.cleared = false; }
      this.floors.push(f);
      this.floorSeq++;
    }
    const r = RUN.exec(msg);
    if (r) {
      this.runs = +r[1];
      this.ore += +r[2] || 0;
      if (this.floors.at(-1) === "other") this.floors[this.floors.length - 1] = "boss";
      this.cleared = true;
      this.runSeq++;
    }
    if (msg.startsWith("mode: story")) this.mode = "story";
    if (msg.startsWith("mode: simulation")) this.mode = "sim";
    const ss = SIM_STAGE.exec(msg);
    if (ss) {
      if (ss[1] !== this.node) this.losses = 0;
      this.node = ss[1];
      this.simLeft = ss[2] === "?" ? null : +ss[2];
      const name = ss[1].replace(/ (\d+|\?)$/, "");
      for (const k in this.sims) if (this.sims[k] === "current") delete this.sims[k];
      this.sims[name] = "current";
    }
    const st = SIM_STATE.exec(msg);
    if (st) this.sims[st[1]] = st[2] as "done" | "closed" | "skipped";
    const sc2 = STAGE_CLEARED.exec(msg);
    if (sc2) { this.nodes = +sc2[2]; this.losses = 0; this.runSeq++; }
    const sn = STORY_NODE.exec(msg);
    if (sn) { if (sn[1] !== this.node) this.losses = 0; this.node = sn[1]; this.nodeKind = sn[2]; }
    const nc = NODE_CLEARED.exec(msg);
    if (nc) { this.nodes = +nc[2]; this.losses = 0; this.runSeq++; }
    const sl = STORY_LOST.exec(msg);
    if (sl) this.losses = +sl[2];
    const t = TOTALS.exec(msg);
    if (t) { this.runs = +t[1]; this.ore = +t[2]; }   // the bot's own totals at the end
    if (msg.startsWith("STOPPED:") && explainStop(msg.slice(9))[0] === "problem") this.problem = true;
    if (this.status !== "stopping") {
      if (msg.startsWith("PAUSED") || msg.endsWith("— waiting for it")) this.status = "paused";
      else if (this.status === "paused" && /^(resumed|screen: |click |\[dry-run\])/.test(msg)) this.status = "running";
    }
    if (e.group === "warning" && this.tab !== "log") this.alerts++;
    const v = voice(e);
    if (v) this.say(v);
  }

  exited(code: number | null) {
    if (code && !this.problem) {
      this.problem = true;
      this.say({ text: "Ow, something broke inside me. Look at the Log~", kao: "(｡•́︿•̀｡)", tip: `Something went wrong inside R.A.M.I. The bot ended with code ${code}. The Log has the details.` });
    }
    this.status = this.problem ? "problem" : "stopped";
  }

  /** Simulation tab: play All Attributes too, or only the elemental simulations. */
  async setSimAll(on: boolean) {
    if (this.running || !this.config) return;
    this.config.sim_all_attributes = on;
    await backend.setConfig({ sim_all_attributes: on });
  }

  async setMode(mode: "automatic" | "cursor") {
    if (this.running || !this.config) return;
    this.config.input_mode = mode;
    await backend.setConfig({ input_mode: mode });
  }
}

export const app = new AppState();
