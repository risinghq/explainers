import sys
from pathlib import Path

import pytest

from explainers.cli import main

EPISODE = """
question = "Q"
voice = "es-PE-AlexNeural"
pace = 15
[claims.deaths]
title = "Report, 2023"
url = "https://example.org"
quote = "222,620 cases and 381 deaths"
source = "Report, 2023"
[people.author]
name = "Author"
[media.film]
title = "Film"
page = "https://example.org"
file = "https://example.org/film.mp4"
license = "{license}"
source = "Film, 1945"
[[beats]]
say = "{say}"
{cite}
shots = [{{ media = "film", at = 1 }}, {{ set = "candles", camera = "all", count = {count} }}]
"""


def check(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    say: str,
    cite: str = 'claims = ["deaths"]',
    license: str = "public domain",
    count: int = 0,
) -> str:
    text = EPISODE.format(say=say, cite=cite, license=license, count=count)
    (tmp_path / "episode.toml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["explainers", "check", str(tmp_path)])
    try:
        main()
    except SystemExit as stop:
        return str(stop.code)
    return ""


def test_numbers_match_across_spanish_and_english_separators(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert check(tmp_path, monkeypatch, "Hubo 222 620 casos y 381 muertes en 2023.") == ""


def test_a_number_the_source_does_not_state_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "no cited source states 400" in check(tmp_path, monkeypatch, "Hubo 400 muertes.")


def test_a_picture_that_counts_must_show_the_sourced_number(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert check(tmp_path, monkeypatch, "Una por cada muerte.", count=381) == ""
    assert "states 400" in check(tmp_path, monkeypatch, "Una por cada muerte.", count=400)


def test_what_a_person_says_must_be_their_words_in_a_cited_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    author = 'by = "author"\nclaims = ["deaths"]'

    assert check(tmp_path, monkeypatch, "222,620 cases and 381 deaths", author) == ""
    assert "no cited source has these words" in check(tmp_path, monkeypatch, "381 died", author)


def test_a_line_with_no_source_must_be_marked_as_opinion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "cites no claim" in check(tmp_path, monkeypatch, "Volvió.", cite="")
    assert check(tmp_path, monkeypatch, "¿Volvió?", cite="opinion = true") == ""


def test_a_beat_may_rest_but_not_while_someone_speaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert check(tmp_path, monkeypatch, "", cite="rest = 4.0") == ""
    assert "needs one of" in check(tmp_path, monkeypatch, "")
    assert "needs one of" in check(tmp_path, monkeypatch, "¿Volvió?", "opinion = true\nrest = 4.0")


def test_footage_without_a_reusable_licence_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "does not allow reuse" in check(tmp_path, monkeypatch, "381", license="YouTube")


def test_a_quotation_cannot_be_a_background_for_the_narrator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "is a quotation" in check(tmp_path, monkeypatch, "381", license="quotation")
