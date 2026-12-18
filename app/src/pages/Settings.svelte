<script lang="ts">
  // Settings: five pages down the left, one Save for all of them. Changes apply from the next
  // Start (the bot reads its files when it starts).
  import { app } from "../lib/store.svelte.ts";
  import { settings, type Page } from "../lib/settings.svelte.ts";
  import Relics from "./settings/Relics.svelte";
  import Routes from "./settings/Routes.svelte";
  import Shop from "./settings/Shop.svelte";
  import Support from "./settings/Support.svelte";
  import SimSettings from "./settings/SimSettings.svelte";
  import StorySettings from "./settings/StorySettings.svelte";
  import General from "./settings/General.svelte";

  const PAGES: [Page, string, string][] = [["relics", "Relics", "◆"], ["routes", "Routes", "➤"], ["shop", "Shop", "¤"], ["support", "Support", "♥"], ["story", "Story", "⚔"], ["sim", "Simulation", "✧"], ["general", "General", "✿"]];
  $effect(() => { if (app.config && !settings.draft) settings.load(); });
  {
    const p = new URLSearchParams(location.search).get("page");
    if (p && PAGES.some(([id]) => id === p)) settings.page = p as Page;
  }
  let toast = $state(false);
  $effect(() => {
    if (!settings.savedToast) return;
    toast = false;
    setTimeout(() => (toast = true), 0);
    const t = setTimeout(() => (toast = false), 2400);
    return () => clearTimeout(t);
  });
  function keys(e: KeyboardEvent) {
    if (e.ctrlKey && e.key.toLowerCase() === "s") { e.preventDefault(); settings.save(); }
  }
</script>

<svelte:window onkeydown={keys} />
<main class="screen on" id="settings">
  <aside class="panel side">
    {#each PAGES as [id, label, ic] (id)}
      <button class:on={settings.page === id} class:dirty={settings.dirty(id)} onclick={() => (settings.page = id)}
        title={settings.dirty(id) ? "Not saved yet" : ""}><span class="ic">{ic}</span>{label}<span class="dot-unsaved"></span></button>
    {/each}
  </aside>
  <div class="pagewrap">
    <section class="panel" style="display:flex;min-height:0">
      {#if !settings.draft}
        <div class="page on" style="flex:1"><div class="empty-log">Reading your settings…</div></div>
      {:else if settings.page === "relics"}<Relics />
      {:else if settings.page === "routes"}<Routes />
      {:else if settings.page === "shop"}<Shop />
      {:else if settings.page === "support"}<Support />
      {:else if settings.page === "story"}<StorySettings />
      {:else if settings.page === "sim"}<SimSettings />
      {:else}<General />{/if}
    </section>
    <div class="savebar">
      <span class="note" class:bad={settings.noteBad}>{settings.note || (settings.anyDirty ? "Not saved yet" : "")}</span>
      {#if settings.undo}<button class="undo" onclick={() => { settings.undo?.(); settings.undo = null; }}>Undo</button>{/if}
      <span class="toast" class:on={toast}>✓ Saved</span>
      <div class="spacer"></div>
      <button class="btn stop" style="color:var(--ink-soft)" onclick={() => settings.close()} title="Back to Dive">Close</button>
      <button class="btn primary" id="save" class:dirty={settings.anyDirty} disabled={!settings.anyDirty || settings.saving}
        onclick={() => settings.save()} title="Save (Ctrl+S). Applies from the next Start">Save</button>
    </div>
  </div>
</main>
