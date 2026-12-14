<script lang="ts">
  // Shop: the menus in visiting order (▲▼), each ON/OFF, and their tabs (Type Gear, Artifacts)
  // or items (Mining) as chips: click to buy or skip, drag sideways or ◀ to reorder.
  import { flip } from "svelte/animate";
  import type { ShopRow } from "../../lib/backend.ts";
  import { settings } from "../../lib/settings.svelte.ts";
  import { Sorter } from "../../lib/sorter.svelte.ts";

  const d = settings.draft!;
  const NAMES: Record<string, string> = { type_gear: "Type Gear", artifacts: "Artifacts", mining: "Mining" };
  const chipsOf = (m: ShopRow) => (m.menu === "mining" ? m.items : m.tabs);
  const skipsOf = (m: ShopRow) => (m.menu === "mining" ? m.skip_items : m.skip);
  const describe = (m: ShopRow) => `${NAMES[m.menu]}: ${chipsOf(m).join(" → ")}`;
  // one sorter per menu, so a chip only moves within its own menu
  const sorters = Object.fromEntries(d.shop.map((m) => [m.menu,
    new Sorter(() => chipsOf(d.shop.find((x) => x.menu === m.menu)!), "x", (c) => c,
      () => settings.changed(describe(d.shop.find((x) => x.menu === m.menu)!)))]));

  function toggle(m: ShopRow, chip: string) {
    const skip = skipsOf(m);
    const at = skip.indexOf(chip);
    if (at >= 0) skip.splice(at, 1); else skip.push(chip);
    settings.changed(`${NAMES[m.menu]}: ${at >= 0 ? "buying" : "skipping"} ${chip}`);
  }
  function earlier(m: ShopRow, k: number) {
    const c = chipsOf(m);
    [c[k - 1], c[k]] = [c[k], c[k - 1]];
    settings.changed(describe(m));
  }
  function move(i: number, by: number) {
    [d.shop[i], d.shop[i + by]] = [d.shop[i + by], d.shop[i]];
    settings.changed(`${NAMES[d.shop[i + by].menu]} is now #${i + by + 1}`);
  }
  function setOn(m: ShopRow, on: boolean) {
    if (m.enabled === on) return;
    m.enabled = on;
    settings.changed(`${NAMES[m.menu]} ${on ? "on" : "off"}`);
  }
</script>

<div class="page on" style="flex:1">
  <span class="ribbon">SHOP</span>
  <div class="list" style="gap:12px">
    {#each d.shop as m, i (m.menu)}
      {@const sorter = sorters[m.menu]}
      <div class="menucard" animate:flip={{ duration: 220 }}>
        <span class="order">{i + 1}</span>
        <span class="mname">{NAMES[m.menu]}</span>
        <span class="onoff-seg">
          <button class:on={m.enabled} onclick={() => setOn(m, true)}>ON</button>
          <button class:on={!m.enabled} class:off={!m.enabled} onclick={() => setOn(m, false)}>OFF</button>
        </span>
        <div class="tabs" class:disabled-zone={!m.enabled}>
          {#each chipsOf(m) as chip, k (chip)}
            <span class="chipwrap" animate:flip={{ duration: 200 }}>
              {#if k}<button class="arrow" title="Earlier" aria-label="Earlier" onclick={() => earlier(m, k)}></button>{/if}
              <button class="tabchip" class:skip={skipsOf(m).includes(chip)} class:dropslot={sorter.dragging === k} class:moved={sorter.isMoved(chip)}
                draggable="true" title="Click: buy or skip · drag: reorder" onclick={() => toggle(m, chip)}
                ondragstart={(e) => sorter.start(e, k)} ondragover={(e) => sorter.over(e, k)} ondragend={(e) => sorter.end(e)}>
                {skipsOf(m).includes(chip) ? "✕" : "✓"} {chip}</button>
            </span>
          {/each}
        </div>
        <div class="updown">
          <button class="small-btn" disabled={i === 0} title="Visit earlier" aria-label="Visit earlier" onclick={() => move(i, -1)}><i class="tri up"></i></button>
          <button class="small-btn" disabled={i === d.shop.length - 1} title="Visit later" aria-label="Visit later" onclick={() => move(i, 1)}><i class="tri down"></i></button>
        </div>
      </div>
    {/each}
  </div>
</div>
