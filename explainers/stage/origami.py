"""Boats and houses folded from paper."""

import bpy
from parts import roughen, solid, surface


def boat(size: float) -> bpy.types.Mesh:
    """The boat every child folds: an open hull with a peak in the middle. Its bow is on +X."""
    half, beam, rim = size / 2, size * 0.17, size * 0.26
    points = [
        (-half, 0, rim * 1.35), (half, 0, rim * 1.35), (-half * 0.5, 0, 0), (half * 0.5, 0, 0),
        (0, -beam, rim), (0, beam, rim),
        (-half * 0.55, 0, rim * 0.5), (half * 0.55, 0, rim * 0.5),
        (0, -beam * 0.25, size * 0.52), (0, beam * 0.25, size * 0.52),
        (0, -beam * 0.5, rim * 0.4), (0, beam * 0.5, rim * 0.4),
    ]  # fmt: skip
    faces = [
        (0, 2, 4), (2, 3, 4), (3, 1, 4), (0, 5, 2), (2, 5, 3), (3, 5, 1),
        (6, 10, 8), (10, 7, 8), (7, 11, 9), (11, 6, 9), (6, 8, 9), (7, 9, 8),
    ]  # fmt: skip
    return painted(solid("boat", points, faces, smooth=False))


def house(size: float) -> bpy.types.Mesh:
    """Its gable faces the viewer and its roof is of darker paper, or from above it is a box."""
    x, y, wall, ridge = size * 0.42, size * 0.34, size * 0.5, size * 0.88
    eave, drop = size * 0.09, size * 0.08
    points = [
        (-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0),
        (-x, -y, wall), (x, -y, wall), (x, y, wall), (-x, y, wall),
        (-x, 0, ridge), (x, 0, ridge),
        (-x - eave, -y - eave, wall - drop), (x + eave, -y - eave, wall - drop),
        (x + eave, y + eave, wall - drop), (-x - eave, y + eave, wall - drop),
        (-x - eave, 0, ridge + 0.0006), (x + eave, 0, ridge + 0.0006),
    ]  # fmt: skip
    faces = [
        (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 9, 5), (3, 0, 4, 8, 7),
        (10, 11, 15, 14), (12, 13, 14, 15),
    ]  # fmt: skip
    mesh = solid("house", [(-y, x, z) for x, y, z in points], faces, smooth=False)
    for roof in mesh.polygons[-2:]:
        roof.material_index = 1
    return painted(mesh)


def painted(mesh: bpy.types.Mesh) -> bpy.types.Mesh:
    paper = surface("folded", (0.74, 0.68, 0.55), 0.85)
    roughen(paper, 90, 0.0002)
    mesh.materials.append(paper)
    mesh.materials.append(surface("roof", (0.13, 0.17, 0.22), 0.8))
    return mesh
