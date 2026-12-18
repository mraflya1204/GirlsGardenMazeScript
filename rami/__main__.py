"""Run the bot:  .venv/bin/python -m rami  [--dry-run]

Each run of this is one session with its own log file (rami/sessions.py)."""
import argparse
import logging
import sys
from datetime import datetime

from .paths import LOG_DIR, ensure_config, migrate_config, setup_tesseract

MIGRATED = migrate_config()  # before ensure_config: old MLGG settings win over the defaults
ensure_config()
setup_tesseract()

if sys.argv[1:2] == ["config"]:  # the window reading / writing settings: no bot, no log
    from .config import cli
    sys.exit(cli(sys.argv[2:]))
if sys.argv[1:2] == ["update"]:  # the window checking for / installing a new version
    from .updater import cli
    sys.exit(cli(sys.argv[2:]))

from . import sessions  # noqa: E402
from .bot import Bot, load_config  # noqa: E402  (after the config exists)
from .version import VERSION  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Maze Dive bot for Muv-Luv Girls Garden X")
    ap.add_argument("--dry-run", action="store_true",
                    help="only recognise screens and log what it would click; never clicks")
    ap.add_argument("--story", action="store_true",
                    help="play the Main Quest story (cutscenes and battles) instead of Maze Dive")
    ap.add_argument("--simulation", action="store_true",
                    help="play every open Battle Simulation in turn instead of Maze Dive")
    args = ap.parse_args()

    for stream in (sys.stdout, sys.stderr):  # "—" and other non-ASCII on a Windows console
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    LOG_DIR.mkdir(exist_ok=True)
    start = datetime.now()
    path = sessions.new_path(start, args.dry_run)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
        handlers=[logging.StreamHandler(), logging.FileHandler(path, encoding="utf-8")],
    )
    log = logging.getLogger("rami")
    try:
        config, config_error = load_config(), None
    except Exception as err:  # a broken config file: still a session, with the reason in it
        config, config_error = None, err
    settings = config[0] if config else {}
    keep = sessions.keep_count(settings)
    for line in sessions.header(start, VERSION, args.dry_run, path, settings, keep):
        log.info("%s", line)
    if MIGRATED:
        log.info("%s", MIGRATED)
    sessions.prune(keep, current=path)

    bot, code, reason = None, 0, None
    try:
        if config_error:
            code, reason = 1, f"config error: {config_error}"
            log.info("STOPPED: %s", reason)
        else:
            if args.story:
                log.info("mode: story — Main Quest, node after node (gives up after %s lost battles on one node)",
                         settings.get("story_attempts", 10))
            if args.simulation:
                log.info("mode: simulation — Battle Simulation, every open one in turn (moves on after %s lost battles on one stage%s)",
                         settings.get("sim_attempts", 5),
                         "" if settings.get("sim_all_attributes", True) is not False else "; All Attributes skipped")
            bot = Bot(*config, dry_run=args.dry_run, story=args.story and not args.simulation,
                      simulation=args.simulation)
            bot.run()
    except KeyboardInterrupt:
        code, reason = 130, "Ctrl+C"
        raise
    except BaseException as err:
        code, reason = 1, f"error: {type(err).__name__}: {err}"
        raise
    finally:
        runs = bot.runs if bot else 0
        ore = sum(o for o in bot.ore_log if o is not None) if bot else 0
        reason = reason or (bot.end_reason if bot else None) or "finished"
        log.info("%s", sessions.footer(start, datetime.now(), runs, ore, code, reason))
        logging.shutdown()
    if code:
        sys.exit(code)


if __name__ == "__main__":
    main()
