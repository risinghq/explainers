"""The page of sources that a film's description links to: SOURCES.md, in Spanish."""

import json
from pathlib import Path

from explainers.episode import FPS, Claim, Episode, Footage, Paper

PAGE = """# Fuentes

**{question}**

De aquí sale cada dato, película y documento del video. Los tiempos dicen cuándo aparece cada uno.
Las citas están en el idioma original.

## Lo que se dice

{told}

## Lo que se ve

{shown}

## Lo demás

{rest}
"""
LICENCES = {
    "public domain": "Dominio público",
    "quotation": "Usado como cita: sus derechos son de sus dueños",
}

Times = dict[str, list[int]]


def write(episode: Episode) -> Path:
    said, seen = appearances(episode)
    page = PAGE.format(
        question=episode.question,
        told="\n\n".join(documents(episode, said)),
        shown="\n".join(things(episode, seen)),
        rest="\n".join(rest(episode)),
    )
    target = episode.folder / "SOURCES.md"
    target.write_text(page, encoding="utf-8")
    return target


def appearances(episode: Episode) -> tuple[Times, Times]:
    """The seconds at which each claim is told, and each film or paper shown, by the last previs."""
    shots = json.loads((episode.out / "shots.json").read_text(encoding="utf-8"))
    starts = iter((shot["first"] - 1) // FPS for shot in shots)

    said: Times = {}
    seen: Times = {}
    before: set[str] = set()
    for beat in episode.beats:
        times = [next(starts) for _ in beat.shots]
        for claim in beat.claims:
            said.setdefault(claim, []).append(times[0])

        for shot, time in zip(beat.shots, times, strict=True):
            speaker = (beat.by,) if beat.by and shot.set == "cards" else ()
            faces = [episode.people[key].portrait for key in shot.people or speaker]
            shown = {shot.media, shot.paper, *faces} - {""}
            for name in shown - before:
                seen.setdefault(name, []).append(time)
            before = shown
    return said, seen


def documents(episode: Episode, said: Times) -> list[str]:
    """Each document once, in the order the film needs it, with the quotes it gave."""
    quoted: dict[str, list[tuple[Claim, list[int]]]] = {}
    for key, times in said.items():
        claim = episode.claims[key]
        quoted.setdefault(claim.url, []).append((claim, times))

    entries = []
    for number, (url, claims) in enumerate(quoted.items(), 1):
        first = claims[0][0]
        head = f"{number}. [{first.title}]({url}). {sentence(first.source)}"
        quotes = [f"   - {clock(times)}: «{claim.quote}»" for claim, times in claims]
        entries.append("\n".join([head, *quotes]))
    return entries


def things(episode: Episode, seen: Times) -> list[str]:
    """Each film and paper once, in the order it appears."""
    known: dict[str, Footage | Paper] = {**episode.media, **episode.papers}
    lines = []
    for name, times in seen.items():
        thing = known[name]
        licence = LICENCES.get(thing.license, thing.license)
        lines.append(
            f"- {clock(times)}: [{thing.title}]({thing.page}). {sentence(thing.source)} {licence}."
        )
    return lines


def rest(episode: Episode) -> list[str]:
    lines = [
        "- Mapas: fronteras y ríos de [Natural Earth](https://www.naturalearthdata.com). "
        "Dominio público.",
        "- Modelos 3D: [Poly Haven](https://polyhaven.com) y "
        "[MakeHuman](https://static.makehumancommunity.org). CC0.",
        "- Voz: sintética, hecha con ElevenLabs.",
    ]
    if episode.music:
        lines.insert(0, f"- Música: {episode.music.title}. {episode.music.license}.")
    return lines


def sentence(text: str) -> str:
    return text if text.endswith(".") else f"{text}."


def clock(seconds: list[int]) -> str:
    return ", ".join(f"{s // 60}:{s % 60:02}" for s in dict.fromkeys(seconds))
