"""Films the shots that `tape` planned. Runs inside Blender.

    blender -b --factory-startup --python run.py -- EPISODE_OUT MODELS TARGET draft|look|final

`look` films one late frame of each shot at final quality. Frames that exist are kept, so a stopped
render goes on where it was.
"""

import json
import sys
from pathlib import Path

import bpy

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
from parts import FPS, Camera, Set, aim, arrive, creep, leave, travel  # noqa: E402

DRIFT = 0.012  # share of the way to its subject that it goes in a second, always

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


def standing(stage: Set, before: dict | None, shot: dict, n: int) -> Camera:
    """Where the camera is. It cuts to a set, and then it moves from shot to shot. `before` is the
    last shot of the same set, however long ago."""

    def at(one: dict, frames: int) -> Camera:
        # The television holds for half a minute, and there the camera must not stop.
        most = 0.36 if one["set"] == "tv" else 0.18
        drift = min(DRIFT * (one["still"] + frames) / FPS, most)
        return creep(stage.camera(one), drift + one["push"] * frames / one["frames"])

    here = at(shot, n)
    if not before or shot["cut"]:
        return here
    share = min(n / (shot["travel"] * FPS), 1.0)
    return travel(at(before, before["frames"] + n), here, share, stage.rise)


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
