"""A printed map on a wooden table, and what gathers on it: pins, pencil lines, label tape, a paper
boat, and the letters and photographs beside it."""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import bpy
from mathutils import Vector, noise
from origami import boat
from papers import Paper
from parts import (
    FPS,
    TABLE,
    Camera,
    Set,
    add,
    daylight,
    label,
    printed,
    solid,
    surface,
    table,
    turned,
)
from pencil import Line, drawing, hold, marker, pencil, stroke

WIDE = 0.42
FALLS = 0.3  # seconds that a pin takes to land
RED, WHITE = (0.62, 0.02, 0.015), (0.80, 0.76, 0.66)
BOAT = 0.021
DRAUGHT = 0.0010  # how deep its keel lies in the paper, so it floats on the river
ABOVE = 0.10  # where the boat falls from, over the top edge of the picture
# Seconds that the boat takes to fall, to lie still, to draw back, and to rest at the end.
DROPS, SETTLES, CROUCHES, RESTS = 0.80, 0.35, 0.30, 0.55
TAPE = 0.012  # every label comes off one roll, so two on a map never differ in height
# Where a camera looks, as shares of the sheet, where it stands from there, its lens, and where
# its label lies.
VIEWS = {
    "country": ((0.42, 0.56), (0.04, -0.40, 0.45), 45, (0.285, 0.70)),
    "whole": ((0.53, 0.50), (0.03, -0.42, 0.56), 46, (0.27, 0.68)),
    "table": ((0.50, 0.46), (0.04, -0.50, 0.88), 45, (0.27, 0.80)),
    "north": ((0.27, 0.15), (0.03, -0.24, 0.26), 45, (0.27, 0.152)),
    "spread": ((0.35, 0.48), (0.03, -0.35, 0.385), 45, (0.275, 0.625)),
    "border": ((0.25, 0.31), (0.03, -0.20, 0.17), 48, (0.20, 0.27)),
    "caribbean": ((0.565, 0.305), (0.03, -0.18, 0.15), 48, (0.56, 0.36)),
    "middle": ((0.37, 0.33), (0.03, -0.18, 0.15), 48, (0.31, 0.385)),
    "river": ((0.66, 0.34), (0.03, -0.27, 0.27), 45, (0.80, 0.352)),
    "selva": ((0.565, 0.475), (0.02, -0.20, 0.14), 48, (0.51, 0.42)),
    "basin": ((0.665, 0.475), (0.02, -0.24, 0.18), 46, (0.66, 0.545)),
    "amazon": ((0.80, 0.475), (0.03, -0.20, 0.14), 48, (0.79, 0.525)),
}


