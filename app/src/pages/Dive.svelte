<script lang="ts">
  // Dive: the game's picture, the screen it's on with the route trail, Ore, and RAMI's text box
  // with Start / Stop / Control.
  import { app, GREETING, STORY_GREETING } from "../lib/store.svelte.ts";
  import { SCREEN_TAGS, screenName } from "../lib/wording.ts";
  import Trail from "../lib/Trail.svelte";
  import logo from "../../../assets/logo.png";

  const motion = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!app.running && app.line.text === STORY_GREETING.text) app.say(GREETING);

  // the picture: two layers crossfading, the new one shown once it has loaded
  let pics = $state<[string | null, string | null]>([null, null]);
  let front = $state(0);
  $effect(() => {
    const url = app.mode === "dive" ? app.frame : null;
    if (!url || url === pics[front]) return;
    const back = 1 - front;
    const img = new Image();
    img.onload = () => { pics[back] = url; front = back; };
    img.src = url;
  });

  // the text box: typed out, then the kaomoji and a blinking ▼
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

  // a finished run: the RUN badge and Ore pop, and a CLEAR stamp
  let popping = $state(false);
  let stamp = $state(false);
  $effect(() => {
    if (!app.runSeq || app.mode !== "dive") return;
    popping = false; stamp = false;
    requestAnimationFrame(() => { popping = true; stamp = true; });
    const t = setTimeout(() => { popping = false; stamp = false; }, 1700);
    return () => clearTimeout(t);
  });

  const stopKey = $derived(app.config?.stop_key ?? "End");
  const name = $derived(app.screen ? screenName(app.screen) : app.running ? screenName("unknown") : "Not started");
  const tag = $derived(app.screen ? (SCREEN_TAGS[app.screen] ?? "") : "スタンバイ");
</script>

<main class="screen on" id="dive">
  <section class="panel scene">
    <div class="cg">
      {#if !pics[0] && !pics[1]}<div class="cg-empty"><span>( ˘ω˘ )</span><i>zzz</i></div>{/if}
      {#each pics as src, i (i)}{#if src}<img {src} alt="The game" class:on={front === i} />{/if}{/each}
    </div>
    <div class="chapter" class:pop={popping} title="Runs this session"><span>RUN</span><b>{String(app.runs).padStart(2, "0")}</b></div>
  </section>

  <section class="counters">
    <div class="panel counter where-card">
      <span class="ribbon">SCREEN</span>
      {#if tag}<span class="tag">{tag}</span>{/if}
      <div class="where">{name}</div>
      <Trail floors={app.floors} cleared={app.cleared} seq={app.floorSeq + app.runSeq} />
    </div>
    <div class="panel counter" class:pop={popping} title="Tatsumiya Ore earned this session">
      <span class="ribbon">ORE</span>
      <span class="spark"><i class="ore-ic" style="font-size:30px"></i></span>
      <div class="num">{app.ore.toLocaleString("en")}</div>
      <span class="kao-c">(◕‿◕)</span>
    </div>
  </section>

  <section class="panel talk">
    <div class="name">RAMI</div>
    <div class="portrait"><img src={logo} alt="RAMI" /></div>
    <div class="line" title={app.line.tip ?? ""}>
      <span>{typed}</span>{#if done}{#if app.line.kao}{" "}<span class="kao-in">{app.line.kao}</span>{/if}<span class="next">▼</span>{/if}
    </div>
    <div class="controls">
      <button class="btn primary" id="start" disabled={app.running} onclick={() => app.start()}
        title="Start the bot (Ctrl+Enter). It plays from any Maze Dive screen.">Start <small class="kao-btn">(•̀ᴗ•́)و</small></button>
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
