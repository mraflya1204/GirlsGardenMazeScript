<script lang="ts">
  // Routes: the relic icons under each battle on the route map, best first. They only break
  // ties: the route type always comes first (crystal Event, Risky Battle, Battle).
  import { flip } from "svelte/animate";
  import { settings } from "../../lib/settings.svelte.ts";
  import { Sorter } from "../../lib/sorter.svelte.ts";

  const icons = import.meta.glob("../../assets/relics/*.png", { eager: true, import: "default" }) as Record<string, string>;
  const src = (name: string) => icons[`../../assets/relics/${name.toLowerCase()}.png`];

  const d = settings.draft!;
  const sorter = new Sorter(() => d.route.order, "y", (n) => n, (n, from, to) => settings.changed(`Moved ${n} from #${from + 1} to #${to + 1}`));
  function set(on: boolean) {
    if (d.route.enabled !== on) { d.route.enabled = on; settings.changed(); }
  }
  function move(i: number, by: number) {
    const j = i + by;
    if (j < 0 || j >= d.route.order.length) return;
    const [n] = d.route.order.splice(i, 1);
    d.route.order.splice(j, 0, n);
    settings.changed(`Moved ${n} from #${i + 1} to #${j + 1}`);
  }
</script>

<div class="page on" style="flex:1">
  <span class="ribbon">ROUTES</span>
  <div class="optcard" title="Between routes of the same type, take the one whose relic icons rank best in this list: the most of the first icon, then of the second, and so on. The route type still comes first: the crystal Event, then Risky Battle, then Battle.">
    <span class="ic">✦</span><span class="label">Pick by relic rewards</span>
    <span class="onoff-seg">
      <button class:on={d.route.enabled} onclick={() => set(true)}>ON</button>
      <button class:on={!d.route.enabled} class:off={!d.route.enabled} onclick={() => set(false)}>OFF</button>
    </span>
  </div>
  <div class="list icons" class:disabled-zone={!d.route.enabled}>
    {#each d.route.order as name, i (name)}
      <div class="row" class:dropslot={sorter.dragging === i} class:moved={sorter.isMoved(name)} draggable="true" role="button" tabindex="0"
        animate:flip={{ duration: 200 }} title="Drag to change the order (Alt+↑/↓)"
        ondragstart={(e) => sorter.start(e, i)} ondragover={(e) => sorter.over(e, i)} ondragend={(e) => sorter.end(e)}
        onkeydown={(e) => { if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); move(i, e.key === "ArrowUp" ? -1 : 1); } }}>
        <span class="rank">{i + 1}</span>
        <span class="relicname"><img src={src(name)} alt="" draggable="false" />{name}{#if sorter.isMoved(name)}<span class="movetag">→ #{i + 1}</span>{/if}</span>
        <span></span>
      </div>
    {/each}
  </div>
</div>
