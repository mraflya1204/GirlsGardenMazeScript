// Everything the screens ask of the outside world: the bot process, settings files, session
// logs, folders. In the app this is the Rust side (src-tauri); in a plain browser during
// development (`npm run dev`) a mock bot replays a made-up session instead.

export type Mode = "dive" | "story" | "sim";

export interface ShopRow {
  menu: "type_gear" | "artifacts" | "mining";
  enabled: boolean;
  tabs: string[];        // type_gear / artifacts: all three, in visiting order
  skip: string[];
  items: string[];       // mining: all three, in buying order
  skip_items: string[];
}
export interface Unit { name: string; owner: string; rarity: "LR" | "Any"; type: string; attribute: string }
export interface Config {
  relics: string[];
  known_relics: string[];
  route: { enabled: boolean; order: string[] };   // relic icons that break ties between routes
  shop: ShopRow[];
  borrow: boolean;
  units: Unit[];
  area_step: number;
  exit_early: boolean;
  exit_after_deaths: number;
  stop_key: string;
  log_keep: number;
  input_mode: "automatic" | "cursor";
  check_updates: boolean;
  story_attempts: number;   // Story: stop after this many lost battles on one node
  sim_attempts: number;     // Simulation: move on after this many lost battles on one stage
  sim_all_attributes: boolean;   // Simulation: also play All Attributes (false: only the elemental ones)
}
export interface SessionInfo {
  name: string;            // 2026-12-14_01-10-17.log
  start: string;           // 2026-12-14 01:10:17
  dry: boolean;
  complete: boolean;       // has its footer (false: running, or it ended unexpectedly)
  end: string | null;
  duration: string | null;
  runs: number | null;
  ore: number | null;
  code: string | null;
  reason: string | null;
  picture: boolean;
}
export interface AppInfo { version: string; root: string; platform: string }
export interface Release { tag: string; size: number }

export interface Backend {
  info(): Promise<AppInfo>;
  start(mode?: Mode): Promise<void>;   // what to play: Maze Dive (default), Story or Simulation
  stop(why?: string): Promise<void>;
  running(): Promise<boolean>;
  /** A line of the bot's output (or the window's own "--- … ---" note). */
  onLine(cb: (line: string) => void): void;
  onExit(cb: (code: number | null) => void): void;
  /** The game's latest picture: which screen, and the image (a data: URL). */
  onFrame(cb: (screen: string, url: string) => void): void;
  getConfig(): Promise<Config>;
  setConfig(values: Partial<Config>): Promise<void>;
  sessions(): Promise<SessionInfo[]>;
  readSession(name: string): Promise<string>;
  picture(name: string): Promise<string | null>;
  openFolder(which: "logs" | "unknown"): Promise<void>;
  openLog(name: string): Promise<void>;
  saveLogAs(name: string): Promise<boolean>;
  /** A newer release (Windows release builds only), else null. */
  updateCheck(): Promise<Release | null>;
  /** Download it and close; the update script reopens R.A.M.I. */
  updateInstall(): Promise<void>;
  onUpdateProgress(cb: (done: number, total: number) => void): void;
  ask(message: string, title: string, ok: string): Promise<boolean>;
}

const inTauri = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

async function tauriBackend(): Promise<Backend> {
  const { invoke } = await import("@tauri-apps/api/core");
  const { listen } = await import("@tauri-apps/api/event");
  return {
    info: () => invoke("app_info"),
    start: (mode) => invoke("start_bot", { mode: mode ?? "dive" }),
    stop: (why = "") => invoke("stop_bot", { why }),
    running: () => invoke("bot_running"),
    onLine: (cb) => void listen<string>("bot-line", (e) => cb(e.payload)),
    onExit: (cb) => void listen<number | null>("bot-exit", (e) => cb(e.payload)),
    onFrame: (cb) => void listen<{ screen: string; url: string }>("frame", (e) => cb(e.payload.screen, e.payload.url)),
    getConfig: () => invoke("config_get"),
    setConfig: (values) => invoke("config_set", { values }),
    sessions: () => invoke("list_sessions"),
    readSession: (name) => invoke("read_session", { name }),
    picture: (name) => invoke("session_picture", { name }),
    openFolder: (which) => invoke("open_folder", { which }),
    openLog: (name) => invoke("open_log", { name }),
    saveLogAs: async (name) => {
      const { save } = await import("@tauri-apps/plugin-dialog");
      const dest = await save({ defaultPath: name, filters: [{ name: "Log", extensions: ["log", "txt"] }] });
      if (!dest) return false;
      await invoke("save_log_as", { name, dest });
      return true;
    },
    updateCheck: () => invoke("update_check"),
    updateInstall: () => invoke("update_install"),
    onUpdateProgress: (cb) => void listen<{ progress: number; total: number }>("update-progress", (e) => cb(e.payload.progress, e.payload.total)),
    ask: async (message, title, ok) => {
      const { ask } = await import("@tauri-apps/plugin-dialog");
      return ask(message, { title, kind: "info", okLabel: ok, cancelLabel: "Later" });
    },
  };
}

export const backend: Backend = inTauri
  ? await tauriBackend()
  : import.meta.env.DEV
    ? (await import("./mock.ts")).mockBackend()
    : (() => { throw new Error("R.A.M.I. runs as an app"); })();
