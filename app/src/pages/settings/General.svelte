<script lang="ts">
  // General: floor step, exit early, the stop key, logs to keep.
  import { backend } from "../../lib/backend.ts";
  import { settings } from "../../lib/settings.svelte.ts";
  import Stepper from "../../lib/Stepper.svelte";

  const d = settings.draft!;
  let listening = $state(false);
  let keyNote = $state("");
  const NAMED = ["End", "Home", "Pause", "Insert", "Delete", "Scroll_Lock", ...Array.from({ length: 12 }, (_, i) => `F${i + 1}`)];
  const label = (k: string) => (k.length === 1 ? k.toUpperCase() : k.replace("_", " "));

  function onKey(e: KeyboardEvent) {
    if (!listening) return;
    e.preventDefault();
    e.stopPropagation();
    if (e.key === "Escape") { listening = false; keyNote = ""; return; }
    const k = e.key === "ScrollLock" ? "Scroll_Lock" : e.key;
    const name = NAMED.find((n) => n.toLowerCase() === k.toLowerCase()) ?? (/^[a-z0-9]$/i.test(k) ? k.toLowerCase() : null);
    if (!name) { keyNote = `${k} can't be the stop key`; return; }
    listening = false;
    keyNote = "";
    if (name !== d.stop_key) { d.stop_key = name; settings.changed(`Stop key: ${label(name)}`); }
  }
</script>

<svelte:window onkeydowncapture={onKey} />
<div class="page on" style="flex:1">
  <span class="ribbon">GENERAL</span>
  <div class="optcard" title="Once every Tune-up item is maxed, the Start Area goes up by this much">
    <span class="ic">⇧</span><span class="label">Raise the Start Area by</span>
    <Stepper bind:value={d.area_step} min={1} max={200} onchange={() => settings.changed()} /><span class="unit">floors</span>
  </div>
  <div class="optcard" title="Suspend the run (Suspend, then End Dive) once this many allies have died">
    <span class="ic">⏏</span><span class="label">Exit a run early</span>
    <span class="onoff-seg">
      <button class:on={d.exit_early} onclick={() => { if (!d.exit_early) { d.exit_early = true; settings.changed(); } }}>ON</button>
      <button class:on={!d.exit_early} class:off={!d.exit_early} onclick={() => { if (d.exit_early) { d.exit_early = false; settings.changed(); } }}>OFF</button>
    </span>
    <span class="inline" class:disabled-zone={!d.exit_early}><span class="unit">after</span>
      <Stepper bind:value={d.exit_after_deaths} min={1} max={4} onchange={() => settings.changed()} /><span class="unit">ally death{d.exit_after_deaths === 1 ? "" : "s"}</span></span>
  </div>
  <div class="optcard" title="Story: stop once one battle has been lost this many times in a row (some stages are mostly luck)">
    <span class="ic">⚔</span><span class="label">Story: give up a battle after</span>
    <Stepper bind:value={d.story_attempts} min={1} max={999} onchange={() => settings.changed()} /><span class="unit">loss{d.story_attempts === 1 ? "" : "es"}</span>
  </div>
  <div class="optcard" title="Stops the bot after its current step: in the game or in this window">
    <span class="ic">■</span><span class="label">Stop key</span>
    <span class="keycap" class:listen={listening}>{listening ? "press a key…" : label(d.stop_key)}</span>
    <button class="small-btn" onclick={() => { listening = !listening; keyNote = ""; }}>{listening ? "Cancel" : "Change…"}</button>
    {#if keyNote}<span class="unit" style="color:var(--peach)">{keyNote}</span>{/if}
  </div>
  <div class="optcard" title="Older session logs (and their pictures) are deleted">
    <span class="ic">≡</span><span class="label">Keep session logs</span>
    <Stepper bind:value={d.log_keep} min={1} max={1000} onchange={() => settings.changed()} />
    <button class="small-btn" onclick={() => backend.openFolder("logs")}>Open logs folder ↗</button>
  </div>
</div>
