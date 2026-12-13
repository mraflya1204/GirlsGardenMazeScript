<script lang="ts">
  // Log: a session as a backlog. This session live, or a past one read-only; filters, search,
  // RUN headers, warnings tinted, a jump-to-new-lines pill when scrolled up.
  import { tick } from "svelte";
  import { backend, type SessionInfo } from "../lib/backend.ts";
  import { app } from "../lib/store.svelte.ts";
  import { entry, floorOf, RUN, START, type Entry } from "../lib/wording.ts";
  import { copyText, shortDate, two } from "../lib/fmt.ts";

  type Filter = "all" | "action" | "screen" | "warning";
  type Item = { type: "sess"; text: string } | { type: "run"; n: number } | { type: "entry"; e: Entry };
  const ICON_COLOUR: Record<string, string> = {
    action: "var(--pink)", run: "var(--lav)", screen: "var(--sky)", warning: "var(--peach)", error: "var(--coral)",
    stopped: "var(--ink-soft)", resumed: "var(--mint)", info: "var(--ink-faint)", divider: "var(--pink)", note: "var(--ink-faint)",
  };

  let filter = $state<Filter>("all");
  let search = $state("");
  let past = $state<SessionInfo | null>(null);       // a past session being read
  let pastEntries = $state<Entry[]>([]);
  let sessions = $state<SessionInfo[]>([]);
  let pickerOpen = $state(false);
  let clearedAt = $state(0);                          // "Clear view": live lines before this are hidden
  let copied = $state(false);
  let scroller: HTMLDivElement | undefined = $state();
  let searchBox: HTMLInputElement | undefined = $state();
  let atBottom = $state(true);
  let unseen = $state(0);

  $effect(() => { void app.liveSession; clearedAt = 0; });  // a new session shows in full
  const source = $derived(past ? pastEntries : app.entries.slice(clearedAt));

  // RUN 01, RUN 02 …: a header where each run begins (the first at the session's start, the
  // next at the first Explore after a run finished)
  const items = $derived.by(() => {
    const q = search.trim().toLowerCase();
    const out: Item[] = [];
    let run = 0, pending = true;
    for (const e of source) {
      if (e.kind === "divider") {
        out.push({ type: "sess", text: e.text });
        if (START.test(e.msg)) { run = 0; pending = true; }
        continue;
      }
      if (pending && (floorOf(e.msg) === "battle" && /Explore at /.test(e.msg) || run === 0 && /^screen: (?!maze_dive|quest_prep|unknown)/.test(e.msg))) {
        out.push({ type: "run", n: ++run });
        pending = false;
      }
      if (RUN.test(e.msg)) pending = true;
      if (filter !== "all" && e.group !== filter) continue;
      if (q && !(e.text + " " + e.muted + " " + e.time).toLowerCase().includes(q)) continue;
      out.push({ type: "entry", e });
    }
    return out;
  });
  const shown = $derived(items.filter((i) => i.type === "entry").length);
  const counts = $derived.by(() => {
    const c = { all: 0, action: 0, screen: 0, warning: 0 };
    for (const e of source) {
      if (e.kind === "divider") continue;
      c.all++;
      if (e.group) c[e.group]++;
    }
    return c;
  });

  // keep to the newest line while at the bottom; otherwise count what arrived
  let lastLen = 0;
  $effect(() => {
    const n = source.length;
    if (past) { lastLen = n; return; }
    const added = n - lastLen;
    lastLen = n;
    if (added <= 0) return;
    if (atBottom) tick().then(() => scroller?.scrollTo({ top: scroller.scrollHeight }));
    else unseen += added;
  });
  function onScroll() {
    if (!scroller) return;
    atBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 40;
    if (atBottom) unseen = 0;
  }
  function jump() {
    unseen = 0;
    scroller?.scrollTo({ top: scroller.scrollHeight, behavior: "smooth" });
  }

  async function openPicker(ev: MouseEvent) {
    ev.stopPropagation();
    pickerOpen = !pickerOpen;
    if (pickerOpen) sessions = (await backend.sessions()).filter((s) => s.name !== app.liveSession);
  }
  async function choose(s: SessionInfo | null) {
    pickerOpen = false;
    past = s;
    if (s) {
      pastEntries = (await backend.readSession(s.name)).split("\n").filter(Boolean).map((l) => entry(l));
      await tick();
      scroller?.scrollTo({ top: 0 });
    } else {
      await tick();
      scroller?.scrollTo({ top: scroller.scrollHeight });
    }
  }
  const runsText = (s: SessionInfo) =>
    !s.complete ? "ended unexpectedly" : `${s.runs} run${s.runs === 1 ? "" : "s"}${s.dry ? " · dry run" : ""}`;

  const logName = $derived(past ? past.name : app.liveSession);
  async function doCopy() {
    const lines = items.flatMap((i) => i.type === "entry" ? [`${i.e.time}  ${i.e.text}${i.e.muted ? "  " + i.e.muted : ""}`] : []);
    await copyText(lines.join("\n"));
    copied = true;
    setTimeout(() => (copied = false), 1500);
  }

  // History asked for a session: open it once the list is known
  $effect(() => {
    const want = app.logRequest;
    if (!want) return;
    app.logRequest = null;
    backend.sessions().then((all) => { const s = all.find((x) => x.name === want); if (s) choose(s); });
  });

  // Ctrl+F: the search box
  function keys(e: KeyboardEvent) {
    if (e.ctrlKey && e.key.toLowerCase() === "f") { e.preventDefault(); searchBox?.focus(); searchBox?.select(); }
    if (e.key === "Escape" && document.activeElement === searchBox) { search = ""; searchBox?.blur(); }
  }
