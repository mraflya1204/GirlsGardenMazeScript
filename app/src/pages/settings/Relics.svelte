<script lang="ts">
  // Relics: the pick order, best first. Drag rows, ✕ (or Delete) removes with Undo, add any
  // name (suggestions from the relics seen in the game; a duplicate is pointed out).
  import { flip } from "svelte/animate";
  import { settings } from "../../lib/settings.svelte.ts";
  import { Sorter } from "../../lib/sorter.svelte.ts";
  import { app } from "../../lib/store.svelte.ts";

  const d = settings.draft!;
  const sorter = new Sorter(() => d.relics, "y", (n) => n, (n, from, to) => settings.changed(`Moved ${n} from #${from + 1} to #${to + 1}`));
  let input = $state(new URLSearchParams(location.search).get("relic") ?? "");
  let list: HTMLDivElement | undefined = $state();

  const typed = $derived(input.trim().toLowerCase());
  const already = $derived(typed ? d.relics.findIndex((n) => n.toLowerCase() === typed) : -1);
  const suggestions = $derived(typed && already < 0
    ? (app.config?.known_relics ?? []).filter((n) => n.toLowerCase().includes(typed) && !d.relics.includes(n)).slice(0, 5) : []);

  function remove(i: number) {
    const [name] = d.relics.splice(i, 1);
    settings.changed(`Removed ${name}`);
    settings.undo = () => { d.relics.splice(i, 0, name); settings.changed(); };
  }
  function add(name = input) {
    name = name.trim();
    if (!name || d.relics.some((n) => n.toLowerCase() === name.toLowerCase())) return;
    d.relics.push(name);
    input = "";
    settings.changed(`Added ${name} at #${d.relics.length}`);
    requestAnimationFrame(() => list?.lastElementChild?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  }
</script>

<div class="page on" style="flex:1">
  <span class="ribbon">RELICS</span>
  <div class="list" bind:this={list}>
    {#each d.relics as name, i (name)}
      <div class="row" class:dropslot={sorter.dragging === i} class:moved={sorter.isMoved(name)} draggable="true" role="button" tabindex="0"
        animate:flip={{ duration: 200 }} title="Drag to change the order"
        ondragstart={(e) => sorter.start(e, i)} ondragover={(e) => sorter.over(e, i)} ondragend={(e) => sorter.end(e)}
        onkeydown={(e) => { if (e.key === "Delete") remove(i); }}>
        <span class="rank">{i + 1}</span>
        <span>{name}{#if sorter.isMoved(name)}<span class="movetag">→ #{i + 1}</span>{/if}</span>
        <button class="x" title="Remove (Delete)" onclick={() => remove(i)}>✕</button>
      </div>
    {/each}
  </div>
  <div class="addrow">
    <input class="field" style="flex:1" bind:value={input} placeholder="Add a relic…  Enter adds" onkeydown={(e) => { if (e.key === "Enter") add(); }} />
    <button class="btn primary" style="padding:10px 26px;font-size:16px" disabled={!typed || already >= 0} onclick={() => add()}>Add</button>
  </div>
  <div class="sugg">
    {#if already >= 0}<span class="warn">▲ Already in the list at #{already + 1}</span>
    {:else}{#each suggestions as s (s)}<button class="small-btn" onclick={() => add(s)}>{s}</button>{/each}{/if}
  </div>
</div>
