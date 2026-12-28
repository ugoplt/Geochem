"""Several figures on one page, with a letter each."""
import io
import re

import matplotlib.pyplot as plt
import numpy as np
import pytest
from PIL import Image

from geochem.catalog import DIAGRAMS
from geochem.plate import LETTERS, arrange, draw_plate, save_plate


def figures(*sizes, title="Title of the figure"):
    for size in sizes:
        fig, ax = plt.subplots(figsize=size)
        ax.plot([0, 1], [0, 1])
        ax.set(xlabel="x", ylabel="y", title=title)
        yield fig


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def test_a_row_fills_the_width_and_its_figures_have_one_height():
    places, high = arrange([(4, 4), (8, 4), (4, 3), (4, 3)], columns=2, width=7, gap=0.2)
    heights = [size[1] * place.scale for size, place in zip([(4, 4), (8, 4), (4, 3), (4, 3)], places)]
    assert heights[0] == pytest.approx(heights[1]) and heights[2] == pytest.approx(heights[3])
    assert places[1].x + 8 * places[1].scale == pytest.approx(7) and places[3].x + 4 * places[3].scale == pytest.approx(7)
    assert places[2].y == pytest.approx(heights[0] + 0.2) and high == pytest.approx(heights[0] + 0.2 + heights[2])


def test_the_last_row_is_not_blown_up():
    places, _ = arrange([(4, 3)] * 3, columns=2, width=7, gap=0.2)
    assert places[2].scale == pytest.approx(places[0].scale) and places[2].x == 0
    alone, _ = arrange([(4, 3)], columns=3, width=7, gap=0.2)
    assert alone[0].scale == pytest.approx(7 / 4)


@pytest.mark.parametrize("fmt, start", [("png", b"\x89PNG"), ("pdf", b"%PDF"), ("svg", b"<?xml")])
def test_a_page_in_each_format(fmt, start):
    data, said = draw_plate(list(figures((6, 5), (6, 5), (9, 5))), fmt, columns=2, width=190, dpi=100)
    assert data.startswith(start) and said["width"] == 190 and said["height"] > 100
    assert 0 < said["least_text"] <= said["most_text"] < 20


def test_the_width_asked_for_is_that_of_the_file():
    figs = list(figures((6, 5), (6, 5)))
    png, said = draw_plate(figs, "png", columns=2, width=140, dpi=254)
    assert Image.open(io.BytesIO(png)).size == (1400, round(said["height"] * 10))
    pdf, _ = draw_plate(figs, "pdf", columns=2, width=140)
    wide, high = map(float, re.search(rb"/MediaBox \[ ?0 0 ([\d.]+) ([\d.]+)", pdf).groups())
    assert wide == pytest.approx(140 / 25.4 * 72, abs=0.1) and high == pytest.approx(said["height"] / 25.4 * 72, abs=0.2)
    svg = draw_plate(figs, "svg", columns=2, width=140)[0].decode()
    assert re.search(r'<svg[^>]*width="140mm"', svg)


def test_the_names_inside_an_svg_are_not_shared():
    svg = draw_plate(list(figures((6, 5), (6, 5))), "svg", columns=2)[0].decode()
    names = re.findall(r'\bid="([^"]+)"', svg)
    assert len(names) == len(set(names)) and set(re.findall(r'(?:href="|url\()#([^")]+)', svg)) <= set(names)


def test_each_figure_is_where_it_should_be():
    colors = ["red", "lime", "blue"]
    figs = [plt.figure(figsize=(4, 3), facecolor=c) for c in colors]
    for fig in figs:
        fig.add_axes([0, 0, 1, 1]).set_facecolor(fig.get_facecolor())
    picture = np.asarray(Image.open(io.BytesIO(draw_plate(figs, "png", columns=2, width=100, letters=None, dpi=100)[0])).convert("RGB")).astype(int)
    high, wide = picture.shape[:2]
    for (y, x), color in zip([(.25, .25), (.25, .75), (.75, .25)], [(255, 0, 0), (0, 255, 0), (0, 0, 255)]):
        assert tuple(picture[int(y * high), int(x * wide)]) == color
    assert tuple(picture[int(.75 * high), int(.75 * wide)]) == (255, 255, 255)


