<script lang="ts">
  import { app, STATUS_TEXT } from "./lib/store.svelte.ts";
  import Deco from "./lib/Deco.svelte";
  import Dive from "./pages/Dive.svelte";
  import Story from "./pages/Story.svelte";
  import Simulation from "./pages/Simulation.svelte";
  import Log from "./pages/Log.svelte";
  import History from "./pages/History.svelte";
  import Settings from "./pages/Settings.svelte";
  import logo from "../../assets/logo.png";

  const TABS = [["dive", "Dive"], ["story", "Story"], ["sim", "Simulation"], ["log", "Log"], ["history", "History"], ["settings", "Settings"]] as const;
  const PILL: Record<string, string> = { idle: "idle", running: "run", paused: "pause", stopping: "stopping", stopped: "stopped", problem: "problem" };

  let theme = $state<"light" | "dark">((localStorage.getItem("theme") as "light" | "dark") ?? "light");
  $effect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("theme", theme); });
  $effect(() => { if (app.tab === "log") app.alerts = 0; });
  {
    const q = new URLSearchParams(location.search);
    if (q.get("theme") === "dark" || q.get("theme") === "light") theme = q.get("theme") as "light" | "dark";
    const t = q.get("tab");
    if (t && TABS.some(([id]) => id === t)) app.tab = t as typeof app.tab;
  }

  function keys(e: KeyboardEvent) {
    const typing = e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement;
    if (e.ctrlKey && /^[1-6]$/.test(e.key)) { app.tab = TABS[+e.key - 1][0]; e.preventDefault(); return; }
    if (e.ctrlKey && e.key === "Enter") { app.start(app.tab === "story" || app.tab === "sim" ? app.tab : "dive"); e.preventDefault(); return; }
    if (typing || e.ctrlKey || e.altKey || e.metaKey) return;
    const key = app.config?.stop_key ?? "End";
    const pressed = e.key.length === 1 ? e.key.toLowerCase() : e.key.replace("ScrollLock", "Scroll_Lock");
    if (pressed === key.toLowerCase() || pressed === key) app.stop();
  }
</script>

<svelte:window onkeydown={keys} />
<Deco tab={app.tab} />
<div class="app">
  <header>
    <div class="brand" title="R.A.M.I.: Routine Automation & Maze Intelligence{app.version ? ` · ${app.version}` : ""}"><img src={logo} alt="" /><h1>R.A.M.I.</h1></div>
    <!-- svelte-ignore a11y_no_noninteractive_element_to_interactive_role -->
    <nav role="tablist">
      {#each TABS as [id, label], i (id)}
        <button role="tab" aria-selected={app.tab === id} onclick={() => (app.tab = id)} title="{label} (Ctrl+{i + 1})">{label}{#if id === "log" && app.alerts}<span class="alert-n">{app.alerts}</span>{/if}</button>
      {/each}
    </nav>
    <div class="spacer"></div>
    {#if app.update}
      {@const u = app.update}
      <button class="pill update" class:bad={!!u.error} disabled={u.busy} onclick={() => app.installUpdate()}
        title={u.error ? `Not updated: ${u.error}. Click to try again` : u.busy ? "Downloading" : `${u.tag} is out: click to update`}>
        <span class="spark">✧</span><span>{u.busy ? `Updating ${u.pct}%` : u.error ? "Update failed" : `Update ${u.tag}`}</span></button>
    {/if}
    <span class="pill {PILL[app.status]}"><span class="dot"></span><span>{STATUS_TEXT[app.status]}</span></span>
    <button class="icon-btn" title="Light / dark" onclick={() => (theme = theme === "light" ? "dark" : "light")}>{theme === "light" ? "☾" : "☀"}</button>
  </header>

  {#if app.tab === "dive"}<Dive />
  {:else if app.tab === "story"}<Story />
  {:else if app.tab === "sim"}<Simulation />
  {:else if app.tab === "log"}<Log />
  {:else if app.tab === "history"}<History />
  {:else}<Settings />{/if}
</div>
