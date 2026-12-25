"""Problems that stop an episode: facts with no source and footage with no licence."""

import html
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from explainers.episode import Claim, Episode

REUSABLE = {"public domain", "CC0", "CC BY", "CC BY-SA", "own"}
PLAYABLE = REUSABLE | {"YouTube Audio Library"}
QUOTED = "quotation"  # all rights reserved: a few seconds that speak for themselves, with credit
LONGEST = 8.0  # seconds of a quotation


def problems(episode: Episode) -> list[str]:
    found = [
        f"media {key}: licence {m.license!r} does not allow reuse"
        for key, m in episode.media.items()
        if m.license not in REUSABLE | {QUOTED}
    ]
    if episode.music and episode.music.license not in PLAYABLE:
        found.append(f"music: licence {episode.music.license!r} does not allow use in a video")
    found += [
        f"paper {key}: licence {p.license!r} does not allow reuse"
        for key, p in episode.papers.items()
        if p.license not in REUSABLE | {QUOTED}
    ]

    found += [
        f"person {key}: unknown portrait {p.portrait!r}"
        for key, p in episode.people.items()
        if p.portrait and p.portrait not in episode.papers
    ]

    for number, beat in enumerate(episode.beats, 1):
        where = f"beat {number}"

        found += [f"{where}: does not say the cue {s.cue!r}" for s in beat.shots
                  if s.cue not in beat.say]  # fmt: skip
        found += [f"{where}: unknown paper {s.paper!r}" for s in beat.shots
                  if s.paper and s.paper not in episode.papers]  # fmt: skip
        found += [f"{where}: paper {s.paper!r} has no mark {m!r}" for s in beat.shots
                  if s.paper in episode.papers
                  for m in s.marks if m not in episode.papers[s.paper].marks]  # fmt: skip

        found += [
            f"{where}: the television has no film for {s.text!r}"
            for s in beat.shots
            if s.set == "tv" and not s.media
        ]

        if not beat.shots:
            found.append(f"{where}: has no picture")
        if [bool(beat.say), bool(beat.plays), bool(beat.rest)].count(True) != 1:
            found.append(f"{where}: needs one of `say`, `plays` and `rest`")
        if beat.plays and not (beat.shots and beat.shots[0].media):
            found.append(f"{where}: plays a film but its first shot has none")
        if beat.say and not beat.claims and not beat.opinion:
            found.append(f"{where}: cites no claim and is not marked as opinion")

        films = [(s, episode.media[s.media]) for s in beat.shots if s.media in episode.media]
        found += [
            f"{where}: {m.title!r} is a quotation: play it alone, credited, {LONGEST:g} s at most"
            for s, m in films
            if m.license == QUOTED and not (0 < beat.plays <= LONGEST and s.text)
        ]
        found += [f"{where}: unknown claim {c!r}" for c in beat.claims if c not in episode.claims]
        found += [
            f"{where}: unknown media {s.media!r}"
            for s in beat.shots
            if s.media and s.media not in episode.media
        ]

        cited = [episode.claims[c] for c in beat.claims if c in episode.claims]
        found += [
            f"{where}: unknown person {key!r}"
            for key in dict.fromkeys([beat.by, *(p for s in beat.shots for p in s.people)])
            if key and key not in episode.people
        ]
        if beat.by and not any(plain(beat.say) in plain(c.quote) for c in cited):
            found.append(f"{where}: no cited source has these words of {beat.by!r}")

        titles = [m.title for _, m in films]
        support = numbers(" ".join([*titles, *(f"{c.title} {c.quote}" for c in cited)]))
        counted = [
            str(n)
            for s in beat.shots
            for n in (s.count, s.marked, len(s.free))
            # A hundred houses stand for all of them when the line gives a percentage.
            if n > 1 and not (n == 100 and "%" in beat.say)
        ]
        shown = " ; ".join([beat.say, *(s.text for s in beat.shots), *counted])
        found += [f"{where}: no cited source states {n}" for n in sorted(numbers(shown) - support)]

    return found


def numbers(text: str) -> set[str]:
    return {
        re.sub(r"[.,\s]", "", n) for n in re.findall(r"\d{1,3}(?:[.,\s]\d{3})+(?!\d)|\d+", text)
    }


def missing_quotes(episode: Episode) -> list[str]:
    """Claims whose quote is not on the page they link."""

    def check(item: tuple[str, Claim]) -> str | None:
        key, claim = item
        try:
            page = fetch(claim.url)
        except subprocess.CalledProcessError as error:
            return f"claim {key}: cannot read {claim.url}: {error.stderr.decode().strip()}"
        if plain(claim.quote) in plain(page):
            return None
        return f"claim {key}: the quote is not on {claim.url}"

    unread = [(key, claim) for key, claim in episode.claims.items() if not claim.read]
    with ThreadPoolExecutor(6) as pool:
        return [p for p in pool.map(check, unread) if p]


def fetch(url: str) -> str:
    # curl, because cdc.gov answers 403 to Python's own client.
    command = ["curl", "-fsSL", "--max-time", "30", "--", url]
    answer = subprocess.run(command, check=True, capture_output=True)
    try:
        return answer.stdout.decode("utf-8")
    except UnicodeDecodeError:  # scielo.org.pe writes Latin-1
        return answer.stdout.decode("latin-1")


def plain(page: str) -> str:
    text = re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", "", page, flags=re.S)
    return re.sub(r"\W+", "", html.unescape(text)).lower()
