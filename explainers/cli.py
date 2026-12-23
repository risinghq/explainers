import argparse
import sys
from pathlib import Path

from explainers import cut, ledger
from explainers.episode import load


def main() -> None:
    parser = argparse.ArgumentParser(prog="explainers")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="list facts with no source and unlicensed footage")
    check.add_argument("episode", type=Path)
    check.add_argument("--online", action="store_true", help="also find each quote on its page")
    render = commands.add_parser("cut", help="check, then render out/cut.mp4")
    render.add_argument("episode", type=Path)
    args = parser.parse_args()

    episode = load(args.episode)
    found = ledger.problems(episode)
    if args.command == "check" and args.online:
        found += ledger.missing_quotes(episode)
    if found:
        sys.exit("\n".join(found))
    if args.command == "cut":
        print(cut.render(episode))
    else:
        print(f"ok: {len(episode.beats)} beats, {len(episode.claims)} claims")
