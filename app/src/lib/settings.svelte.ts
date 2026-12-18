// The settings being edited: a draft of the saved values, kept while switching tabs. A page is
// "unsaved" when its part of the draft differs from what's saved, so undoing an edit by hand
// clears its dot too. Saving writes only the pages that changed.
import { backend, type Config } from "./backend.ts";
import { app } from "./store.svelte.ts";

export type Page = "relics" | "routes" | "shop" | "support" | "story" | "sim" | "general";
export const PAGE_IDS: Page[] = ["relics", "routes", "shop", "support", "story", "sim", "general"];
export const FIELDS: Record<Page, (keyof Config)[]> = {
  relics: ["relics"],
  routes: ["route"],
  story: ["story_attempts"],
  sim: ["sim_attempts"],
  shop: ["shop"],
  support: ["borrow", "units"],
  general: ["area_step", "exit_early", "exit_after_deaths", "stop_key", "log_keep"],
};

const pick = (c: Config, page: Page) => JSON.stringify(FIELDS[page].map((k) => c[k]));

class SettingsDraft {
  draft = $state<Config | null>(null);
  page = $state<Page>("relics");
  note = $state("");               // the line next to Save
  noteBad = $state(false);
  savedToast = $state(0);          // bumps on a save: the "✓ Saved" toast
  saving = $state(false);
  undo = $state<(() => void) | null>(null);
  discardArmed = $state(false);    // Close with unsaved changes: press again to discard

  /** The draft from the saved values: refreshed in place, so the pages keep their reference. */
  load() {
    if (!app.config) return;
    const fresh = structuredClone($state.snapshot(app.config)) as Config;
    if (!this.draft) { this.draft = fresh; return; }
    for (const k of Object.keys(fresh) as (keyof Config)[]) (this.draft as unknown as Record<string, unknown>)[k] = fresh[k];
  }

  dirty(page: Page): boolean {
    return !!(this.draft && app.config && pick(this.draft, page) !== pick(app.config, page));
  }
  get anyDirty() { return PAGE_IDS.some((p) => this.dirty(p)); }

  changed(note = "Not saved yet") {
    this.note = note;
    this.noteBad = false;
    this.discardArmed = false;
  }

  async save() {
    if (!this.draft || this.saving) return;
    const values: Partial<Config> = {};
    for (const page of PAGE_IDS) {
      if (this.dirty(page)) for (const k of FIELDS[page]) (values as unknown as Record<string, unknown>)[k] = $state.snapshot(this.draft[k]);
    }
    if (!Object.keys(values).length) return;
    this.saving = true;
    try {
      await backend.setConfig(values);
      await app.reloadConfig();
      this.load();
      this.note = app.running ? "Applies at the next Start" : "";
      this.noteBad = false;
      this.undo = null;
      this.savedToast++;
    } catch (err) {
      this.note = `Not saved: ${err}`;
      this.noteBad = true;
    } finally {
      this.saving = false;
    }
  }

  /** Close: back to Dive. With unsaved changes, the first press asks, the second discards. */
  close() {
    if (this.anyDirty && !this.discardArmed) {
      this.discardArmed = true;
      this.note = "Unsaved changes. Close again to discard them";
      this.noteBad = true;
      return;
    }
    this.load();
    this.note = "";
    this.noteBad = false;
    this.undo = null;
    this.discardArmed = false;
    app.tab = "dive";
  }
}

export const settings = new SettingsDraft();
