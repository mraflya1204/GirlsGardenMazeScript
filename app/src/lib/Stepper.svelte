<script lang="ts">
  // − value +, within min and max. Shift+click steps by 10; the number can be typed too.
  let { value = $bindable(), min, max, onchange }: { value: number; min: number; max: number; onchange?: () => void } = $props();
  function set(v: number) {
    const n = Math.min(max, Math.max(min, Math.round(v)));
    if (Number.isFinite(n) && n !== value) { value = n; onchange?.(); }
  }
</script>

<span class="stepper">
  <button aria-label="Less" disabled={value <= min} onclick={(e) => set(value - (e.shiftKey ? 10 : 1))}>−</button>
  <input class="stepnum" type="text" inputmode="numeric" value={value} aria-label="Value"
    onchange={(e) => { set(+e.currentTarget.value); e.currentTarget.value = String(value); }}
    onkeydown={(e) => { if (e.key === "ArrowUp") { set(value + 1); e.preventDefault(); } if (e.key === "ArrowDown") { set(value - 1); e.preventDefault(); } }} />
  <button aria-label="More" disabled={value >= max} onclick={(e) => set(value + (e.shiftKey ? 10 : 1))}>+</button>
</span>
