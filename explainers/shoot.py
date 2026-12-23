"""Run the sets in Blender. BLENDER names the program when it is not on the PATH."""

import hashlib
import json
import os
import subprocess
import urllib.request
from pathlib import Path

from explainers.episode import Episode
from explainers.media import cache

MODELS = ("Television_01", "wooden_table_02")  # CC0, from polyhaven.com


def film(episode: Episode, quality: str) -> None:
    """Fill out/draft, out/look or out/final with frames."""
    blender = os.environ.get("BLENDER", "blender")
    stage = Path(__file__).parent / "stage" / "run.py"
    paths = (stage, episode.out, models(), episode.out / quality)
    script, *rest = (native(p, blender) for p in paths)
    subprocess.run(
        [blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", script,
         "--", *rest, quality],
        check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
    )  # fmt: skip


def native(path: Path, blender: str) -> str:
    """A path as Blender reads it: the Windows build can be driven from WSL."""
    if not blender.endswith(".exe"):
        return str(path.resolve())
    answer = subprocess.run(
        ["wslpath", "-w", path.resolve()], check=True, capture_output=True, text=True
    )
    return answer.stdout.strip()


def models() -> Path:
    folder = cache() / "models"
    for name in MODELS:
        files = json.loads(fetch(f"https://api.polyhaven.com/files/{name}"))["blend"]["2k"]["blend"]
        for place, file in {f"{name}.blend": files, **files["include"]}.items():
            path = folder / place
            if path.exists():
                continue
            data = fetch(file["url"])
            if hashlib.md5(data).hexdigest() != file["md5"]:
                raise ValueError(f"{file['url']} arrived damaged")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    return folder


def fetch(url: str) -> bytes:
    # Poly Haven refuses requests that do not name a client.
    request = urllib.request.Request(url, headers={"User-Agent": "explainers"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        data: bytes = answer.read()
    return data
