<script lang="ts">
  // The background: polka dots and stripes (CSS), a big kanji per tab, a vertical line of
  // Japanese, and drifting kaomoji and sakura petals. All decoration; off with reduced motion.
  import { onMount } from "svelte";

  let { tab }: { tab: string } = $props();
  const WATERMARK: Record<string, string> = { dive: "迷宮", story: "物語", sim: "演習", log: "記録", history: "履歴", settings: "設定" };
  const KAO = ["(｡•ᴗ•｡)", "(≧▽≦)", "♡", "✧", "(◕‿◕)", "٩(◕‿◕｡)۶", "(・ω・)", "☆", "(๑˃ᴗ˂)ﻭ", "♪", "(´｡• ᵕ •｡`)", "ヽ(・∀・)ﾉ", "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧", "( ˘ω˘ )"];
  let box: HTMLDivElement;

  function spawn(kind: "kao" | "petal", delay = 0) {
    const el = document.createElement("span");
    el.className = kind;
    el.style.left = Math.random() * 100 + "vw";
    if (kind === "kao") {
      el.textContent = KAO[Math.floor(Math.random() * KAO.length)];
      el.style.fontSize = 16 + Math.random() * 26 + "px";
      el.style.setProperty("--dx", Math.random() * 120 - 60 + "px");
      el.style.setProperty("--rot", Math.random() * 40 - 20 + "deg");
      el.style.animationDuration = 26 + Math.random() * 22 + "s";
    } else {
      el.style.setProperty("--dx", Math.random() * 300 - 80 + "px");
      el.style.setProperty("--rot", Math.random() * 720 + "deg");
      el.style.animationDuration = 14 + Math.random() * 10 + "s";
    }
    if (delay) el.style.animationDelay = -delay + "s";
    box.appendChild(el);
    el.addEventListener("animationend", () => el.remove());
  }

  onMount(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    for (let i = 0; i < 7; i++) spawn("kao", Math.random() * 30);
    for (let i = 0; i < 6; i++) spawn("petal", Math.random() * 14);
    const a = setInterval(() => !document.hidden && spawn("kao"), 3200);
    const b = setInterval(() => !document.hidden && spawn("petal"), 1700);
    return () => { clearInterval(a); clearInterval(b); };
  });
</script>

<div class="deco" aria-hidden="true" bind:this={box}>
  <div class="stripes"></div>
  <div class="watermark">{WATERMARK[tab]}</div>
  <div class="vertical">ラミ ・ 迷宮探索自動化 ・ 今日もがんばろう</div>
</div>
