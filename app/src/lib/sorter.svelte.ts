// Drag to reorder, shared by the Settings lists (relics, support units) and the shop chips.
// The list reorders live while dragging (the rows slide with animate:flip); the dragged item
// shows as a dashed slot where it will land; after the drop it flashes with its new place.

export class Sorter<T> {
  dragging = $state<number | null>(null);  // where the dragged item is now
  moved = $state<{ key: string; to: number } | null>(null);
  private from = 0;
  private flashTimer: ReturnType<typeof setTimeout> | undefined;

  constructor(
    private list: () => T[],
    private axis: "x" | "y",
    private key: (item: T) => string,
    private done: (item: T, from: number, to: number) => void,
  ) {}

  start(e: DragEvent, i: number) {
    e.stopPropagation();
    if (e.dataTransfer) { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", ""); }
    this.from = i;
    setTimeout(() => (this.dragging = i), 0);  // after the browser took its drag image
  }

  over(e: DragEvent, j: number) {
    if (this.dragging === null) return;
    e.preventDefault();
    e.stopPropagation();
    const i = this.dragging;
    if (i === j) return;
    // only once the pointer is past the middle of the item it's over: no jitter
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const pos = this.axis === "y" ? e.clientY - r.top - r.height / 2 : e.clientX - r.left - r.width / 2;
    if ((j > i && pos < 0) || (j < i && pos > 0)) return;
    const list = this.list();
    list.splice(j, 0, list.splice(i, 1)[0]);
    this.dragging = j;
  }

  end(e?: DragEvent) {
    e?.stopPropagation();
    const to = this.dragging;
    this.dragging = null;
    if (to === null || to === this.from) return;
    const item = this.list()[to];
    clearTimeout(this.flashTimer);
    this.moved = { key: this.key(item), to };
    this.flashTimer = setTimeout(() => (this.moved = null), 1600);
    this.done(item, this.from, to);
  }

  isMoved(item: T) { return this.moved?.key === this.key(item); }
}
