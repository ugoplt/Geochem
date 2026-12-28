"""The points of any figure in the color of a value, with its scale."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import LogNorm, Normalize, to_hex

from geochem.by_value import ValueColors, by_group
from geochem.customize import customize
from geochem.diagrams import ree_pattern, tas, xy
from geochem.highlight import frames

ROCKS = pd.DataFrame({
    "Sample": list("abcdef"), "Unit": ["U1", "U1", "U2", "U2", "U3", "U3"],
    "SiO2": [48.0, 52, 57, 62, 68, 74], "Na2O": [2.0, 3, 3.5, 4, 4.2, 4.4], "K2O": [0.5, 1, 2, 3, 4, 5],
    "Zr": [40.0, 90, 150, np.nan, 300, 420],
    **{e: [a * k for k in (1, 1.5, 2, 3, 4, 6)] for e, a in zip(("La", "Ce", "Nd", "Sm", "Eu", "Gd", "Dy", "Er", "Yb"), (5, 12, 8, 2, .7, 2.2, 2, 1.1, 1))},
})


def colored(fig, group=None, value="Zr", **how):
    return customize(fig, values=ValueColors(by_group(ROCKS, group, ROCKS[value]), f"{value} (ppm)", **how), group_styles=how.pop("styles", {}))


def dots(ax):
    return [c for c in ax.collections if isinstance(c, PathCollection) and c.get_gid() not in ("reference", "point")]


def bar(fig):
    return [ax for ax in fig.axes if hasattr(ax, "_colorbar")]


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def test_each_point_has_the_color_of_its_value():
    fig = colored(tas(ROCKS))
    points, = dots(fig.axes[0])
    fig.canvas.draw()
    norm = Normalize(40, 420)
    wanted = [to_hex(plt.get_cmap("viridis")(norm(v))) if v == v else to_hex("0.85") for v in ROCKS["Zr"]]
    assert [to_hex(c) for c in points.get_facecolor()] == wanted
    assert bar(fig)[0].get_ylabel() == "Zr (ppm)"


def test_the_scale_is_out_of_the_figure_and_no_place_for_a_zone():
    fig = colored(tas(ROCKS))
    fig.canvas.draw()
    right = max(ax.get_tightbbox().x1 for ax in fig.axes if ax not in bar(fig))
    assert bar(fig)[0].bbox.x0 > right and len(frames(fig)) == 1


def test_the_groups_keep_their_shapes_and_share_one_scale():
    styles = {"U1": {"marker": "o"}, "U2": {"marker": "s"}, "U3": {"marker": "^"}}
    fig = customize(xy(ROCKS, x="SiO2", y="K2O", group_col="Unit"), values=ValueColors(by_group(ROCKS, "Unit", ROCKS["Zr"]), "Zr"), group_styles=styles)
    groups = dots(fig.axes[0])
    assert {(c.norm.vmin, c.norm.vmax) for c in groups} == {(40, 420)} and len(bar(fig)) == 1
    legend = fig.axes[0].get_legend()
    assert [t.get_text() for t in legend.get_texts()] == ["U1", "U2", "U3"]
    assert len({to_hex(h.get_markerfacecolor()) for h in legend.legend_handles}) == 1       # the shape says the group, not the color


def test_no_legend_when_it_would_say_nothing():
    same = {u: {"marker": "o"} for u in ("U1", "U2", "U3")}
    fig = customize(xy(ROCKS, x="SiO2", y="K2O", group_col="Unit"), values=ValueColors(by_group(ROCKS, "Unit", ROCKS["Zr"]), "Zr"), group_styles=same)
    assert fig.axes[0].get_legend() is None


def test_the_curves_of_rare_earths_too():
    fig = colored(ree_pattern(ROCKS, group_col="Unit"), "Unit", "SiO2")
    curves = [c for c in fig.axes[0].collections if isinstance(c, LineCollection) and c.get_gid() == "values"]
    assert [v for c in curves for v in c.get_array()] == list(ROCKS["SiO2"]) and sum(len(c.get_segments()) for c in curves) == 6
    assert not any(line.get_visible() for line in fig.axes[0].lines)                       # nor the medians, in the colors of the groups
    assert len(bar(fig)) == 1 and fig.axes[0].get_legend() is None


@pytest.mark.parametrize("values, scale, norm", [([1, 10, 100, 1000, 5, 6], None, LogNorm), ([1, 2, 3, 4, 5, 6], None, Normalize),
                                                 ([1, 2, 3, 4, 5, 6], "log", LogNorm), ([-1, 10, 100, 1000, 5, 6], "log", LogNorm)])
def test_the_scale_suits_the_values(values, scale, norm):
    assert type(ValueColors({"": values}, "x", scale).norm()) is norm


@pytest.mark.parametrize("values", [[np.nan] * 6, [1.0, 2.0]])
def test_nothing_is_colored_when_who_is_who_is_unknown(values):
    fig = customize(tas(ROCKS), values=ValueColors({"": values}, "x"))
    assert not bar(fig)


def test_one_point_apart_keeps_the_color_of_its_value():
    fig = customize(tas(ROCKS), values=ValueColors(by_group(ROCKS, None, ROCKS["Zr"]), "Zr"), point_styles={"": {0: {"size": 200}}})
    apart, = [c for c in fig.axes[0].collections if c.get_gid() == "point"]
    assert to_hex(apart.get_facecolor()[0]) == to_hex(plt.get_cmap("viridis")(0.0))


def test_a_chosen_scale_of_colors():
    fig = colored(xy(ROCKS, x="SiO2", y="K2O"), cmap="magma")
    assert dots(fig.axes[0])[0].get_cmap().name.startswith("magma")


def test_the_curves_tell_their_groups_by_their_shapes():
    styles = {"U1": {"marker": "o"}, "U2": {"marker": "s"}, "U3": {"marker": "^"}}
    fig = customize(ree_pattern(ROCKS, group_col="Unit"), values=ValueColors(by_group(ROCKS, "Unit", ROCKS["SiO2"]), "SiO2"), group_styles=styles)
    legend = fig.axes[0].get_legend()
    assert [t.get_text() for t in legend.get_texts()] == ["U1", "U2", "U3"]
    assert len({to_hex(h.get_markerfacecolor()) for h in legend.legend_handles}) == 1


def test_a_log_scale_is_written_in_plain_numbers():
    fig = customize(tas(ROCKS), values=ValueColors({"": [0.1, 1, 10, 20, 5, 6]}, "MgO", "log"))
    fig.canvas.draw()
    written = [t.get_text() for t in bar(fig)[0].get_yticklabels() if t.get_text()]
    assert {"0.1", "1", "10"} <= set(written) and not any("$" in t for t in written)
