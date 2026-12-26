"""Zones set off on a figure, as with a highlighter."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.diagrams import depth_profile, strat_log
from geochem.diagrams.major import harker, tas
from geochem.diagrams.ree import la_yb_yb
from geochem.highlight import frames, highlight

ROCKS = pd.DataFrame({"SiO2": [48.0, 55, 62, 70], "Na2O": [2.0, 3, 4, 4.5], "K2O": [0.5, 1, 2, 4], "MgO": [9.0, 6, 3, 1],
                      "La": [5.0, 12, 30, 60], "Yb": [2.0, 1.5, 1, 0.8]})
CORE = pd.DataFrame({"Depth": range(1, 9), "Zn": [30.0, 40, 80, 60, 50, 45, 40, 35], "Pb": [10.0, 12, 30, 20, 15, 12, 11, 10]})


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def zones(fig):
    return [a for ax in fig.axes for a in ax.patches if a.get_gid() == "zone"] + [a for a in fig.artists if a.get_gid() == "zone"]


def corners(patch):
    """x0, y0, x1, y1 in the units of the axes."""
    xy = patch.get_xy()
    return (*xy.min(axis=0), *xy.max(axis=0))


def test_a_box_is_where_it_is_asked():
    fig = tas(ROCKS)
    limits = fig.axes[0].get_xlim(), fig.axes[0].get_ylim()
    assert highlight(fig, x=(50, 57), y=(2, 6), color="#00FF00", alpha=0.4)
    zone, = zones(fig)
    assert corners(zone) == pytest.approx((50, 2, 57, 6))
    assert zone.get_facecolor() == pytest.approx((0, 1, 0, 0.4))
    assert (fig.axes[0].get_xlim(), fig.axes[0].get_ylim()) == limits


def test_it_is_under_the_points_and_over_the_fields():
    fig = tas(ROCKS)
    highlight(fig, x=(50, 57), y=(2, 6))
    dots = min(c.get_zorder() for c in fig.axes[0].collections if c.get_gid() != "reference")
    fields = max((p.get_zorder() for p in fig.axes[0].patches if p.get_gid() != "zone"), default=0)
    assert fields < zones(fig)[0].get_zorder() < dots


def test_without_x_or_y_it_is_a_band():
    fig = tas(ROCKS)
    highlight(fig, x=(50, 57))
    highlight(fig, y=(2, 6))
    (x0, x1), (y0, y1) = fig.axes[0].get_xlim(), fig.axes[0].get_ylim()
    up, across = map(corners, zones(fig))
    assert up == pytest.approx((50, y0, 57, y1)) and across == pytest.approx((x0, 2, x1, 6))


def test_an_oval_is_round_on_a_log_scale():
    fig = la_yb_yb(ROCKS)
    highlight(fig, x=(2, 8), y=(5, 20), shape="oval")
    zone, = zones(fig)
    assert corners(zone) == pytest.approx((2, 5, 8, 20), rel=1e-3)
    middle = np.log(zone.get_xy()).mean(axis=0)
    assert np.exp(middle) == pytest.approx((4, 10), rel=0.05)


def test_a_zone_drawn_by_hand():
    fig = tas(ROCKS)
    highlight(fig, points=[(50, 2), (57, 3), (52, 6)], shape="free")
    assert zones(fig)[0].get_xy()[:3].tolist() == [[50, 2], [57, 3], [52, 6]]


def test_its_name_is_written_inside():
    fig = tas(ROCKS)
    highlight(fig, x=(50, 57), y=(2, 6), name="Mineralized")
    text, = [t for t in fig.axes[0].texts if t.get_text() == "Mineralized"]
    assert text.get_gid() == "zone" and 2 < text.get_position()[1] <= 6


def test_a_zone_belongs_to_one_panel():
    fig = harker(ROCKS)
    names = [f["name"] for f in frames(fig)]
    assert len(set(names)) == len(names) > 1
    assert highlight(fig, x=(50, 57), y=(1, 2), panel=names[1])
    assert zones(fig)[0].axes is fig.axes[1]
    assert not highlight(fig, x=(50, 57), panel="another")
    assert len(zones(fig)) == 1


def test_a_level_goes_across_every_column():
    fig = depth_profile(CORE)
    assert highlight(fig, y=(3, 4), name="Layer")
    zone, = zones(fig)
    x0, y0, x1, y1 = corners(zone)
    scale = next(ax for ax in fig.axes if ax.get_label() == "scale")
    levels = fig.transFigure.inverted().transform(scale.transData.transform([(0, 3), (0, 4)]))[:, 1]
    first = min(ax.get_position().x0 for ax in fig.axes if ax.get_label() in ("Zn", "Pb"))
    assert (x0, x1) == pytest.approx((first, 1)) and sorted(levels) == pytest.approx([y0, y1])


def test_a_zone_follows_its_column():
    """The columns can be put in another order, or taken out."""
    def middle(columns):
        fig = depth_profile(CORE, elements=columns)
        found = highlight(fig, x=(0, 1), y=(3, 4), columns=("Zn", "Zn"))
        if not found:
            return None, None
        box = next(ax for ax in fig.axes if ax.get_label() == "Zn").get_position()
        x0, _, x1, _ = corners(zones(fig)[0])
        return (x0, x1), (box.x0, box.x1)

    for columns in (["Zn", "Pb"], ["Pb", "Zn"]):
        where, column = middle(columns)
        assert where == pytest.approx(column)
    assert middle(["Pb"]) == (None, None)


def test_a_log_has_levels_too():
    fig = strat_log(CORE)
    frame, = frames(fig)
    assert frame["columns"] and len({c[0] for c in frame["columns"]}) == len(frame["columns"])
    assert highlight(fig, y=(3, 4)) and len(zones(fig)) == 1


def test_impossible_places_are_left_out():
    fig = la_yb_yb(ROCKS)
    assert not highlight(fig, x=(-3, -1), y=(5, 20))
    assert not highlight(fig, x=(float("nan"), 3))
    assert not highlight(fig, points=[(1, 2)], shape="free")
    assert not zones(fig)


@pytest.mark.parametrize("draw, df", [(tas, ROCKS), (harker, ROCKS), (depth_profile, CORE), (strat_log, CORE)])
def test_the_files_can_be_written(draw, df, tmp_path):
    fig = draw(df)
    highlight(fig, y=(3, 4), name="A", edge=True)
    size = fig.get_tightbbox().size
    for kind in ("png", "pdf", "svg"):
        fig.savefig(tmp_path / f"a.{kind}", bbox_inches="tight", dpi=50)
    assert fig.get_tightbbox().size == pytest.approx(size)


def test_it_is_offered_by_the_package():
    assert geochem.highlight is highlight


def test_the_legend_stays_where_it_was():
    """Left to itself, it moves away from what is added."""
    fig = tas(ROCKS.assign(Group=["A", "A", "B", "B"]), group_col="Group")
    fig.draw_without_rendering()
    legend = fig.axes[0].get_legend()
    before = legend.get_window_extent().extents
    box = fig.axes[0].transData.inverted().transform(before.reshape(2, 2))
    highlight(fig, x=tuple(box[:, 0]), name="Under the legend")
    fig.draw_without_rendering()
    assert legend.get_window_extent().extents == pytest.approx(before, abs=1)


def test_the_names_of_the_fields_are_over_it():
    fig = tas(ROCKS)
    names = min(t.get_zorder() for t in fig.axes[0].texts)
    highlight(fig, x=(50, 57), y=(2, 6))
    assert zones(fig)[0].get_zorder() < names
