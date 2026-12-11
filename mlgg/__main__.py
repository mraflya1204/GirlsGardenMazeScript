"""Run the bot:  .venv/bin/python -m mlgg  [--dry-run]"""
import argparse
import logging
from pathlib import Path

from .bot import Bot, load_config

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description="Maze Dive bot for Muv-Luv Girls Garden X")
    ap.add_argument("--dry-run", action="store_true",
                    help="only recognise screens and log what it would click; never clicks")
    args = ap.parse_args()

    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%H:%M:%S",
        handlers=[logging.StreamHandler(), logging.FileHandler(ROOT / "logs" / "bot.log")],
    )
    settings, relics, supports, helpers = load_config()
    Bot(settings, relics, supports, helpers, dry_run=args.dry_run).run()


if __name__ == "__main__":
    main()
