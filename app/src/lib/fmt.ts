// Small formatting helpers shared by the screens.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2026-12-13 22:41:03" -> "Dec 13 · 22:41" */
export function shortDate(stamp: string): string {
  const m = /^(\d{4})-(\d\d)-(\d\d)[ _](\d\d)[:-](\d\d)/.exec(stamp);
  return m ? `${MONTHS[+m[2] - 1]} ${+m[3]} · ${m[4]}:${m[5]}` : stamp;
}

export const two = (n: number) => String(n).padStart(2, "0");

/** "1:02:03" -> seconds */
export function seconds(duration: string | null): number {
  if (!duration) return 0;
  return duration.split(":").reduce((s, part) => s * 60 + (+part || 0), 0);
}

/** seconds -> "7:01:20" (hours keep counting past a day) */
export function hms(secs: number): string {
  return `${Math.floor(secs / 3600)}:${two(Math.floor(secs % 3600 / 60))}:${two(secs % 60)}`;
}

/** Copy text: the clipboard API, or the old way where it isn't allowed. */
export async function copyText(text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const t = document.createElement("textarea");
    t.value = text;
    document.body.appendChild(t);
    t.select();
    document.execCommand("copy");
    t.remove();
  }
}
