<script lang="ts">
  // Simulation: every open Battle Simulation in turn. Same layout as Story: the game's picture,
  // the screen with a row of the five simulations (current, done, closed), the stage instead of
  // the node, RAMI with Start / Stop.
  import { app, greet, SIM_GREETING } from "../lib/store.svelte.ts";
  import { SCREEN_TAGS, screenName } from "../lib/wording.ts";
  import logo from "../../../assets/logo.png";

  const motion = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  greet(SIM_GREETING);

  // the menu's cards, in the order the bot plays them
  // in play order: the elemental simulations, then All Attributes
  const SIMS = [["Aggressive", "AGG", "red"], ["Smart", "SMA", "blue"], ["Shy", "SHY", "green"],
    ["Cute", "CUT", "orange"], ["All Attributes", "ALL", "all"]] as const;

  let pics = $state<[string | null, string | null]>([null, null]);
  let front = $state(0);
  $effect(() => {
    const url = app.mode === "sim" ? app.frame : null;
    if (!url || url === pics[front]) return;
    const back = 1 - front;
    const img = new Image();
    img.onload = () => { pics[back] = url; front = back; };
    img.src = url;
  });

  let typed = $state("");
  let done = $state(false);
  $effect(() => {
    const { text, seq } = app.line;
    void seq;
    done = false;
    if (!motion) { typed = text; done = true; return; }
    let i = 0;
    typed = "";
    const t = setInterval(() => { typed = text.slice(0, ++i); if (i >= text.length) { clearInterval(t); done = true; } }, 18);
    return () => clearInterval(t);
  });

  // a cleared stage: the badge and stage card pop, and a CLEAR stamp
  let popping = $state(false);
  let stamp = $state(false);
  $effect(() => {
    if (!app.runSeq || app.mode !== "sim") return;
    popping = false; stamp = false;
    requestAnimationFrame(() => { popping = true; stamp = true; });
    const t = setTimeout(() => { popping = false; stamp = false; }, 1700);
    return () => clearTimeout(t);
  });

  const mine = $derived(app.mode === "sim");
  const stopKey = $derived(app.config?.stop_key ?? "End");
  const tries = $derived(app.config?.sim_attempts ?? 5);
  const name = $derived(mine && app.screen ? screenName(app.screen) : mine && app.running ? screenName("unknown") : "Not started");
  const tag = $derived(mine && app.screen ? (SCREEN_TAGS[app.screen] ?? "") : "スタンバイ");
  const busyElsewhere = $derived(app.running && !mine);
  // "Smart 92" -> "Smart", "92"
  const simName = $derived(mine ? app.node.replace(/ (\d+|\?)$/, "") : "");
  const stage = $derived(mine ? (/ (\d+)$/.exec(app.node)?.[1] ?? "") : "");
  const stateOf = (s: string) => (mine ? app.sims[s] ?? "" : "");
  const STATE_TIP: Record<string, string> = { current: "playing now", done: "done for today", closed: "closed today",
    skipped: "skipped (All Attributes is switched off)", "": "not played yet" };
  const playAll = $derived(app.config?.sim_all_attributes !== false);
  // with All Attributes off, its chip shows as skipped before the start too
  const chipState = (s: string) => stateOf(s) || (s === "All Attributes" && !playAll ? "skipped" : "");
</script>

<main class="screen on" id="sim">
  <section class="panel scene">
    <div class="cg">
      {#if !pics[0] && !pics[1]}<div class="cg-empty"><span>( ˘ω˘ )</span><i>zzz</i></div>{/if}
      {#each pics as src, i (i)}{#if src}<img {src} alt="The game" class:on={front === i} />{/if}{/each}
    </div>
    <div class="chapter" class:pop={popping} title="Stages cleared this session"><span>STAGES</span><b>{String(mine ? app.nodes : 0).padStart(2, "0")}</b></div>
  </section>

  <section class="counters">
    <div class="panel counter where-card">
      <span class="ribbon">SCREEN</span>
      {#if tag}<span class="tag">{tag}</span>{/if}
      <div class="where">{name}</div>
      <div class="sims" aria-label="The simulations">
        {#each SIMS as [full, short, tone] (full)}
          <span class="sim {tone} {chipState(full)}" title="{full}: {STATE_TIP[chipState(full)]}">
            {short}
          </span>
        {/each}
      </div>
    </div>
    <div class="panel counter" class:pop={popping}
      title={app.losses ? `Battles lost on this stage in a row (moves on at ${tries})` : "The simulation and stage R.A.M.I. is on"}>
      <span class="ribbon">STAGE</span>
      <span class="spark sim-name">{simName || "✦"}</span>
      <div class="num">{stage || "–"}</div>
      {#if mine && app.losses}<span class="tries">TRY {app.losses + 1}/{tries}</span>
      {:else if mine && app.simLeft !== null}<span class="tries left" title="Attempts left today in this simulation">{app.simLeft} LEFT</span>
      {:else}<span class="kao-c">(◕‿◕)</span>{/if}
    </div>
  </section>

  <section class="panel talk">
    <div class="name">RAMI</div>
    <div class="portrait"><img src={logo} alt="RAMI" /></div>
    <div class="line" title={app.line.tip ?? ""}>
      <span>{typed}</span>{#if done}{#if app.line.kao}{" "}<span class="kao-in">{app.line.kao}</span>{/if}<span class="next">▼</span>{/if}
    </div>
    <div class="controls">
      <button class="btn primary" id="start" disabled={app.running} onclick={() => app.start("sim")}
        title={busyElsewhere ? "Another mode is running" : "Start the simulations (Ctrl+Enter). Open Battle Simulation in the game first."}>Start <small class="kao-btn">(•̀ᴗ•́)و</small></button>
      <button class="btn stop" disabled={!app.running || app.status === "stopping"} onclick={() => app.stop()}
        title="Stop after the current step ({stopKey} key)">Stop <small class="kao-btn">(˘ω˘)</small></button>
      <div class="seg" title={app.running ? "Change it while the bot is stopped" : "Play the All Attributes simulation (the top card) too, or skip it and play only the elemental ones"}>
        <button class:on={playAll} disabled={app.running} onclick={() => app.setSimAll(true)}>All Attr. ON</button>
        <button class:on={!playAll} disabled={app.running} onclick={() => app.setSimAll(false)}>OFF</button>
      </div>
      <div class="seg" title={app.running ? "Change it while the bot is stopped" : "How R.A.M.I. presses the game"}>
        {#each [["automatic", "Automatic"], ["cursor", "Cursor"]] as [mode, label] (mode)}
          <button class:on={app.config?.input_mode === mode} disabled={app.running}
            onclick={() => app.setMode(mode as "automatic" | "cursor")}>{label}</button>
        {/each}
      </div>
    </div>
  </section>
</main>
<div class="stamp" class:show={stamp}>CLEAR<span>完了</span></div>
