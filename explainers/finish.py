"""Grade the rendered frames, add grain, glow and sound, and encode."""

import json
import subprocess
from pathlib import Path

from explainers.drawn import FONT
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
    "format=yuv420p,noise=alls=6:allf=t[v]"
)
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
    return encode(episode, "draft", f"[0:v]{labels},format=yuv420p[v]", "previs.mp4")


def look(episode: Episode) -> Path:
    stills = sorted((episode.out / "look").glob("*.jpg"))
    target = episode.out / "look.jpg"
    inputs = [part for still in stills for part in ("-i", still)]
    sheet = f"concat=n={len(stills)},scale=960:-2,tile=3x{-(-len(stills) // 3)}"
    ffmpeg(*inputs, "-filter_complex", sheet, "-frames:v", 1, "-q:v", 2, target)
    return target


def final(episode: Episode) -> Path:
    return encode(episode, "final", GRADE.format(width=1920, height=1080), "final.mp4")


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
