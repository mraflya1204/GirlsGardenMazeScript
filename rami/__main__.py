"""Run the bot:  .venv/bin/python -m rami  [--dry-run]"""
import argparse
import logging
import sys

from .paths import LOG_DIR, ensure_config, migrate_config, setup_tesseract

MIGRATED = migrate_config()  # before ensure_config: old MLGG settings win over the defaults
ensure_config()
setup_tesseract()

from .bot import Bot, load_config  # noqa: E402  (after the config exists)


def main():
    ap = argparse.ArgumentParser(description="Maze Dive bot for Muv-Luv Girls Garden X")
    ap.add_argument("--dry-run", action="store_true",
                    help="only recognise screens and log what it would click; never clicks")
    args = ap.parse_args()

    for stream in (sys.stdout, sys.stderr):  # "—" and other non-ASCII on a Windows console
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
        handlers=[logging.StreamHandler(), logging.FileHandler(LOG_DIR / "bot.log", encoding="utf-8")],
    )
    if MIGRATED:
        logging.getLogger("rami").info("%s", MIGRATED)
    settings, relics, supports, helpers = load_config()
    Bot(settings, relics, supports, helpers, dry_run=args.dry_run).run()


if __name__ == "__main__":
    main()
