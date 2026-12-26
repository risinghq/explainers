"""A dark desk under a lamp, where letters, reports and photographs pile up to be read."""

from pathlib import Path

import bpy
from cards import cloth
from papers import Paper
from parts import FPS, Camera, Set
from pencil import Line, drawing, hold, marker, pencil, stroke

TOP = 0.001
INKED, RINGED = 0.0036, 0.0012  # the width of the marker's line and of the pencil's


def build(scene: bpy.types.Scene, _models: Path, out: Path, shots: list[dict]) -> Set:
    cloth(scene)
    plans = {p["name"]: p for shot in shots for p in shot["papers"]}
    papers = {name: Paper(scene, p, out, TOP, k) for k, (name, p) in enumerate(plans.items())}
    lines = ruled(scene, papers, shots)
    tools = {"pencil": pencil(scene), "marker": marker(scene)}

    def pile(shot: dict) -> None:
        """Each shot has its own pile: after the desk was cleared, the first sheet lies low."""
        lying = [papers[p["name"]] for p in shot["papers"]]
        for k, sheet in enumerate(lying):
            sheet.settle(lying[:k])

    def follow(shot: dict) -> Camera:
        pile(shot)
        paper = papers[shot["paper"]]
        return paper.camera([paper.marks[mark] for mark in shot["marks"]])

    def pose(shot: dict, n: int) -> None:
        pile(shot)
        write(shot, n)
        lying = {p["name"]: p["new"] for p in shot["papers"]}

        for name, sheet in papers.items():
            if name in shot["off"]:
                sheet.lift(n / FPS - shot["wait"])
            elif name in lying:
                sheet.put(n / FPS if lying[name] else None)
            else:
                sheet.put(0.0)

            marks = [sheet.marks[m] for m in shot["lit"]] if name == shot["paper"] else []
            sheet.shade(marks, n / FPS - shot["wait"])

    def write(shot: dict, n: int) -> None:
        for line in lines.values():
            line.upto(0.0)
        for m in shot["ruled"]:
            if not m["new"]:
                lines[m["paper"], m["mark"]].upto(1.0)

        fresh = [m for m in shot["ruled"] if m["new"]]
        mine = [lines[m["paper"], m["mark"]] for m in fresh]
        far, lifted = drawing(shot, n)
        drawn, tip = stroke(mine, far) if mine else ([], None)
        for line, share in zip(mine, drawn, strict=True):
            line.upto(share)
        if tip:
            # The lines of a sheet were traced before anything lay under it.
            tip.z += papers[shot["paper"]].up

        used = "marker" if any(wet(m) for m in fresh) else "pencil"
        for name, tool in tools.items():
            hold(tool, tip if name == used else None, n / FPS, lifted)

    return Set(scene, {}, pose, follow=follow, rise=0.35)


def wet(mark: dict) -> bool:
    """A mark of three numbers is the marker's, and one of four is a ring in pencil."""
    return len(mark["line"]) == 3


def ruled(
    scene: bpy.types.Scene, papers: dict[str, Paper], shots: list[dict]
) -> dict[tuple[str, str], Line]:
    marks = {(m["paper"], m["mark"]): m for shot in shots for m in shot["ruled"]}
    lines = {}
    for (name, mark), m in marks.items():
        width = INKED if wet(m) else RINGED
        line = Line(scene, papers[name].ruled(m["line"]), width, wet=wet(m))
        papers[name].carry(line)
        lines[name, mark] = line
    return lines
