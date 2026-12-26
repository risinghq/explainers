"""ffmpeg, and the files that outlive a render."""

import hashlib
import os
import re
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from explainers.episode import Footage, Paper

Sound = NDArray[np.float32]

PIECE = 8 * 1024 * 1024
RATE = 48000


def download(footage: Footage | Paper, kind: str = "film") -> Path:
    """Fetch a file in pieces: archives often slow each connection, not each visitor."""
    path = cache() / f"{hashlib.sha256(footage.file.encode()).hexdigest()[:16]}.{kind}"
    if path.exists():
        return path
    with urllib.request.urlopen(footage.file, timeout=60) as answer:
        size = int(answer.headers["Content-Length"] or 0)
        address = answer.url
        if answer.headers.get_content_type() == "text/html":  # some archives answer only a browser
            raise SystemExit(f"download {footage.title!r} from {footage.page} to {path}")
        # An archive that makes the file as it sends it does not know its size.
        whole = b"" if size else answer.read()
    part = path.with_suffix(".part")
    if whole:
        part.write_bytes(whole)
        part.replace(path)
        return path
    with part.open("wb") as file, ThreadPoolExecutor(8) as pool:
        for data in pool.map(lambda start: piece(address, start, size), range(0, size, PIECE)):
            file.write(data)
    part.replace(path)
    return path


def piece(address: str, start: int, size: int) -> bytes:
    end = min(start + PIECE, size)
    wanted = {"Range": f"bytes={start}-{end - 1}"}
    with urllib.request.urlopen(urllib.request.Request(address, headers=wanted), timeout=60) as a:
        data: bytes = a.read()
    if len(data) != end - start:
        raise OSError(f"{address} sent {len(data)} bytes of {end - start}")
    return data


def cache() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "explainers"
    base.mkdir(parents=True, exist_ok=True)
    return base


def duration(path: Path) -> float:
    answer = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        check=True, capture_output=True, text=True,
    )  # fmt: skip
    return float(answer.stdout)


def silent(film: Path) -> bool:
    """Whether the film has no sound track."""
    command = ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index"]
    answer = subprocess.run([*command, film], check=True, capture_output=True, text=True)
    return "index" not in answer.stdout


def loudness(*source: object) -> float:
    """The integrated loudness, in LUFS, of an ffmpeg input."""
    command = ["ffmpeg", "-nostdin", "-nostats", *map(str, source), "-vn"]
    command += ["-af", "ebur128", "-f", "null", "-"]
    answer = subprocess.run(command, check=True, capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", answer.stderr)[-1])


def samples(*source: object) -> Sound:
    """What an ffmpeg input sounds like, in stereo at `RATE`."""
    command = ["ffmpeg", "-nostdin", "-v", "error", *map(str, source), "-vn"]
    command += ["-ar", str(RATE), "-ac", "2", "-f", "f32le", "-"]
    raw = subprocess.run(command, check=True, capture_output=True).stdout
    return np.frombuffer(raw, "f4").reshape(-1, 2)


def ffmpeg(*args: object) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)
