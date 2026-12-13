"""One log file per session (a session = one bot process: Start → stop or exit).

  logs/2026-12-14_01-10-17.log        a session started at that time
  logs/2026-12-14_01-10-17_dry.log    the same for a dry run
  logs/2026-12-14_01-10-17.jpg        a picture from that session (the window keeps it)
  logs/bot.log                        the single log from before R.A.M.I.: never written or deleted

Every line keeps the bot's format, "HH:MM:SS  message". The first lines are the header and
the last line is the footer:

  01:10:17  === session start 2026-12-14 01:10:17 · R.A.M.I. v1.1.0 · dry run off · file 2026-12-14_01-10-17.log ===
  01:10:17  settings: control automatic · exit early after 2 deaths · floor step 10 · stop key End · keep 50 logs
  …
  01:40:29  === session end 2026-12-14 01:40:29 · duration 0:30:12 · runs 3 · Ore 1200 · code 0 · exit: stop requested (Stop button or stop.sh) ===

A file without the footer ended unexpectedly (crash, power cut). Only files named like a
session are ever deleted (keep the newest `log_keep`, default 50).
"""
import re
from datetime import datetime, timedelta
from pathlib import Path

from .paths import LOG_DIR

NAME = re.compile(r"^(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)(_dry)?\.log$")
LEGACY = "bot.log"
KEEP_DEFAULT = 50
START = re.compile(r"=== session start (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · (.*?) ===")
END = re.compile(r"=== session end (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · duration (\S+) · runs (\d+) · "
                 r"Ore (\d+) · code (\S+) · exit: (.*) ===")
STAMP = "%Y-%m-%d %H:%M:%S"


def file_name(start: datetime, dry: bool) -> str:
    return f"{start:%Y-%m-%d_%H-%M-%S}{'_dry' if dry else ''}.log"


def new_path(start: datetime, dry: bool) -> Path:
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / file_name(start, dry)
    while path.exists():  # two starts in the same second: the next free second
        start += timedelta(seconds=1)
        path = LOG_DIR / file_name(start, dry)
    return path


def header(start: datetime, version: str, dry: bool, path: Path, settings: dict, keep: int):
    """The two header lines (without the time prefix the logger adds)."""
    on = "on" if dry else "off"
    deaths = settings.get("exit_after_deaths", 1)
    exit_early = (f"exit early after {deaths} death{'' if deaths == 1 else 's'}"
                  if settings.get("exit_early", True) else "exit early off")
    control = settings.get("input_mode", "automatic")
    return [
        f"=== session start {start:{STAMP}} · R.A.M.I. {version} · dry run {on} · file {path.name} ===",
        f"settings: control {control} · {exit_early} · floor step {settings.get('area_step', 10)} · "
        f"stop key {settings.get('stop_key', 'End')} · keep {keep} logs",
    ]


def footer(start: datetime, end: datetime, runs: int, ore: int, code, reason: str) -> str:
    secs = max(0, int((end - start).total_seconds()))
    dur = f"{secs // 3600}:{secs % 3600 // 60:02d}:{secs % 60:02d}"  # hours keep counting past a day
    reason = " ".join(str(reason or "finished").split())  # one line
    return (f"=== session end {end:{STAMP}} · duration {dur} · runs {runs} · Ore {ore} · "
            f"code {code} · exit: {reason} ===")


def keep_count(settings: dict) -> int:
    try:
        return max(1, int(settings.get("log_keep", KEEP_DEFAULT)))
    except (TypeError, ValueError):
        return KEEP_DEFAULT


def session_files():
    """Session log files, newest first."""
    if not LOG_DIR.is_dir():
        return []
    return sorted((p for p in LOG_DIR.iterdir() if p.is_file() and NAME.match(p.name)),
                  key=lambda p: p.name, reverse=True)


def prune(keep: int, current: Path | None = None):
    """Delete the oldest session files beyond `keep`. Never touches other files."""
    removed = []
    for p in session_files()[keep:]:
        if current is not None and p == current:
            continue
        try:
            p.unlink()
            removed.append(p.name)
        except OSError:
            continue
        p.with_suffix(".jpg").unlink(missing_ok=True)  # its picture, kept by the window
    return removed


def _tail(path: Path, size=4096) -> str:
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - size))
        return f.read().decode("utf-8", "replace")


def read_info(path: Path) -> dict:
    """What the picker shows: start, dry, and from the footer (if any) end, duration, runs,
    Ore, code and exit reason. complete=False: no footer (still running, or it crashed)."""
    m = NAME.match(path.name)
    info = {"path": path, "name": path.name, "dry": bool(m and m.group(2)), "complete": False,
            "start": datetime.strptime(m.group(1), "%Y-%m-%d_%H-%M-%S") if m else None,
            "end": None, "duration": None, "runs": None, "ore": None, "code": None, "reason": None}
    try:
        tail = _tail(path)
    except OSError:
        return info
    ends = list(END.finditer(tail))
    if ends:
        e = ends[-1]
        info.update(complete=True, end=datetime.strptime(e.group(1), STAMP), duration=e.group(2),
                    runs=int(e.group(3)), ore=int(e.group(4)), code=e.group(5), reason=e.group(6))
    return info


def has_footer(path: Path) -> bool:
    try:
        return bool(END.search(_tail(path)))
    except OSError:
        return False


def finish(path: Path, start: datetime, runs: int, ore: int, code, reason: str):
    """Add the footer to a session the bot couldn't finish itself (the window had to kill
    it). Does nothing if the footer is already there."""
    if path is None or not path.exists() or has_footer(path):
        return
    end = datetime.now()
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{end:%H:%M:%S}  {footer(start, end, runs, ore, code, reason)}\n")


def all_time_ore() -> int:
    """Ore earned over the sessions still kept (from their footers)."""
    return sum(i["ore"] or 0 for i in map(read_info, session_files()))


def legacy_log():
    p = LOG_DIR / LEGACY
    return p if p.is_file() else None
