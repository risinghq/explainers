import json
import sys
from pathlib import Path

import pytest

from explainers.cli import main

EPISODE = """
question = "Q"
voice = "v"
pace = 15

[claims.cases]
title = "Report"
url = "https://example.org/report"
quote = "222,620 cases"
source = "Ministry, 2023"
[claims.deaths]
title = "Report"
url = "https://example.org/report"
quote = "381 deaths"
source = "Ministry, 2023"

[media.film]
title = "Film"
page = "https://example.org/film"
file = "https://example.org/film.mp4"
license = "public domain"
source = "Archive, 1945"

[[beats]]
say = "Casos."
claims = ["cases"]
shots = [{ media = "film", at = 1 }, { media = "film", at = 9 }]
[[beats]]
say = "Muertes."
claims = ["deaths"]
shots = [{ set = "candles", camera = "all" }]
[[beats]]
say = "Casos, otra vez."
claims = ["cases"]
shots = [{ media = "film", at = 1 }]
"""


def test_the_page_lists_a_document_once_with_the_times_of_each_quote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "episode.toml").write_text(EPISODE, encoding="utf-8")
    (tmp_path / "out").mkdir()
    # Shots start at 0, 5, 10 and 65 seconds.
    shots = [{"first": first} for first in (1, 121, 241, 1561)]
    (tmp_path / "out" / "shots.json").write_text(json.dumps(shots), encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["explainers", "sources", str(tmp_path)])
    main()

    page = (tmp_path / "SOURCES.md").read_text(encoding="utf-8")
    assert page.count("(https://example.org/report)") == 1
    assert "- 0:00, 1:05: «222,620 cases»" in page
    assert "- 0:10: «381 deaths»" in page
    assert "- 0:00, 1:05: [Film](https://example.org/film). Archive, 1945. Dominio público." in page