def build(scene: bpy.types.Scene, models: Path, out: Path, shots: list[dict]) -> Set:
    table(scene, models)
    picture = bpy.data.images.load(str(out / f"{shots[0]['set']}.png"))
    tall = WIDE * picture.size[1] / picture.size[0]
    chart = add(scene, "map", folded(tall), printed(picture))
    chart.location.z = TABLE + 0.001

    def on(spot: tuple[float, float]) -> Vector:
        """From a share of the sheet, right and down, to the table."""
        x, y = (spot[0] - 0.5) * WIDE, (0.5 - spot[1]) * tall
        return Vector((x, y, TABLE + 0.001 + relief(x, y, tall)))

    daylight(scene, 30)

    cameras = {
        name: Camera(on(spot) + Vector(eye), on(spot) + Vector((0, 0.01, 0)), lens, 5.6)
        for name, (spot, eye, lens, _) in VIEWS.items()
    }
    near = shots[0]["set"] == "map"
    small = 1.0 if near else 0.72

    # A place can be white in one chapter and red in another, after the table was cleared.
    stuck = {(*p["spot"], p["red"]) for shot in shots for p in shot["pins"]}
    heads = {key: pin(scene, RED if key[2] else WHITE) for key in sorted(stuck)}
    holes = {tuple(h["spot"]): hole(scene, on(tuple(h["spot"])))
             for shot in shots for h in shot["holes"]}  # fmt: skip
    slid = {p["name"]: p for shot in shots for p in shot["papers"]}
    papers = {
        name: Paper(scene, p, out, TABLE + 0.001, k) for k, (name, p) in enumerate(slid.items())
    }

    ruled = {(m["paper"], m["mark"]): m["line"] for shot in shots for m in shot["ruled"]}
    lines = {}
    width = 0.0034 if near else 0.0026
    for shot in shots:
        for route in shot["routes"]:
            key = route["name"], route["maybe"]
            if key not in lines:
                lines[key] = Line(scene, traced(route["points"], on), width, dashed=route["maybe"])
    for (paper, mark), line in ruled.items():
        # A mark of four numbers is a ring in pencil, and one of three is the marker's.
        wet = len(line) == 3
        lines[paper, mark] = Line(
            scene, papers[paper].ruled(line), 0.0036 if wet else 0.0012, wet=wet
        )
        papers[paper].carry(lines[paper, mark])

    def pile(shot: dict) -> None:
        """Each shot has its own piles: after the table was cleared, the first sheet lies low."""
        lying = [papers[p["name"]] for p in shot["papers"]]
        for k, sheet in enumerate(lying):
            sheet.settle(lying[:k])

    tools = {"pencil": pencil(scene), "marker": marker(scene)}
    sailed = {b["route"] for shot in shots for b in shot["boats"]}
    boats = {route: add(scene, "boat", boat(BOAT)) for route in sorted(sailed)}

    def beside(tag: bpy.types.Object, spot: tuple[float, float]) -> Vector:
        """Where a place's label lies: under its pin, or to the right if another pin is there."""
        long, high = tag.data.vertices[-1].co.xy
        under = on(spot) + Vector((0.006, -0.031, 0))
        for key in stuck:
            gap = on(key[:2]) - under
            if abs(gap.x) < long + 0.004 and abs(gap.y) < high + 0.004:
                return on(spot) + Vector((long + 0.010, 0.010, 0))
        return under

    def covers(tag: bpy.types.Object, place: Vector, shot: dict) -> bool:
        """Whether the label would lie on another one that is already on the map, or touch it."""
        long, high = tag.data.vertices[-1].co.xy
        high += 0.4 * TAPE
        for other in (tags[t["text"]] for t in shot["labels"] if t["text"] in tags):
            wide, deep = other.data.vertices[-1].co.xy
            gap = place - other.location
            if other is not tag and abs(gap.x) < long + wide and abs(gap.y) < high + deep:
                return True
        return False

    tags = {}
    for shot in shots:
        if shot["text"] and shot["text"] not in tags:
            tag = tags[shot["text"]] = label(scene, shot["text"], TAPE)
            place = beside(tag, shot["spot"]) if shot["spot"] else on(VIEWS[shot["camera"]][3])
            row = next(tag["row"] for tag in shot["labels"] if tag["text"] == shot["text"])
            place.y -= 1.4 * TAPE * row
            while covers(tag, place, shot):
                place.y -= 0.4 * TAPE
            # Stiff tape rests on the highest fold under it.
            under = [relief(place.x + v.co.x, place.y + v.co.y, tall) for v in tag.data.vertices]
            tag.location = (place.x, place.y, TABLE + 0.0014 + max(under))
            tag.rotation_euler.z = math.radians(3 if shot["spot"] else -2)

    # Where labels lie one under another, the camera looks lower from the start.
    rows = {}
    for shot in shots:
        for tag in shot["labels"] if shot["spot"] else ():
            if tag["text"] == shot["text"]:
                spot = tuple(shot["spot"])
                rows[spot] = max(rows.get(spot, 0), tag["row"])

    def follow(shot: dict) -> Camera | None:
        pile(shot)
        if shot["paper"]:
            known = papers[shot["paper"]]
            return known.camera([known.marks[mark] for mark in shot["marks"]])
        if shot["camera"] == "hole":
            foot = on(shot["spot"])
            return Camera(foot + Vector((0.012, -0.085, 0.062)), foot, 50, 11)
        if shot["camera"] != "place":
            return None
        foot = on(shot["spot"]) - Vector((0, 0.8 * TAPE * rows.get(tuple(shot["spot"]), 0), 0))
        eye, look = Vector((0.04, -0.245, 0.155)), Vector((0.006, -0.012, 0.008))
        return Camera(foot + eye, foot + look, 50, 11)

    def pose(shot: dict, n: int) -> None:
        pile(shot)
        for line in lines.values():
            line.upto(0.0)
        known = [(lines[r["name"], r["maybe"]], r["new"]) for r in shot["routes"]]
        known += [(lines[m["paper"], m["mark"]], m["new"]) for m in shot["ruled"]]
        for line, new in known:
            if not new:
                line.upto(1.0)

        sailing = {b["route"]: b["new"] for b in shot["boats"]}
        for route, hull in boats.items():
            hull.hide_render = route not in sailing
            if route in sailing:
                sail(hull, course(lines, route), voyage(shot, n) if sailing[route] else None)

        far, lifted = drawing(shot, n)
        # A boat that sails draws its own route.
        mine = [line for line, new in known if new and not any(sailing.values())]
        drawn, tip = stroke(mine, far) if mine else ([], None)
        if tip and shot["paper"]:
            # The lines of a sheet were traced before anything lay under it.
            tip.z += papers[shot["paper"]].up
        for line, share in zip(mine, drawn, strict=True):
            line.upto(share)
        used = (
            "marker" if any(m["new"] and len(m["line"]) == 3 for m in shot["ruled"]) else "pencil"
        )
        for name, tool in tools.items():
            hold(tool, tip if name == used else None, n / FPS, lifted)

        lying = {p["name"]: p["new"] for p in shot["papers"]}
        for name, sheet in papers.items():
            if name in shot["off"]:
                sheet.lift(n / FPS - shot["wait"])
            elif name in lying:
                sheet.put(n / FPS if lying[name] else None)
            else:
                sheet.put(0.0)

        for name, sheet in papers.items():
            marks = [sheet.marks[m] for m in shot["lit"]] if name == shot["paper"] else []
            sheet.shade(marks, n / FPS - shot["wait"])

        stand(shot, n)

    def stand(shot: dict, n: int) -> None:
        for head in heads.values():
            for part in (head, *head.children):
                part.hide_render = True
        for spot, pit in holes.items():
            fresh = {tuple(h["spot"]): h["new"] for h in shot["holes"]}
            for part in (pit, *pit.children):
                part.hide_render = spot not in fresh or (
                    fresh[spot] and n / FPS < shot["wait"] + 0.5
                )

        landing = [p["spot"] for p in shot["pins"] if p["new"]]
        pulled = [p["spot"] for p in shot["pins"] if p["out"]]
        lands = shot["wait"] + FALLS
        # Many pins land one after another, and the last is in before the shot ends.
        apart = max(shot["frames"] / FPS * 0.75 - lands, 0) / max(len(landing) - 1, 1)

        for p in shot["pins"]:
            late = n / FPS - lands - apart * landing.index(p["spot"]) if p["new"] else math.inf
            head = heads[*p["spot"], p["red"]]
            head.scale = [small] * 3
            stick(head, on(tuple(p["spot"])), late)
            if p["out"]:
                turn = 0.18 * pulled.index(p["spot"])
                pull(head, on(tuple(p["spot"])), n / FPS - shot["wait"] - turn)

    things = {text: [tag, *tag.children] for text, tag in tags.items()}
    return Set(scene, cameras, pose, labels=things, follow=follow, rise=0.35)


