import argparse
import shutil
import sys
from pathlib import Path

from explainers import finish, ledger, shoot, sources, tape, voice
from explainers.episode import Episode, load

STAGES = {
    "check": "list facts with no source and unlicensed footage",
    "voice": "record the narration, to listen to before anything is drawn",
    "previs": "build the tape and film it in draft: out/previs.mp4",
    "look": "one finished still from each shot: out/look.jpg",
    "final": "film the tape previs built at full quality, then grade it: out/final.mp4",
    "sources": "write the page its description links to, timed by the last previs: SOURCES.md",
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="explainers")
    commands = parser.add_subparsers(dest="stage", required=True)
    for name, text in STAGES.items():
        stage = commands.add_parser(name, help=text)
        stage.add_argument("episode", type=Path)
        if name == "check":
            stage.add_argument("--online", action="store_true", help="find each quote on its page")
    args = parser.parse_args()

    episode = load(args.episode)
    found = ledger.problems(episode)
    if args.stage == "check" and args.online:
        found += ledger.missing_quotes(episode)
    if found:
        sys.exit("\n".join(found))
    if args.stage == "check":
        print(f"ok: {len(episode.beats)} beats, {len(episode.claims)} claims")
    else:
        print(run(args.stage, episode))


def run(stage: str, episode: Episode) -> Path:
    if stage == "voice":
        voice.record(episode)
        return episode.out / "voice"
    if stage == "previs":
        # Frames filmed from an older tape would mix with the new one.
        for frames in ("draft", "look", "final"):
            shutil.rmtree(episode.out / frames, ignore_errors=True)
        tape.build(episode, voice.record(episode))
        shoot.film(episode, "draft")
        return finish.previs(episode)
    if not (episode.out / "shots.json").exists():
        sys.exit("run previs first")
    if stage == "sources":
        return sources.write(episode)
    shoot.film(episode, stage)
    return finish.look(episode) if stage == "look" else finish.final(episode)
