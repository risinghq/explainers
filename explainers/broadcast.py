"""A picture after an aerial, a cable and a worn tape: the composite signal of an old broadcast.

Brightness and colour share one wire. Brightness loses its fine detail and rings at hard edges,
colour smears sideways, and each leaks into the other as crawling dots.
"""

from typing import Any

import numpy as np
from numpy.typing import NDArray

Picture = NDArray[np.float32]

TO_YIQ = np.array([[0.299, 0.587, 0.114], [0.596, -0.274, -0.322], [0.211, -0.523, 0.312]], "f4")
TO_RGB = np.linalg.inv(TO_YIQ).astype("f4")
CARRIER = 0.25  # cycles to a pixel


def received(picture: NDArray[np.uint8], frame: int, *, static: float = 0.0) -> NDArray[np.uint8]:
    """`static`, from 0 to 1, is how much of the picture is lost to snow."""
    rng = np.random.default_rng(frame)
    height, width, _ = picture.shape
    y, i, q = np.moveaxis((picture.astype("f4") / 255) @ TO_YIQ.T, -1, 0)

    # The camera tube blooms: what is bright flattens and spreads.
    y = np.minimum(y, 0.82 + (y - 0.82) * 0.35)
    y = y + 0.22 * lowpass(np.maximum(y - 0.45, 0), 0.018)

    columns = np.arange(width, dtype="f4")[None, :]
    rows = np.arange(height, dtype="f4")[:, None]
    turn = 2 * np.pi * CARRIER * columns + np.pi * (rows + frame)
    wire = y + lowpass(i, 0.05) * np.cos(turn) + lowpass(q, 0.03) * np.sin(turn)
    wire = wire + rng.normal(0, 0.035, wire.shape)
    hit = rng.random((height, 1)) < 0.1
    wire = wire + hit * rng.normal(0, 0.05, (height, 1))
    # A ghost off a nearby building.
    wire = wire + 0.07 * np.roll(wire, 13, axis=1)

    y = lowpass(wire, 0.19)
    # The peaking a set adds to look sharp.
    y = y + 0.75 * (y - lowpass(y, 0.09))
    i = 2 * lowpass(wire * np.cos(turn), 0.035)
    q = 2 * lowpass(wire * np.sin(turn), 0.03)
    # The heads read colour late, and two lines low.
    i, q = (np.roll(c, (2, 4), axis=(0, 1)) * 0.9 for c in (i, q))

    out: NDArray[Any] = wobble(np.stack([y, i, q], axis=-1) @ TO_RGB.T, frame, rng)
    if static:
        snow = rng.random((height, width // 2, 1)).repeat(2, axis=1)
        out = np.where(rng.random((height, 1, 1)) < static, snow, out)
    seen: NDArray[np.uint8] = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    return seen


def lowpass(lines: NDArray[Any], cutoff: float) -> Picture:
    """Cut the detail along each line above `cutoff` cycles to a pixel."""
    keep = 1 / (1 + (np.fft.rfftfreq(lines.shape[1]) / cutoff) ** 6)
    return np.fft.irfft(np.fft.rfft(lines, axis=1) * keep, lines.shape[1], axis=1).astype("f4")


def wobble(picture: NDArray[Any], frame: int, rng: np.random.Generator) -> NDArray[Any]:
    """Each line starts a little early or late. The last ones tear where the heads switch."""
    height = picture.shape[0]
    line = np.arange(height)
    shift = 0.7 * np.sin(line / 37 + frame * 0.4) + rng.normal(0, 0.45, height)
    shift += np.clip(line - (height - 12), 0, None) * (2.0 + np.sin(frame * 1.7))
    bounce = int(rng.random() < 0.12)
    moved = [np.roll(picture[(k + bounce) % height], round(s), axis=0) for k, s in enumerate(shift)]
    return np.stack(moved)
