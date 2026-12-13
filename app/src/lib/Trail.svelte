<script lang="ts">
  // The route trail on the Screen card: one node per floor played, marked with what it was.
  // Floors vary in number, so nothing is planned ahead: "?" is the floor to come, and a ★
  // replaces it when the run is over. The last SHOW floors stay in view.
  import type { Floor } from "./wording.ts";

  let { floors, cleared, seq }: { floors: Floor[]; cleared: boolean; seq: number } = $props();
  const GLYPH: Record<Floor, string> = { event: "✦", battle: "⚔", risky: "!", boss: "♛", other: "◇" };
  const TITLE: Record<Floor, string> = { event: "Event", battle: "Battle", risky: "Risky battle", boss: "Boss", other: "Floor" };
  const SHOW = 6;

  type Node = { glyph: string; cls: string; title: string; x: number; y: number; r: number };
  const view = $derived.by(() => {
    const shown = floors.slice(-SHOW);
    const items = shown.map((f, i): Omit<Node, "x" | "y" | "r"> => ({
      glyph: GLYPH[f], title: `Floor ${floors.length - shown.length + i + 1}: ${TITLE[f]}`,
      cls: i === shown.length - 1 && !cleared ? "now" : "",
    }));
    items.push(cleared ? { glyph: "★", cls: "goal", title: "Run clear" } : { glyph: "?", cls: "next", title: "Next floor" });
    const hidden = floors.length > SHOW, x0 = hidden ? 58 : 22, step = (398 - x0) / SHOW;
    const nodes: Node[] = items.map((it, i) => ({
      ...it, x: x0 + i * step, y: 52 + 20 * Math.sin((floors.length - items.length + 1 + i) * 1.3), r: it.cls === "goal" ? 15 : 13,
    }));
    const curve = (p: Node[]) => p.map((n, i) => i ? `C${p[i - 1].x + step / 2} ${p[i - 1].y} ${n.x - step / 2} ${n.y} ${n.x} ${n.y}` : `M${n.x} ${n.y}`).join(" ");
    const last = nodes.length - 1;
    return { nodes, hidden, done: curve(cleared ? nodes : nodes.slice(0, last)), next: cleared ? "" : curve(nodes.slice(-2)) };
  });
</script>

<svg class="trail" viewBox="0 0 420 100" role="img" aria-label="Floors this run: {floors.length}">
  {#if view.hidden}<text class="more" x="8" y={view.nodes[0].y + 6}>…</text>{/if}
  {#if view.nodes.length > 1}<path class="line done" d={view.done} />{/if}
  {#if view.next}<path class="line next" d={view.next} />{/if}
  {#key seq}
    {#each view.nodes as n, i (i)}
      <g class={i >= view.nodes.length - 2 && floors.length ? "pop" : ""}>
        <title>{n.title}</title>
        {#if n.cls === "now"}<circle class="ring" cx={n.x} cy={n.y} r={n.r} />{/if}
        <circle class="node {n.cls}" cx={n.x} cy={n.y} r={n.r} />
        <text class="glyph" x={n.x} y={n.y}>{n.glyph}</text>
      </g>
    {/each}
  {/key}
</svg>
