"""Hand-made things: thick mud walls, planks, floor tiles and clay jars, none of them straight.

Each fault has its cause. A wall is plastered by hand, a plank dries and bends, a tile sinks where
people walk. The faults are the same in every render.
"""

import math

import bpy
from mathutils import Vector, noise
from parts import Place, add, solid, turned
from staged import grained, plain

Hole = tuple[float, float, float, float]  # left, low, right, high


def uneven(mesh: bpy.types.Mesh, by: float, size: float, seed: float = 0.0) -> None:
    """Moves each point by up to about `by`, and points closer than `size` move together."""
    away = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    for point in mesh.vertices:
        point.co += noise.noise_vector(point.co / size + away) * by


def steps(start: float, end: float, edges: list[float], step: float) -> list[float]:
    """The lines of a grid that keeps each of the `edges`, with no gap wider than `step`."""
    stops = sorted({start, end, *(e for e in edges if start < e < end)})
    lines = [start]
    for a, b in zip(stops, stops[1:], strict=False):
        count = math.ceil((b - a) / step)
        lines += [a + (b - a) * (k + 1) / count for k in range(count)]
    return lines


def sheet(
    name: str, size: Hole, thick: float, holes: list[Hole] | None = None, *, step: float = 0.22
) -> bpy.types.Mesh:
    """A standing slab with holes, in fine squares so that `uneven` can bend it. Its front is at
    y = 0 and its back at y = `thick`."""
    holes = holes or []
    left, low, right, high = size
    across = steps(left, right, [e for hole in holes for e in (hole[0], hole[2])], step)
    up = steps(low, high, [e for hole in holes for e in (hole[1], hole[3])], step)

    def full(i: int, j: int) -> bool:
        if not (0 <= i < len(across) - 1 and 0 <= j < len(up) - 1):
            return False
        x, z = (across[i] + across[i + 1]) / 2, (up[j] + up[j + 1]) / 2
        return not any(a < x < c and b < z < d for a, b, c, d in holes)

    known: dict[tuple[int, int, int], int] = {}
    points: list[Place] = []

    def at(i: int, j: int, side: int) -> int:
        if (i, j, side) not in known:
            known[i, j, side] = len(points)
            points.append((across[i], side * thick, up[j]))
        return known[i, j, side]

    faces = []
    for i in range(len(across) - 1):
        for j in range(len(up) - 1):
            if not full(i, j):
                continue
            ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            faces.append(tuple(at(*corner, 0) for corner in ring))
            faces.append(tuple(at(*corner, 1) for corner in reversed(ring)))

            beside = [(i, j - 1), (i + 1, j), (i, j + 1), (i - 1, j)]
            for k, other in enumerate(beside):
                if not full(*other):
                    a, b = ring[k], ring[(k + 1) % 4]
                    faces.append((at(*b, 0), at(*a, 0), at(*a, 1), at(*b, 1)))
    return solid(name, points, faces)


def softened(thing: bpy.types.Object, by: float) -> bpy.types.Object:
    """Edges that hands and years have rounded."""
    bevel = thing.modifiers.new("worn", "BEVEL")
    bevel.width, bevel.segments = by, 3
    bevel.limit_method, bevel.angle_limit = "ANGLE", math.radians(50)
    return thing


def mud_wall(
    scene: bpy.types.Scene, size: Hole, thick: float, holes: list[Hole], tone: float, seed: float
) -> bpy.types.Object:
    mesh = sheet("mud wall", size, thick, holes)
    uneven(mesh, 0.045, 1.3, seed)
    uneven(mesh, 0.014, 0.35, seed + 1)
    return softened(add(scene, "mud wall", mesh, grained("plaster", tone, 26, 0.006)), 0.045)


def plank(
    scene: bpy.types.Scene, size: Hole, thick: float, tone: float, seed: float
) -> bpy.types.Object:
    """A board that has dried. Its tone differs a little from that of the next one."""
    mesh = sheet("plank", size, thick, step=0.3)
    uneven(mesh, 0.011, 0.9, seed)
    shade = round(tone * (1 + 0.28 * noise.noise(Vector((seed * 1.7, 0.3, 0.6)))), 3)
    return softened(add(scene, "plank", mesh, plain(f"wood {shade}", shade)), 0.006)


def pole(
    scene: bpy.types.Scene, start: Place, end: Place, radius: float, seed: float
) -> bpy.types.Object:
    """A trunk without its bark, thinner at its end."""
    long = (Vector(end) - Vector(start)).length
    rings = [(radius * (1 - 0.25 * k / 12), long * k / 12) for k in range(13)]
    mesh = turned("pole", [(0.0, 0.0), *rings, (0.0, long)], around=12)
    uneven(mesh, 0.05, 1.6, seed)
    thing = add(scene, "pole", mesh, plain("pole", 0.07))
    thing.location = start
    thing.rotation_euler = (Vector(end) - Vector(start)).to_track_quat("Z", "Y").to_euler()
    return thing


def floor(scene: bpy.types.Scene, low: tuple[float, float], high: tuple[float, float]) -> None:
    """Square bricks on earth. Some have sunk, and light from a low door shows it."""
    side, points, faces = 0.31, [], []
    rows, columns = (math.ceil((high[k] - low[k]) / side) for k in (1, 0))
    for row in range(rows):
        for k in range(columns):
            where = Vector((k * 1.37, row * 1.71, 0.5))
            slip = noise.noise_vector(where)
            sunk = noise.noise(where * 0.13) * 0.02
            turn, half = slip.z * 0.035, side / 2 - 0.007
            x = low[0] + (k + 0.5) * side + slip.x * 0.006
            y = low[1] + (row + 0.5) * side + slip.y * 0.006

            first = len(points)
            for z in (-0.06, 0.0):
                for a, b in ((-half, -half), (half, -half), (half, half), (-half, half)):
                    tilt = (a * slip.x + b * slip.y) * 0.035
                    points.append((x + a - b * turn, y + b + a * turn, z + sunk + tilt))
            faces += [tuple(first + n for n in ring) for ring in (
                (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]  # fmt: skip
    mesh = solid("bricks", points, faces, smooth=False)
    softened(add(scene, "bricks", mesh, grained("brick", 0.13, 40, 0.003)), 0.008)


def jar(
    scene: bpy.types.Scene, place: Place, high: float, belly: float, mouth: float, seed: float
) -> float:
    """A clay jar for water, open at the top. Returns the radius that the water fills at 88 % of its
    height."""
    outline = [(0.0, 0.0), (0.42, 0.0), (0.62, 0.10), (0.86, 0.26), (1.0, 0.46), (0.97, 0.60),
               (0.80, 0.76), (0.0, 0.88), (0.0, 0.92), (0.0, 0.97), (0.0, 1.0)]  # fmt: skip
    lip = [mouth * 1.04, mouth, mouth * 1.10, mouth * 1.14]
    wall = [(r * belly, z * high) for r, z in outline[:7]]
    wall += [(r, z * high) for r, (_, z) in zip(lip, outline[7:], strict=True)]
    inside = [(mouth * 0.98, high), (mouth * 0.90, high * 0.95), (mouth * 0.92, high * 0.86),
              (belly * 0.8, high * 0.7), (belly * 0.5, high * 0.1), (0.0, high * 0.08)]  # fmt: skip

    mesh = turned("jar", [*wall, *inside], around=40)
    uneven(mesh, 0.022, 0.4, seed)
    add(scene, "jar", mesh, grained("clay", 0.17, 34, 0.004)).location = place
    return mouth * 0.93
