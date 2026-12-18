<script lang="ts">
  // History: all-time totals, then every kept session as a save slot (its picture, number,
  // date, how it ended, duration · runs · Ore). Clicking a slot opens its log.
  import { onMount } from "svelte";
  import { backend, type SessionInfo } from "../lib/backend.ts";
  import { app } from "../lib/store.svelte.ts";
  import { explainStop, natural } from "../lib/wording.ts";
  import { hms, seconds, shortDate, two } from "../lib/fmt.ts";

  type Seal = "clear" | "stopped" | "error" | "live";
  const SEAL: Record<Seal, [string, string]> = { clear: ["CLEAR", "完了"], stopped: ["STOPPED", "中断"], error: ["ERROR", "エラー"], live: ["LIVE", "進行中"] };

  let sessions = $state<SessionInfo[]>([]);
  let pictures = $state<Record<string, string | null>>({});
  let filter = $state<"all" | "clear" | "stopped" | "error">("all");
  let loaded = $state(false);

  function sealOf(s: SessionInfo): Seal {
    if (s.name === app.liveSession && app.running) return "live";
    if (!s.complete || s.code !== "0" || /^(config )?error/.test(s.reason ?? "")) return "error";
    return explainStop(s.reason ?? "")[0] !== "problem" || s.reason === "finished" ? "clear" : "stopped";
  }
  function why(s: SessionInfo, seal: Seal): string {
    if (seal === "live") return "Running now";
    if (!s.complete) return "Ended unexpectedly: no session end in its log";
    const [kind, title] = explainStop(s.reason ?? "");
    return kind === "asked" ? "You stopped it" : title ?? natural(s.reason ?? "");
  }

  async function load() {
    sessions = await backend.sessions();
    loaded = true;
    for (const s of sessions) {
      if (s.picture && !(s.name in pictures)) backend.picture(s.name).then((url) => (pictures[s.name] = url));
    }
  }
  onMount(load);
  // a run finishing or the bot stopping changes the list
  $effect(() => { void app.runSeq; void app.status; if (loaded) load(); });

  const live = (s: SessionInfo) => s.name === app.liveSession && app.running;
  const totals = $derived.by(() => {
    let ore = 0, runs = 0, time = 0;
    for (const s of sessions) {
      if (live(s)) continue;
      ore += s.ore ?? 0; runs += s.runs ?? 0; time += seconds(s.duration);
    }
    if (app.running) { ore += app.ore; runs += app.runs; }
    return { ore, runs, time };
  });
  const cards = $derived(sessions.map((s, i) => ({ s, no: sessions.length - i, seal: sealOf(s) }))
    .filter((c) => filter === "all" || c.seal === filter));

  function open(s: SessionInfo) {
    app.logRequest = live(s) ? null : s.name;
    app.tab = "log";
  }
</script>

<main class="screen on" id="history">
  <div class="totals">
    <div class="panel total" title="Tatsumiya Ore over every session still kept in logs/"><span class="ribbon">ORE</span><i class="ore-ic" style="font-size:30px"></i><b>{totals.ore.toLocaleString("en")}</b></div>
    <div class="panel total" title="Runs finished"><span class="ribbon">RUNS</span><span class="ic">★</span><b>{totals.runs.toLocaleString("en")}</b></div>
    <div class="panel total" title="Time spent diving"><span class="ribbon">TIME</span><span class="ic">◷</span><b>{hms(totals.time)}</b></div>
  </div>
  <div class="toolbar">
    {#each [["all", "All", "", ""], ["clear", "Clear", "✓", "var(--mint)"], ["stopped", "Stopped", "■", "var(--peach)"], ["error", "Error", "✕", "var(--coral)"]] as [id, label, ic, col] (id)}
      <button class="chip" class:on={filter === id} onclick={() => (filter = id as typeof filter)}>
        {#if ic}<span class="ic" style="color:{col}">{ic}</span>{/if}{label}
      </button>
    {/each}
  </div>
  <div class="slots">
    {#each cards as { s, no, seal }, i (s.name)}
      <button class="panel slot" onclick={() => open(s)} title={why(s, seal)}>
        {#if i === 0 && filter === "all"}<span class="new">NEW</span>{/if}
        <div class="thumb" class:none={!pictures[s.name]} style={pictures[s.name] ? `background-image:url(${pictures[s.name]})` : ""}>
          <span class="when">{shortDate(s.start)}{s.dry ? " · dry run" : ""}</span><span class="no">No.{two(no)}</span>
          <span class="seal {seal}">{SEAL[seal][0]}<span>{SEAL[seal][1]}</span></span>
        </div>
        <div class="body">
          <span title="Duration"><span class="ic">◷</span> <b>{live(s) ? "now" : s.duration ?? "?"}</b></span>
          <span title="Runs"><span class="ic">★</span> <b>{live(s) ? app.runs : s.runs ?? "?"}</b></span>
          <span title="Ore"><i class="ore-ic"></i> <b>{(live(s) ? app.ore : s.ore ?? 0).toLocaleString("en")}</b></span>
        </div>
      </button>
    {:else}
      {#if loaded}<div class="empty-log" style="grid-column:1/-1">{filter === "all" ? "No dives yet. Your sessions will line up here ( ˘ω˘ )" : "None of these."}</div>{/if}
    {/each}
  </div>
</main>
