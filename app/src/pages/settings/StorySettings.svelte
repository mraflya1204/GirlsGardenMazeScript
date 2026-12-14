<script lang="ts">
  // Story: how many times one battle may be lost in a row before R.A.M.I. gives up.
  import { settings } from "../../lib/settings.svelte.ts";
  import Stepper from "../../lib/Stepper.svelte";

  const d = settings.draft!;
</script>

<div class="page on" style="flex:1">
  <span class="ribbon">STORY</span>
  <div class="optcard" title="Story stops once one battle has been lost this many times in a row (some stages are mostly luck). A win resets the count.">
    <span class="ic">⚔</span><span class="label">Retry a lost battle up to</span>
    <Stepper bind:value={d.story_attempts} min={1} max={999} onchange={() => settings.changed()} /><span class="unit">time{d.story_attempts === 1 ? "" : "s"}</span>
  </div>
</div>
