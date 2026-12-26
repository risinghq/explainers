"""The railway station across the street, in metres, as a plain model."""

import bpy
from cutouts import arched, cut, oval, stand
from staged import PALE, PLAIN, block, plain


def station(scene: bpy.types.Scene, left: float) -> None:
    """The railway station: a hall with three arches, a gable and a clock."""
    wall, trim, wide = plain("wall", PLAIN), plain("trim", PLAIN * 1.5), 20.0
    outline = [(0, 0), (wide, 0), (wide, 6.4), (13.6, 6.4), (10, 9.4), (6.4, 6.4), (0, 6.4)]
    arches = [arched(x, 0, x + 3.4, 4.9) for x in (2.2, 8.3, 14.4)]
    clock = oval((10, 7.4), 0.72, 0.72)
    stand(cut(scene, "station", [outline, *arches, clock], wall, 0.6), (left, 0.3, 0))

    for x, low, right, high in [(2.2, 0, 5.6, 4.9), (8.3, 0, 11.7, 4.9), (14.4, 0, 17.8, 4.9)]:
        ring = [arched(x - 0.2, low, right + 0.2, high + 0.2), arched(x, low, right, high)]
        stand(cut(scene, "arch", ring, plain("frame", PALE), 0.12), (left, -0.06, 0))
    face = [oval((10, 7.4), 0.9, 0.9), clock]
    stand(cut(scene, "clock", face, plain("frame", PALE), 0.12), (left, -0.06, 0))
    stand(cut(scene, "dial", [clock], plain("frame", PALE), 0.01), (left, 0.3, 0))

    block(scene, (left - 0.2, -0.3, 6.2), (left + 6.4, 0, 6.5), trim)
    block(scene, (left + 13.6, -0.3, 6.2), (left + wide + 0.2, 0, 6.5), trim)
    block(scene, (left, 4.0, 0), (left + wide, 12, 6.2), wall)
    for x in (left, left + wide - 0.3):
        block(scene, (x, 0.5, 0), (x + 0.3, 4, 6.2), wall)
