"""Films the shots that `tape` planned. Runs inside Blender.

    blender -b --factory-startup --python run.py -- EPISODE_OUT MODELS TARGET draft|look|final

`look` films one late frame of each shot at final quality. Frames that exist are kept, so a stopped
render goes on where it was.
"""

import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))

import atlas  # noqa: E402
import candles  # noqa: E402
import cards  # noqa: E402
import chart  # noqa: E402
import desk  # noqa: E402
import hold  # noqa: E402
import jar  # noqa: E402
import street  # noqa: E402
import tally  # noqa: E402
import television  # noqa: E402
import weeks  # noqa: E402
from parts import FPS, Camera, Set, aim, arrive, leave, travel  # noqa: E402

SETS = {
    "tv": television,
    "map": atlas,
    "continent": atlas,
    "jar": jar,
    "hold": hold,
    "candles": candles,
    "chart": chart,
    "boats": tally,
    "houses": tally,
    "weeks": weeks,
    "street": street,
    "cards": cards,
    "desk": desk,
}

DARKEST = 9.0  # stops under its own light at which nothing of a picture is left
PUSH = 0.12  # the share of its distance that the camera goes in while the picture sinks


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :]
    out, models, target = (Path(a) for a in args[:3])
    shots = json.loads((out / "shots.json").read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=True)
    for name in dict.fromkeys(s["set"] for s in shots):
        mine = [s for s in shots if s["set"] == name]
        film(raised(name, models, out, mine), mine, target, args[3])


def raised(name: str, models: Path, out: Path, shots: list[dict]) -> Set:
    """An empty Blender with one set in it."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return SETS[name].build(bpy.context.scene, models, out, shots)


def film(stage: Set, shots: list[dict], target: Path, quality: str) -> None:
    scene = stage.scene
    scene.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(scene.camera)
    settings(scene, stage.bounces, draft=quality == "draft")
    for before, shot in zip([None, *shots], shots, strict=False):
        count = shot["frames"]
        for n in [count * 3 // 4] if quality == "look" else range(count):
            frame = shot["first"] + n
            path = target / f"{frame:05}.jpg"
            if path.exists():
                continue
            aim(scene.camera, standing(stage, before, shot, n))
            ready(stage, shot, n)
            scene.cycles.seed = frame
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)


def ready(stage: Set, shot: dict, n: int) -> None:
    """Everything in its place for frame `n` of the shot."""
    # The pin of a place goes in before its label.
    lands = shot["wait"] + (0.6 if shot["spot"] else 0.2)
    shown = {tag["text"]: lands if tag["new"] else None for tag in shot["labels"]}
    for text, things in stage.labels.items():
        arrive(things, text in shown, shown.get(text), n)
        if text in shot["off"]:
            leave(things, n / FPS - shot["wait"])
    stage.pose(shot, n)
    shown = risen(shot, n) * (1 - sunk(shot, n))
    stage.scene.view_settings.exposure = max(2 * math.log2(max(shown, 0.001)), -DARKEST)


def risen(shot: dict, n: int) -> float:
    """How much of the picture has come out of the dark, from 0 to 1."""
    return min((n + 1) / (shot["rises"] * FPS), 1.0) if shot["rises"] else 1.0


def sunk(shot: dict, n: int) -> float:
    """How far the picture is on its way into the dark, from 0 to 1."""
    left = shot["frames"] - 1 - n
    return max(1 - left / (shot["sinks"] * FPS), 0.0) if shot["sinks"] else 0.0


def standing(stage: Set, before: dict | None, shot: dict, n: int) -> Camera:
    """Where the camera is. It rests, unless the shot moves it on from the last one of its set, and
    then it rests again. As the picture sinks into the dark, the camera goes in."""
    here = stage.camera(shot)
    if before and not shot["cut"]:
        share = min(n / (shot["travel"] * FPS), 1.0)
        here = travel(stage.camera(before), here, share, stage.rise)

    eye = Vector(here.eye).lerp(Vector(here.look), PUSH * sunk(shot, n) ** 2)
    return replace(here, eye=tuple(eye))


def settings(scene: bpy.types.Scene, bounces: int, *, draft: bool) -> None:
    render = scene.render
    render.resolution_x, render.resolution_y = (640, 360) if draft else (1920, 1080)
    render.image_settings.media_type = "IMAGE"
    render.image_settings.file_format = "JPEG"
    render.image_settings.quality = 96
    render.use_persistent_data = True

    render.engine = "CYCLES"
    scene.cycles.samples = 8 if draft else 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = bounces
    scene.cycles.transmission_bounces = bounces
    scene.cycles.transparent_max_bounces = 32  # a fading body has many layers; past it is black
    scene.view_settings.look = "AgX - Medium High Contrast"

    cards = bpy.context.preferences.addons["cycles"].preferences
    cards.compute_device_type = "OPTIX"
    cards.refresh_devices()
    for device in cards.devices:
        device.use = device.type == "OPTIX"
    card = any(device.use for device in cards.devices)
    scene.cycles.device = "GPU" if card else "CPU"
    scene.cycles.denoiser = "OPTIX" if card else "OPENIMAGEDENOISE"


if __name__ == "__main__":
    main()