def course(lines: dict, route: str) -> Line:
    return next(line for key, line in lines.items() if key[0] == route)


@dataclass(frozen=True)
class Voyage:
    """Seconds since a boat landed, and where in its trip it is, from 0 to 1 at each stage."""

    landed: float  # below 0 while it still falls
    crouch: float  # it draws back before it leaves
    trip: float
    arrived: float  # seconds since it stopped, or below 0


def voyage(shot: dict, n: int) -> Voyage:
    """The boat lands once the camera shows its river, and rests before the shot ends."""
    second, whole = n / FPS, shot["frames"] / FPS
    lands = shot["wait"]
    leaves = lands + SETTLES + CROUCHES
    stops = max(whole - RESTS, leaves + 1.0)
    return Voyage(
        landed=second - lands,
        crouch=min(max((second - lands - SETTLES) / CROUCHES, 0.0), 1.0),
        trip=min(max((second - leaves) / (stops - leaves), 0.0), 1.0),
        arrived=second - stops,
    )


def sail(hull: bpy.types.Object, line: Line, trip: Voyage | None) -> None:
    """Put the boat on its route and draw the route up to it. Without a trip it lies at the end.

    It falls, squashes and springs back, draws back with its bow up, sails, and pitches forward
    when it stops.
    """
    trip = trip or Voyage(math.inf, 1.0, 1.0, math.inf)
    if trip.landed < -DROPS:
        hull.hide_render = True
        return
    share = trip.trip**2 * (3 - 2 * trip.trip)
    off = min(trip.trip / 0.12, 1.0)
    back = math.sin(math.pi / 2 * trip.crouch) * (1 - off)
    # Its bow rises while it speeds up and sinks while it brakes, then swings out.
    push = off * math.cos(math.pi * trip.trip) if trip.trip < 1 else 0.0
    halt = spring(trip.arrived, 11, math.pi / 2)

    ahead = line.at(min(share + 0.02, 1.0)) - line.at(max(share - 0.02, 0.0))
    bow = Vector((ahead.x, ahead.y, 0)).normalized()
    # The air holds paper up, so it gains little speed and swings from side to side.
    fallen = min(1 + trip.landed / DROPS, 1.0)
    high = ABOVE * (1 - fallen**1.5)
    swing = (1 - fallen) * math.sin(fallen * 9)
    side = Vector((-bow.y, bow.x, 0)) * 0.02 * swing
    hull.location = line.at(share) - bow * 0.005 * back + side + Vector((0, 0, high - DRAUGHT))

    waves = math.sin(math.pi * trip.trip)
    roll = 0.10 * waves * math.sin(trip.trip * 17) + 0.16 * spring(trip.landed, 14) - 0.6 * swing
    pitch = -0.16 * back + 0.12 * (halt - push)
    hull.rotation_euler = (roll, pitch, math.atan2(bow.y, bow.x))

    squash = 0.30 * spring(trip.landed, 22, 1.4) + 0.10 * back
    hull.scale = (1 + squash / 2, 1 + squash / 2, 1 - squash)
    line.upto(share)