</script>

<svelte:window onkeydown={keys} onclick={() => (pickerOpen = false)} />

<main class="screen on" id="log">
  <div class="toolbar">
    <div class="picker" class:open={pickerOpen}>
      <button class="chip on" onclick={openPicker}>{past ? shortDate(past.start) : "This session"} ▾</button>
      <div class="menu panel">
        <button onclick={() => choose(null)}>This session<span>{app.running ? "now" : app.liveSession ? "last" : ""}</span></button>
        {#each sessions as s (s.name)}
          <button onclick={() => choose(s)}>{shortDate(s.start)}<span>{runsText(s)}</span></button>
        {:else}
          <button disabled>No earlier sessions kept<span></span></button>
        {/each}
      </div>
    </div>
    <span style="width:10px"></span>
    {#each [["all", "All", "", ""], ["action", "Actions", "●", "var(--pink)"], ["screen", "Screens", "◆", "var(--sky)"], ["warning", "Warnings", "▲", "var(--peach)"]] as [id, label, ic, col] (id)}
      <button class="chip" class:on={filter === id} onclick={() => (filter = id as Filter)}>
        {#if ic}<span class="ic" style="color:{col}">{ic}</span>{/if}{label} <span class="n">{counts[id as Filter]}</span>
      </button>
    {/each}
    <div class="spacer"></div>
    <input class="field" bind:this={searchBox} bind:value={search} placeholder="Search…  Ctrl+F" />
  </div>

  <section class="panel backlog">
    <span class="ribbon">LOG</span>
    {#if past}
      <div class="past on">◷ <span>{shortDate(past.start)}, read-only</span> <span class="spacer"></span>
        <button class="small-btn" onclick={() => choose(null)}>Back to this session</button></div>
    {/if}
    <div class="scroll" bind:this={scroller} onscroll={onScroll}>
      {#each items as it, i (i)}
        {#if it.type === "sess"}
          <div class="sess">✦ {it.text} ✦</div>
        {:else if it.type === "run"}
          <div class="runhead"><b>RUN {two(it.n)}</b></div>
        {:else}
          {@const e = it.e}
          <div class="entry {e.kind}">
            <time>{e.time}</time>
            <span class="ic" style="color:{ICON_COLOUR[e.kind]}">{e.icon}</span>
            <span><span class="txt">{e.text}</span>{#if e.muted}<span class="muted">{e.muted}</span>{/if}{#if e.kind === "run"}<span class="stampmini">完了</span>{/if}</span>
          </div>
        {/if}
      {:else}
        <div class="empty-log">{past ? "This session has no lines." : "Nothing yet. Lines appear here once the bot starts ( ´ ▽ ` )"}</div>
      {/each}
    </div>
    {#if unseen && !past}
      <div class="jump"><button class="btn primary" onclick={jump}>↓ {unseen} new line{unseen === 1 ? "" : "s"}</button></div>
    {/if}
  </section>

  <div class="logfoot">
    <button class="ghost" onclick={doCopy} disabled={!shown}>{copied ? "Copied ✓" : "Copy"}</button>
    <button class="ghost" disabled={!logName} onclick={() => logName && backend.openLog(logName)}>Open log file</button>
    <button class="ghost" disabled={!logName} onclick={() => logName && backend.saveLogAs(logName)}>Save as…</button>
    {#if !past}<button class="ghost" disabled={!source.length} onclick={() => { clearedAt = app.entries.length; unseen = 0; }}>Clear view</button>{/if}
    <span class="count">{shown} line{shown === 1 ? "" : "s"}</span>
  </div>
</main>
