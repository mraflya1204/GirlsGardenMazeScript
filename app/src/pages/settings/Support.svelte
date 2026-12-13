<script lang="ts">
  // Support: borrow ON/OFF, the units to rent (best first: drag to reorder, click to edit) and
  // the form for the selected unit or a new one.
  import { flip } from "svelte/animate";
  import type { Unit } from "../../lib/backend.ts";
  import { settings } from "../../lib/settings.svelte.ts";
  import { Sorter } from "../../lib/sorter.svelte.ts";

  const d = settings.draft!;
  const TYPES = ["Physical", "EN", "Agile"], ATTRS = ["Cute", "Aggressive", "Smart", "Shy"];
  // units have no id of their own: a stable one for the list while this page is open
  const ids = new WeakMap<object, string>();
  let nextId = 0;
  const idOf = (u: Unit) => { let id = ids.get(u); if (!id) { id = `u${nextId++}`; ids.set(u, id); } return id; };

  const blank = (): Unit => ({ name: "", owner: "", rarity: "Any", type: "Physical", attribute: "Cute" });
  let editing = $state<number | null>(d.units.length ? 0 : null);
  let form = $state<Unit>(d.units.length ? { ...d.units[0] } : blank());
  let nameBox: HTMLInputElement | undefined = $state();

  const sorter = new Sorter(() => d.units, "y", idOf, (u, from, to) => {
    if (editing === from) editing = to;
    else if (editing !== null && from < editing && to >= editing) editing--;
    else if (editing !== null && from > editing && to <= editing) editing++;
    settings.changed(`Moved ${u.name} from #${from + 1} to #${to + 1}`);
  });

  function select(i: number) { editing = i; form = { ...d.units[i] }; }
  function newUnit() { editing = null; form = blank(); requestAnimationFrame(() => nameBox?.focus()); }
  function commit() {
    const u = { ...form, name: form.name.trim(), owner: form.owner.trim() };
    if (!u.name) { nameBox?.focus(); return; }
    if (editing === null) { d.units.push(u); editing = d.units.length - 1; settings.changed(`Added ${u.name} at #${editing + 1}`); }
    else { d.units[editing] = u; settings.changed(`Updated ${u.name}`); }
    form = { ...u };
  }
  function remove() {
    if (editing === null) return;
    const i = editing;
    const [u] = d.units.splice(i, 1);
    settings.changed(`Removed ${u.name}`);
    settings.undo = () => { d.units.splice(i, 0, u); select(i); settings.changed(); };
    if (d.units.length) select(Math.min(i, d.units.length - 1)); else newUnit();
  }
  function setBorrow(on: boolean) {
    if (d.borrow === on) return;
    d.borrow = on;
    settings.changed(on ? "Borrowing support units" : "Not borrowing: Leave on the support screens");
  }
</script>

<div class="page on" style="flex:1">
  <span class="ribbon">SUPPORT</span>
  <div class="opt"><span class="label">Borrow support units</span>
    <span class="onoff-seg">
      <button class:on={d.borrow} onclick={() => setBorrow(true)}>ON</button>
      <button class:on={!d.borrow} class:off={!d.borrow} onclick={() => setBorrow(false)}>OFF</button>
    </span>
  </div>
  <div class="support" class:disabled-zone={!d.borrow}>
    <div class="list">
      {#each d.units as u, i (idOf(u))}
        <div class="unit" class:sel={editing === i} class:dropslot={sorter.dragging === i} class:moved={sorter.isMoved(u)}
          draggable="true" role="button" tabindex="0" animate:flip={{ duration: 200 }} title="Click to edit · drag to change the order"
          onclick={() => select(i)} onkeydown={(e) => { if (e.key === "Enter") select(i); }}
          ondragstart={(e) => sorter.start(e, i)} ondragover={(e) => sorter.over(e, i)} ondragend={(e) => sorter.end(e)}>
          <span class="rank">{i + 1}</span>
          <span><span class="nm">{u.name}</span>{#if u.rarity === "LR"}<span class="badge lr">LR</span>{/if}<span class="ow">{u.owner ? "by " + u.owner : "any owner"}</span>{#if sorter.isMoved(u)}<span class="movetag">→ #{i + 1}</span>{/if}</span>
          <span><span class="badge">{u.type}</span><span class="badge">{u.attribute}</span></span>
        </div>
      {:else}
        <div class="empty-log">No units yet. Add the first one with the form ♡</div>
      {/each}
    </div>
    <div class="form">
      <h3>{editing === null ? "＋ New unit" : `✎ Editing #${editing + 1}`}</h3>
      <label class="fl">Name <input class="field" bind:this={nameBox} bind:value={form.name} placeholder="Card title" onkeydown={(e) => { if (e.key === "Enter") commit(); }} /></label>
      <label class="fl">Owner <input class="field" bind:value={form.owner} placeholder="Any owner" onkeydown={(e) => { if (e.key === "Enter") commit(); }} /></label>
      <div class="fl">Rarity <div class="seg">{#each ["LR", "Any"] as v (v)}<button class:on={form.rarity === v} onclick={() => (form.rarity = v as Unit["rarity"])}>{v}</button>{/each}</div></div>
      <div class="fl">Type <div class="seg">{#each TYPES as v (v)}<button class:on={form.type === v} onclick={() => (form.type = v)}>{v}</button>{/each}</div></div>
      <div class="fl">Attribute <div class="seg">{#each ATTRS as v (v)}<button class:on={form.attribute === v} onclick={() => (form.attribute = v)}>{v}</button>{/each}</div></div>
      <div class="acts">
        <button class="btn primary" disabled={!form.name.trim()} onclick={commit}>{editing === null ? "Add unit" : `Update #${editing + 1}`}</button>
        {#if editing !== null}<button class="small-btn" onclick={newUnit}>New unit</button><button class="small-btn danger" onclick={remove}>Remove</button>{/if}
      </div>
    </div>
  </div>
</div>