def spring(late: float, speed: float, start: float = 0.0) -> float:
    """What is left of a knock after `late` seconds: it swings and dies away."""
    return math.exp(-late * 6) * math.sin(late * speed + start) if 0 <= late < 2 else 0.0


def traced(points: list[list[float]], on: Callable[[tuple[float, float]], Vector]) -> list[Vector]:
    """The route on the paper, in steps short enough to follow its folds."""
    found = []
    for a, b in zip(points, points[1:], strict=False):
        steps = max(round(math.dist(a, b) * WIDE / 0.0012), 1)
        for k in range(steps):
            share = k / steps
            found.append(on((a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)))
    found.append(on(tuple(points[-1])))
    return [point + Vector((0, 0, 0.0005)) for point in found]


def stick(head: bpy.types.Object, foot: Vector, late: float) -> None:
    """The pin, `late` seconds after it lands."""
    lean = Vector((0.22, 0.10, 1)).normalized()
    high = 0.16 * (late / 0.14) ** 2 if late < 0 else 0.0
    shake = 0.05 * math.exp(-late * 9) * math.sin(late * 55) if 0 < late < 2 else 0.0
    for part in (head, *head.children):
        part.hide_render = high > 1
    head.location = foot + lean * high
    head.rotation_euler = (lean + Vector((shake, 0, 0))).to_track_quat("Z", "Y").to_euler()


