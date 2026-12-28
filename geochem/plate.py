"""
Several figures on one page, each with its letter, as an article wants them:

    save_plate([tas_diagram(df), afm_diagram(df), ree_diagram(df)], "plate.pdf", columns=2, width=190)

The figures of a row have the same height and fill the width of the page. PDF and SVG stay vector.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_mixed import MixedModeRenderer
from matplotlib.backends.backend_pdf import Op, PdfFile, RendererPdf
from matplotlib.figure import Figure
from matplotlib.text import Text
from matplotlib.transforms import Bbox
from PIL import Image

MM = 1 / 25.4
FORMATS = ("pdf", "png", "svg")
_SHARP = 200                                             # dpi
_LONGER = 0.02                                           # what a text may gain with another number of pixels
# mm: one column of a journal, one and a half, two
WIDTHS = {"1 colonne (90 mm)": 90, "1,5 colonne (140 mm)": 140, "2 colonnes (190 mm)": 190}


def _letter(i: int) -> str:
    return (_letter(i // 26 - 1) if i >= 26 else "") + chr(97 + i % 26)


LETTERS = {"a": _letter, "a)": lambda i: f"{_letter(i)})", "(a)": lambda i: f"({_letter(i)})", "A": lambda i: _letter(i).upper()}


@dataclass
class Place:
    """Where a figure goes: inches from the top left corner of the page, and what its own inches are multiplied by."""
    x: float
    y: float
    scale: float


def arrange(sizes: list[tuple[float, float]], columns: int, width: float, gap: float, above=()) -> tuple[list[Place], float]:
    """
    Rows of `columns` figures, all as wide as the page, and the height of the page. `above`: what to
    leave free over each row. A last row that is not full is not enlarged more than the one before it.
    """
    places, y, last = [], 0.0, None
    for first in range(0, len(sizes), columns):
        row = sizes[first:first + columns]
        high = (width - gap * (len(row) - 1)) / sum(w / h for w, h in row)
        if last is not None and len(row) < columns:
            high = min(high, last * max(h for _, h in row))
        free = above[first // columns] if above else 0
        x, last = 0.0, float(np.mean([high / h for _, h in row]))
        for w, h in row:
            places.append(Place(x, y + free, high / h))
            x += w * high / h + gap
        y += free + high + gap
    return places, y - gap


def _texts(fig):
    return [t for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip()]


def _drawn(fig, around) -> list[Bbox]:
    """Where the texts, the axes and the legends are, in inches. A tick past the end of its axis has a text that is not drawn."""
    edge = Bbox(np.asarray(around) * fig.dpi).padded(1)
    # before matplotlib 3.11, `around` leaves out what a label has past its axis
    labels = {axis.label for ax in fig.axes if ax.get_visible() and ax.axison for axis in (ax.xaxis, ax.yaxis) if axis.get_visible()}
    drawn = [Bbox.from_extents(b.x0 - _LONGER * b.width, b.y0 - _LONGER * b.height, b.x1 + _LONGER * b.width, b.y1 + _LONGER * b.height)
             for t in _texts(fig) for b in [t.get_window_extent()]
             if t in labels or edge.contains(b.x0, b.y0) and edge.contains(b.x1, b.y1)]
    drawn += [ax.get_window_extent() for ax in fig.axes if ax.get_visible() and ax.axison]
    drawn += [legend.get_window_extent() for legend in [*fig.legends, *(ax.get_legend() for ax in fig.axes)] if legend]
    return [Bbox(np.asarray(b) / fig.dpi) for b in drawn]


def _corner_is_free(drawn, box, wide, high) -> bool:
    """Whether nothing is in the top left corner of a figure: wide by high, in inches."""
    corner = Bbox.from_extents(box.x0, box.y1 - high, box.x0 + wide, box.y1 + 1)
    return not any(corner.overlaps(b) for b in drawn)


def _page(letters, size, font) -> Figure:
    """The letters alone, on a page without a color."""
    page = Figure(figsize=size, facecolor="none")
    FigureCanvasAgg(page)
    for text, (x, y) in letters:
        page.text(x / size[0], 1 - y / size[1], text, fontsize=font, fontweight="bold", va="top", ha="left")
    return page


def draw_plate(figures, fmt: str = "pdf", columns: int = 2, width: float = 190, letters: str | None = "a", dpi: int = 300,
               gap: float = 4, letter_size: float = 11) -> tuple[bytes, dict]:
    """
    The page as a file, and what to know of it: its width and height in mm, and the smallest and
    the largest text once printed, in points. `width` and `gap` in mm, `letters` one of LETTERS.
    """
    figures = list(figures)
    if fmt not in FORMATS:
        raise ValueError(f"format possible : {', '.join(FORMATS)}")
    if not figures:
        raise ValueError("aucune figure à mettre sur la planche")
    boxes, inside = [], []
    for fig in figures:
        before, fig.dpi = fig.dpi, _SHARP                    # a text is narrower with few pixels
        fig.draw_without_rendering()
        around = fig.get_tightbbox()
        inside.append(_drawn(fig, around))
        boxes.append(Bbox.union([around, *inside[-1]]).padded(0.04))
        fig.dpi = before
    wide, high_letter = width * MM, 1.25 * letter_size / 72
    names = [LETTERS[letters](i) if letters else "" for i in range(len(figures))]
    sizes, columns = [(b.width, b.height) for b in boxes], min(max(int(columns), 1), len(figures))
    places, high = arrange(sizes, columns, wide, gap * MM)
    above = [0.0] * len(figures)
    for i, (drawn, box, name, place) in enumerate(zip(inside, boxes, names, places)):
        room = (0.7 * len(name) + 0.4) * letter_size / 72
        if name and not _corner_is_free(drawn, box, room / place.scale, high_letter / place.scale):
            above[i // columns] = high_letter              # a line of their own for the letters of this row
    places, high = arrange(sizes, columns, wide, gap * MM, above)
    page = _page([(name, (p.x, p.y - above[i // columns])) for i, (name, p) in enumerate(zip(names, places))], (wide, high), letter_size)
    data = {"png": _png, "pdf": _pdf, "svg": _svg}[fmt](figures, boxes, places, page, dpi)
    points = [t.get_fontsize() * p.scale for fig, p in zip(figures, places) for t in _texts(fig)] or [letter_size]
    return data, {"width": width, "height": round(float(high / MM), 1), "least_text": round(float(min(points)), 1), "most_text": round(float(max(points)), 1)}


def save_plate(figures, path, **options) -> dict:
    """draw_plate() in a file, whose name says the format."""
    data, said = draw_plate(figures, Path(path).suffix[1:].lower(), **options)
    Path(path).write_bytes(data)
    return said


def _png(figures, boxes, places, page, dpi) -> bytes:
    wide, high = np.rint(page.get_size_inches() * dpi).astype(int)
    whole = Image.new("RGBA", (int(wide), int(high)), "white")
    for fig, box, place in zip(figures, boxes, places):
        out = io.BytesIO()
        # drawn larger, then reduced: with few pixels a text has another width
        finer = int(np.ceil(_SHARP / (dpi * place.scale)))
        fig.savefig(out, format="png", dpi=dpi * place.scale * finer, bbox_inches=box)
        left, top = round(place.x * dpi), round(place.y * dpi)
        drawn = Image.open(out).convert("RGBA").reduce(finer)          # a rounded pixel may go past the page
        whole.alpha_composite(drawn.crop((0, 0, min(drawn.width, whole.width - left), min(drawn.height, whole.height - top))), (left, top))
    page.set_dpi(dpi)
    page.canvas.draw()
    over = Image.fromarray(np.asarray(page.canvas.buffer_rgba()))
    whole.alpha_composite(over.crop((0, 0, *whole.size)))
    out = io.BytesIO()
    whole.convert("RGB").save(out, format="png", dpi=(dpi, dpi))
    return out.getvalue()


def _pdf(figures, boxes, places, page, dpi) -> bytes:
    """All on one page: each figure draws itself with the page moved and scaled under it."""
    wide, high = page.get_size_inches()
    out = io.BytesIO()
    file = PdfFile(out)
    try:
        file.newPage(wide, high)
        whole = Bbox.from_bounds(0, 0, wide, high)
        for fig, box, place in [*zip(figures, boxes, places), (page, whole, Place(0, 0, 1))]:
            before = fig.dpi
            fig.dpi = 72
            try:
                size = file.width, file.height = fig.get_size_inches()      # what is past them is left out
                left, bottom = place.x - box.x0 * place.scale, high - place.y - box.y1 * place.scale
                file.output(Op.gsave)
                file.output(place.scale, 0, 0, place.scale, 72 * left, 72 * bottom, Op.concat_matrix)
                renderer = MixedModeRenderer(fig, *size, dpi, RendererPdf(file, dpi, size[1], size[0]))
                fig.draw(renderer)
                renderer.finalize()
                file.output(Op.grestore)
            finally:
                fig.dpi = before
        file.finalize()
    finally:
        file.close()
    return out.getvalue()


def _svg(figures, boxes, places, page, dpi) -> bytes:
    """Each figure is an <svg> of its own inside the page. The names inside are made different."""
    wide, high = page.get_size_inches()
    parts = []
    for k, (fig, box, place) in enumerate([*zip(figures, boxes, places), (page, Bbox.from_bounds(0, 0, wide, high), Place(0, 0, 1))]):
        out = io.StringIO()
        with rc_context({"savefig.bbox": None}):
            fig.savefig(out, format="svg", dpi=dpi, bbox_inches=box)
        text = out.getvalue()
        text = text[text.index("<svg"):]
        text = re.sub(r"<metadata>.*?</metadata>", "", text, flags=re.S)
        text = re.sub(r'(\bid="|href="#|url\(#)', rf"\g<1>f{k}-", text)
        head, rest = text.split(">", 1)
        view = re.search(r'viewBox="[^"]*"', head)[0]
        parts.append(f'<svg x="{72 * place.x:.3f}" y="{72 * place.y:.3f}" width="{72 * box.width * place.scale:.3f}" '
                     f'height="{72 * box.height * place.scale:.3f}" {view}>{rest}')
    return (f'<?xml version="1.0" encoding="utf-8" standalone="no"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'version="1.1" width="{wide / MM:g}mm" height="{high / MM:g}mm" viewBox="0 0 {72 * wide:.3f} {72 * high:.3f}">\n'
            f'<rect width="100%" height="100%" fill="#ffffff"/>\n{"".join(parts)}</svg>\n').encode()