def test_letters():
    assert LETTERS["a)"](0) == "a)" and LETTERS["(a)"](2) == "(c)" and LETTERS["A"](1) == "B" and LETTERS["a"](27) == "ab"
    figs = list(figures((6, 5), (6, 5)))
    with_letters, without = (draw_plate(figs, "png", letters=how, dpi=80)[0] for how in ("a)", None))
    assert with_letters != without


def test_a_letter_is_never_over_the_figure():
    """One whose title goes to the corner has a line of its own for the letter."""
    short = draw_plate(list(figures((6, 5), (6, 5))), "png", dpi=80)[1]
    long = draw_plate(list(figures((6, 5), (6, 5), title="A title that is as wide as the whole figure, from side to side and more")), "png", dpi=80)[1]
    plain = draw_plate(list(figures((6, 5), (6, 5), title="A title that is as wide as the whole figure, from side to side and more")), "png", dpi=80, letters=None)[1]
    assert long["height"] > plain["height"] + 3 and short["least_text"] > 0


def test_the_figures_are_as_they_were():
    fig, = figures((6, 5))
    before = fig.dpi, tuple(fig.get_size_inches())
    for fmt in ("pdf", "png", "svg"):
        draw_plate([fig], fmt)
    assert (fig.dpi, tuple(fig.get_size_inches())) == before


def test_save_plate_with_the_diagrams(tmp_path):
    import pandas as pd
    df = pd.DataFrame({"SiO2": [50, 55, 60], "Na2O": [3, 4, 4], "K2O": [1, 2, 3], "MgO": [7, 5, 2], "FeO": [9, 7, 5]})
    save_plate([DIAGRAMS["TAS"][0](df), DIAGRAMS["AFM"][0](df)], tmp_path / "plate.pdf", letters="A")
    assert (tmp_path / "plate.pdf").read_bytes().startswith(b"%PDF")
    with pytest.raises(ValueError, match="pdf, png, svg"):
        save_plate([plt.figure()], tmp_path / "plate.eps")
    with pytest.raises(ValueError, match="figure"):
        draw_plate([], "pdf")


def test_a_last_row_with_a_large_figure_is_as_readable_as_the_others():
    places, _ = arrange([(6, 5), (6, 5), (15, 12)], columns=2, width=7.5, gap=0.2)
    assert places[2].scale == pytest.approx(min(places[0].scale, 7.5 / 15))


def test_the_pdf_has_every_point_and_every_line():
    """The PDF writer leaves out the markers that are past the page, and the page is smaller than the figures."""
    def crosses(fig_size):
        fig, ax = plt.subplots(figsize=fig_size)
        ax.plot(range(50), range(50), "s", ms=5)
        return fig
    plt.rcParams["pdf.compression"] = 0
    try:
        pdf, _ = draw_plate([crosses((20, 5))], "pdf", columns=1, width=90)
    finally:
        plt.rcdefaults()
    markers = re.findall(rb"/M\d+ Do", pdf)
    assert len(markers) >= 50


def test_a_name_longer_than_its_axis_is_whole():
    fig, = figures((8.46, 3.85))
    fig.dpi = 72
    fig.axes[0].set_ylabel("Sample / Primitive Mantle (Sun & McDonough 1989)", fontsize=12)
    page = np.asarray(Image.open(io.BytesIO(draw_plate([fig], "png", width=190, letters=None, dpi=150)[0])).convert("L"))
    dark = np.argwhere(page <= 200)
    lengths = {}
    for dpi in (72, 132, 200, 264, 400):
        fig.dpi = dpi
        fig.draw_without_rendering()
        box, whole = fig.axes[0].yaxis.label.get_window_extent(), fig.get_tightbbox()
        lengths[dpi] = [round(float(v), 3) for v in (box.y0 / dpi, box.y1 / dpi, whole.y0, whole.y1)]
    assert page[0].min() > 200 and page[-1].min() > 200, (page.shape, dark.min(0), dark.max(0), np.argwhere(page[[0, -1]] <= 200)[:12].tolist(), lengths)


def test_the_page_does_not_depend_on_the_pixels_of_the_figures():
    heights = []
    for dpi in (50, 200):
        fig, = figures((5, 2.2))
        fig.dpi = dpi
        fig.axes[0].set_ylabel("Sample / Primitive Mantle (Sun & McDonough 1989)")
        heights.append(draw_plate([fig], "pdf")[1]["height"])
    assert heights[0] == heights[1]
