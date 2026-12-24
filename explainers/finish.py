"""Grade the rendered frames, add grain, glow and sound, and encode."""

import json
import subprocess
from itertools import groupby
from pathlib import Path

from explainers.drawn import FONT, PLAIN
from explainers.episode import FPS, Episode
from explainers.media import ffmpeg

# Bright glass spills a little warm light, blacks lift slightly, and one layer of grain sits on
# everything.
GRADE = (
    "[0:v]format=gbrp,split[a][b];"
    "[b]scale=iw/4:-2,colorlevels=rimin=0.55:gimin=0.6:bimin=0.7,gblur=sigma=14,"
    "scale={width}:{height}[glow];"
    "[a][glow]blend=all_mode=screen:all_opacity=0.35,"
    "curves=r='0/0.015 0.5/0.52 1/1':b='0/0.03 0.5/0.48 1/0.94',vignette=PI/5.5,"
    "{credits},"
    "format=yuv420p,noise=alls=6:allf=t[v]"
)
# Letters of a credit that fit across the picture.
LINE = 100
GPU = ("-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", 20, "-b:v", 0,
       "-maxrate", "24M", "-bufsize", "48M")  # fmt: skip
CPU = ("-c:v", "libx264", "-preset", "medium", "-crf", 18, "-maxrate", "24M",
       "-bufsize", "48M")  # fmt: skip


def previs(episode: Episode) -> Path:
    """The draft frames with each shot's number, so notes can name a shot."""
    shots = json.loads((episode.out / "shots.json").read_text(encoding="utf-8"))
    labels = ",".join(
        f"drawtext=fontfile='{FONT}':text='{s['name']} {s['set']} {s['camera']}':"
        f"x=12:y=10:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6:"
        f"enable='between(n,{s['first'] - 1},{s['first'] + s['frames'] - 2})'"
        for s in shots
    )
    graph = f"[0:v]{labels},{credits(episode, 360)},format=yuv420p[v]"
    return encode(episode, "draft", graph, "previs.mp4")


def credits(episode: Episode, height: int) -> str:
    """Where each thing comes from, in the lower left corner for as long as it is in the picture."""
    shots = json.loads((episode.out / "shots.json").read_text(encoding="utf-8"))
    parts = []
    for k, (source, run) in enumerate(groupby(shots, key=lambda s: str(s["source"]))):
        if not source:
            continue
        same = list(run)
        start = same[0]["first"] - 1
        end = same[-1]["first"] + same[-1]["frames"] - 1

        # drawtext prints a line break as a box, so each line is a text of its own.
        for up, line in enumerate(reversed(credit_lines(source))):
            # The words go through a file, so nothing in them is read as a command.
            words = episode.out / "credits" / f"{k:03}-{up}.txt"
            words.parent.mkdir(exist_ok=True)
            words.write_text(line, encoding="utf-8")

            parts.append(
                f"drawtext=fontfile='{PLAIN}':textfile='{words}':expansion=none:"
                f"fontsize={height * 0.034:.0f}:fontcolor=0xEEE2BE:"
                f"box=1:boxcolor=black@0.55:boxborderw={height * 0.012:.0f}:"
                f"x={height * 0.055:.0f}:y=h-{height * (0.05 + 0.065 * up):.0f}-ascent:"
                f"alpha='min(1,min((n-{start})/8,({end}-n)/8))*0.9':"
                f"enable='between(n,{start},{end})'"
            )
    return ",".join(parts) or "null"


def credit_lines(source: str) -> list[str]:
    """The sources of a credit in lines that fit, broken only between two sources."""
    lines: list[str] = []
    for one in source.split(" · "):
        if lines and len(lines[-1]) + len(one) + 3 <= LINE:
            lines[-1] += f" · {one}"
        else:
            lines.append(one)
    return lines


def look(episode: Episode) -> Path:
    stills = sorted((episode.out / "look").glob("*.jpg"))
    target = episode.out / "look.jpg"
    inputs = [part for still in stills for part in ("-i", still)]
    sheet = f"concat=n={len(stills)},scale=960:-2,tile=3x{-(-len(stills) // 3)}"
    ffmpeg(*inputs, "-filter_complex", sheet, "-frames:v", 1, "-q:v", 2, target)
    return target


def final(episode: Episode) -> Path:
    graph = GRADE.format(width=1920, height=1080, credits=credits(episode, 1080))
    return encode(episode, "final", graph, "final.mp4")


def encode(episode: Episode, frames: str, graph: str, name: str) -> Path:
    target = episode.out / name
    ffmpeg("-framerate", FPS, "-i", episode.out / frames / "%05d.jpg",
           "-i", episode.out / "sound.wav", "-filter_complex", graph, "-map", "[v]", "-map", "1:a",
           *(GPU if has_gpu() else CPU), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", 48000,
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", target)  # fmt: skip
    return target


def has_gpu() -> bool:
    """ffmpeg lists NVENC on machines with no NVIDIA card, so encode a second to find out."""
    test = ["-f", "lavfi", "-i", "testsrc2=s=1280x720:d=1", "-c:v", "h264_nvenc", "-f", "null", "-"]
    return subprocess.run(["ffmpeg", "-nostdin", *test], capture_output=True).returncode == 0
