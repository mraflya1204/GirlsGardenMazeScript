<script lang="ts">
  // Story: the Main Quest, node after node. Same layout as Dive: the game's picture, the screen
  // it's on (a film strip instead of the route), the node instead of Ore, RAMI with Start / Stop.
  import { app, GREETING, STORY_GREETING } from "../lib/store.svelte.ts";
  import { SCREEN_TAGS, screenName } from "../lib/wording.ts";
  import logo from "../../../assets/logo.png";

  const motion = !matchMedia("(prefers-reduced-motion: reduce)").matches;

  // RAMI greets for this tab while nothing is running
  if (!app.running && app.line.text === GREETING.text) app.say(STORY_GREETING);

  let pics = $state<[string | null, string | null]>([null, null]);
  let front = $state(0);
  $effect(() => {
    const url = app.mode === "story" ? app.frame : null;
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

  // a cleared node: the badge and node card pop, and a CLEAR stamp
  let popping = $state(false);
  let stamp = $state(false);
  $effect(() => {
    if (!app.runSeq || app.mode !== "story") return;
    popping = false; stamp = false;
    requestAnimationFrame(() => { popping = true; stamp = true; });
    const t = setTimeout(() => { popping = false; stamp = false; }, 1700);
    return () => clearTimeout(t);
  });

  const mine = $derived(app.mode === "story");
  const stopKey = $derived(app.config?.stop_key ?? "End");
  const tries = $derived(app.config?.story_attempts ?? 10);
  const name = $derived(mine && app.screen ? screenName(app.screen) : mine && app.running ? screenName("unknown") : "Not started");
  const tag = $derived(mine && app.screen ? (SCREEN_TAGS[app.screen] ?? "") : "スタンバイ");
  const busyElsewhere = $derived(app.running && !mine);
</script>

<main class="screen on" id="story">
  <section class="panel scene">
    <div class="cg">
      {#if !pics[0] && !pics[1]}<div class="cg-empty"><span>( ˘ω˘ )</span><i>zzz</i></div>{/if}
      {#each pics as src, i (i)}{#if src}<img {src} alt="The game" class:on={front === i} />{/if}{/each}
    </div>
    <div class="chapter" class:pop={popping} title="Nodes cleared this session"><span>NODES</span><b>{String(mine ? app.nodes : 0).padStart(2, "0")}</b></div>
  </section>

  <section class="counters">
    <div class="panel counter where-card">
      <span class="ribbon">SCREEN</span>
      {#if tag}<span class="tag">{tag}</span>{/if}
      <div class="where">{name}</div>
      <div class="film" class:rolling={mine && app.running} aria-hidden="true">
        {#each Array(7) as _, i (i)}<i class:on={mine && app.running && i === 3}></i>{/each}
        <span class="film-jp">物語</span>
      </div>
    </div>
    <div class="panel counter" class:pop={popping} title={app.losses ? `Battles lost on this node in a row (stops at ${tries})` : "The node R.A.M.I. is on"}>
      <span class="ribbon">NODE</span>
      <span class="spark story-kind">{mine && app.nodeKind === "battle" ? "⚔" : "✦"}</span>
      <div class="num">{mine && app.node ? app.node : "–"}</div>
      {#if mine && app.losses}<span class="tries">TRY {app.losses + 1}/{tries}</span>{:else}<span class="kao-c">(◕‿◕)</span>{/if}
    </div>
  </section>

  <section class="panel talk">
    <div class="name">RAMI</div>
    <div class="portrait"><img src={logo} alt="RAMI" /></div>
    <div class="line" title={app.line.tip ?? ""}>
      <span>{typed}</span>{#if done}{#if app.line.kao}{" "}<span class="kao-in">{app.line.kao}</span>{/if}<span class="next">▼</span>{/if}
    </div>
    <div class="controls">
      <button class="btn primary" id="start" disabled={app.running} onclick={() => app.start(true)}
        title={busyElsewhere ? "Maze Dive is running" : "Start the story (Ctrl+Enter). Open Main Quest in the game first."}>Start <small class="kao-btn">(•̀ᴗ•́)و</small></button>
      <button class="btn stop" disabled={!app.running || app.status === "stopping"} onclick={() => app.stop()}
        title="Stop after the current step ({stopKey} key)">Stop <small class="kao-btn">(˘ω˘)</small></button>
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