def pull(head: bpy.types.Object, foot: Vector, late: float) -> None:
    """The pin, `late` seconds after a hand began to draw it out. Its hole stays."""
    lean = Vector((0.22, 0.10, 1)).normalized()
    # It gives a little, and then it comes.
    share = max(late, 0.0) / 0.5
    high = 0.0015 * min(share, 1.0) + 0.16 * max(share - 1, 0.0) ** 2
    for part in (head, *head.children):
        part.hide_render = high > 0.16
    head.location = foot + lean * high
    head.rotation_euler = lean.to_track_quat("Z", "Y").to_euler()


def relief(x: float, y: float, tall: float) -> float:
    """The sheet was folded in six and does not lie flat."""
    height = 0.0016 * (noise.noise(Vector((x * 9, y * 9, 3.1))) + 0.6)
    for at, way in ((x + WIDE / 6, 1), (x - WIDE / 6, -1), (y - 0.02, 1)):
        height += way * 0.0030 * math.exp(-abs(at) / 0.012)
    return max(height, 0.0)


def folded(tall: float) -> bpy.types.Mesh:
    across, up = 168, 224
    points, faces, spots = [], [], []
    for j in range(up + 1):
        for i in range(across + 1):
            x, y = (i / across - 0.5) * WIDE, (j / up - 0.5) * tall
            points.append((x, y, relief(x, y, tall)))
            spots.append((i / across, j / up))
    for j in range(up):
        for i in range(across):
            a = j * (across + 1) + i
            faces.append((a, a + 1, a + across + 2, a + across + 1))
    mesh = solid("map", points, faces)
    layer = mesh.uv_layers.new()
    for loop in mesh.loops:
        layer.data[loop.index].uv = spots[loop.vertex_index]
    return mesh


def pin(scene: bpy.types.Scene, colour: tuple[float, float, float]) -> bpy.types.Object:
    """Its point is at the origin."""
    steps = [math.pi * k / 16 for k in range(17)]
    ball = [(max(0.0036 * math.sin(a), 0.0001), 0.0215 - 0.0036 * math.cos(a)) for a in steps]
    plastic = surface("pin", colour, 0.16, coat_weight=0.6)
    head = add(scene, "pin", turned("pin", ball, 32), plastic)
    steel = surface("steel", (0.7, 0.7, 0.72), 0.22, metallic=1.0)
    needle = turned("needle", [(0.00005, -0.001), (0.0004, 0.003), (0.0004, 0.019)], 12)
    add(scene, "needle", needle, steel).parent = head
    dent = surface("dent", (0.02, 0.012, 0.008), 1.0)
    chance = random.Random(3)
    ring = [(0.0007 + 0.0001 * chance.random(), 0.0002), (0.00005, 0.0002)]
    add(scene, "dent", turned("dent", ring, 12), dent).parent = head
    return head


def hole(scene: bpy.types.Scene, foot: Vector) -> bpy.types.Object:
    """What a pin leaves in the paper: a dark point with a torn, raised edge."""
    dark = surface("hole", (0.006, 0.004, 0.003), 1.0)
    torn = surface("torn", (0.46, 0.39, 0.28), 1.0)
    chance = random.Random(round(foot.x * 1e4))
    pit = add(scene, "hole", turned("hole", [(0.0008, 0.0003), (0.00005, 0.0003)], 20), dark)
    edge = turned("edge", [(0.0007, 0.0003), (0.0009, 0.0004), (0.0016, 0.0001)], 20)
    for vertex in edge.vertices:
        vertex.co *= 1 + chance.uniform(-0.16, 0.16)
    add(scene, "edge", edge, torn).parent = pit
    pit.location = foot
    return pit
