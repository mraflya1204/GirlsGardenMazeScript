<script lang="ts">
  // Simulation: how many times one stage may be lost in a row before R.A.M.I. moves on.
  import { settings } from "../../lib/settings.svelte.ts";
  import Stepper from "../../lib/Stepper.svelte";

  const d = settings.draft!;
</script>

<div class="page on" style="flex:1">
  <span class="ribbon">SIMULATION</span>
  <div class="optcard" title="Once one stage has been lost this many times in a row, R.A.M.I. leaves that simulation and goes on to the next open one. A win resets the count. Every battle, won or lost, uses one of the 10 daily attempts.">
    <span class="ic">✧</span><span class="label">Retry a lost stage up to</span>
    <Stepper bind:value={d.sim_attempts} min={1} max={10} onchange={() => settings.changed()} /><span class="unit">time{d.sim_attempts === 1 ? "" : "s"}</span>
  </div>
</div>
