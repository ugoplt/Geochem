"""Uncertainties written beside the elements, their bars on the figures, repeated analyses."""
import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.diagrams import depth_profile, strat_log
from geochem.diagrams.major import harker, tas
from geochem.diagrams.ree import la_yb_yb
from geochem.uncertainty import average, error_bars, stem


def load(tmp_path, text, name="t.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


# ── Reading them ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("header, beside, expected", [
    ("Zn (ppm)", "Zn (ppm) Err", 5), ("Zn (ppm)", "Zn.Error", 5), ("Zn (ppm)", "Zn Error1s", 5), ("Zn (ppm)", "Zn_err", 5),
    ("Zn (ppm)", "Zn 2s", 2.5), ("Zn (ppm)", "Zn (2σ)", 2.5), ("Zn_ppm_mean", "Zn_ppm_2SE", 2.5), ("Zn (ppm)", "Zn 2SE(int)", 2.5),
    ("Zn (ppm)", "±", 5), ("Zn (ppm)", "2SD", 2.5), ("Zn (ppm)", "Error", 5), ("Zn (ppm)", "St.Dev.", 5),
    ("Zn (ppm)", "Zn RSD", 10), ("Zn (ppm)", "Zn (Error%)", 10), ("Zn (ppm)", "RSD (%)", 10), ("Zn (ppm)", "Err Zn", 5),
    ("Zn (ppm)", "Zn Err (ppb)", 0.005), ("Zn (ppm)", "Incertitude Zn", 5), ("Zn (ppm)", "Zn SD", 5), ("ZnO (wt%)", "ZnO Err", 5 * .8034e4),
])
def test_the_error_of_an_element(tmp_path, header, beside, expected):
    data = load(tmp_path, f"Sample,SiO2 (wt%),{header},{beside},Sr (ppm)\nA,50,200,5,300\nB,51,200,5,310\nC,52,200,5,320\n")
    errors = data.errors()
    if header.startswith("ZnO"):
        assert errors["Zn"].iloc[0] == pytest.approx(expected, rel=1e-2)
    else:
        assert errors["Zn"].iloc[0] == pytest.approx(expected)
    assert list(errors.columns) == ["Zn"] and "Sr" in data.canonical_df()
    assert beside in data.uncertainties


def test_what_is_not_an_error(tmp_path):
    data = load(tmp_path, "Sample,Zn (ppm),Zn LOD,Se (ppm),error (°C),Error correlation,Operator\nA,1,2,3,4,5,x\nB,1,2,3,4,5,x\n")
    assert data.errors().empty and data.uncertainties == {}


def test_the_column_with_the_same_unit(tmp_path):
    """A portable XRF that writes each oxide twice."""
    data = load(tmp_path, "Sample,Zn ppm,Zn ppm Err,Zn %,Zn % Err\nA,200,5,0.02,0.0005\nB,300,6,0.03,0.0006\n")
    assert data.errors()["Zn"].tolist() == pytest.approx([5, 6])


def test_the_relative_error_of_a_microprobe(tmp_path):
    data = load(tmp_path, "Sample,SiO2(Mass%),MgO(Mass%),Si(Error%),Mg(Error%)\nA,50,10,1,2\nB,40,20,1,2\n")
    assert data.errors()["SiO2"].tolist() == pytest.approx([.5, .4])
    assert data.errors()["MgO"].tolist() == pytest.approx([.2, .4])


def test_a_level_that_the_file_does_not_say(tmp_path):
    data = load(tmp_path, "Sample,Zn (ppm),Zn Err,Pb (ppm),Pb 2s\nA,200,6,30,2\nB,300,6,40,2\n")
    assert [u.level for _, u in data.uncertainties.values()] == [None, 2]
    assert data.errors(unsaid=2)["Zn"].tolist() == [3, 3] and data.errors(unsaid=2)["Pb"].tolist() == [1, 1]


def test_no_error_for_what_was_not_detected(tmp_path):
    data = load(tmp_path, "Sample,Sr (ppm),Zn (ppm),Zn Err\nA,1,<9,6\nB,1,300,<3\nC,1,300,0\nD,1,300,-4\nE,1,300,4\n")
    assert data.errors()["Zn"].isna().tolist() == [True, True, True, True, False]


def test_the_block_of_errors_of_glitter(tmp_path):
    from test_instruments import GLITTER
    data = load(tmp_path, GLITTER)
    errors = data.errors()
    assert len(errors) == len(data.canonical_df()) and errors.notna().any(axis=None)
    assert all(u.level == 1 for _, u in data.uncertainties.values())


def test_a_line_for_each_element_with_its_error(tmp_path):
    lines = [f"{s},{e},{v},{v / 10},ppm" for s in "AB" for e, v in (("Sr", 100), ("Rb", 20), ("Zr", 50), ("Y", 10))]
    data = load(tmp_path, "Sample,Element,Concentration,Error,Unit\n" + "\n".join(lines))
    assert data.errors()["Sr"].tolist() == [10, 10] and data.errors()["Y"].tolist() == [1, 1]


# ── Bars ────────────────────────────────────────────────────────────────────────

ROCKS = pd.DataFrame({"SiO2": [50., 60, 70], "Na2O": [3., 4, 5], "K2O": [1., 2, 3], "Unit": list("AAB"),
                      "La": [10., 20, 30], "Yb": [2., 2, 2]})


def bars(fig):
    return [(ax, c) for ax in fig.axes for c in ax.collections if c.get_gid() == "error"]


def drawn(function, df, errors, group=None, **kw):
    def draw(table):
        return function(table, group_col=group)
    fig = draw(df)
    found = error_bars(fig, draw, df, pd.DataFrame(errors, index=df.index), **kw)
    return fig, found


def test_a_sum_takes_the_errors_of_its_parts():
    fig, found = drawn(tas, ROCKS, {"SiO2": 1., "Na2O": .3, "K2O": .4})
    assert found
    dots = next(c for c in fig.axes[0].collections if hasattr(c, "_spread"))
    assert dots._spread == pytest.approx(np.array([[1, .5]] * 3))
    (_, x), (_, y) = bars(fig)
    assert x.get_segments()[0] == pytest.approx(np.array([[49, 4], [51, 4]]))
    assert y.get_segments()[0] == pytest.approx(np.array([[50, 3.5], [50, 4.5]]))


def test_a_ratio_takes_the_errors_of_both():
    fig, _ = drawn(la_yb_yb, ROCKS, {"La": [1., 2, 3], "Yb": .02})
    dots = next(c for c in fig.axes[0].collections if hasattr(c, "_spread"))
    place = np.asarray(dots.get_offsets())
    assert dots._spread[:, 1] / place[:, 1] == pytest.approx([np.hypot(.1, .01)] * 3, rel=2e-2)


def test_groups_keep_their_own_errors():
    fig, _ = drawn(tas, ROCKS, {"SiO2": [1., 2, 3]}, group="Unit")
    found = {c.get_label(): c._spread[:, 0].tolist() for c in fig.axes[0].collections if hasattr(c, "_spread")}
    assert found == {"A": pytest.approx([1, 2]), "B": pytest.approx([3])}


def test_twice_sigma_and_a_missing_error():
    fig, _ = drawn(tas, ROCKS, {"SiO2": [1., np.nan, 3]}, times=2)
    (_, x), = bars(fig)
    assert [s[1][0] - s[0][0] for s in x.get_segments()] == pytest.approx([4, 12])


def test_the_bars_fit_in_a_free_axis():
    fig, _ = drawn(harker, ROCKS, {"Na2O": 5.})
    ax = next(ax for ax in fig.axes if any(c.get_gid() == "error" for c in ax.collections))
    assert ax.get_ylim()[0] <= -2 and ax.get_ylim()[1] >= 10


def test_the_bars_have_the_color_of_the_points():
    fig, _ = drawn(tas, ROCKS, {"SiO2": 1.}, group="Unit")
    geochem.customize(fig, geochem.PlotConfig(group_styles={"A": {"color": "#ff0000"}}, point_styles={"A": {1: {"color": "#00ff00"}}},
                                              error_width=2))
    first = bars(fig)[0][1]
    assert first.get_colors()[:, :3].tolist() == [[1, 0, 0], [0, 1, 0]] and first.get_linewidths()[0] == 2


@pytest.mark.parametrize("function", [depth_profile, strat_log])
def test_bars_along_a_core(function):
    core = pd.DataFrame({"Depth": [1., 2, 3, 4], "Hg": [5., 6, 7, 8], "Zn": [50., 60, 70, 80]})
    fig, _ = drawn(function, core, {"Hg": 1., "Zn": 5.})
    spread = {c._column.split()[0]: c._spread for ax in fig.axes for c in ax.collections if hasattr(c, "_spread")}
    shown = {c._column.split()[0]: c.get_offsets()[:, 0] for ax in fig.axes for c in ax.collections if hasattr(c, "_spread")}
    for name, share in (("Hg", 1 / 5), ("Zn", 5 / 50)):
        assert spread[name][0, 0] / shown[name][0] == pytest.approx(share)
        assert (spread[name][:, 1] == 0).all()


def test_nothing_without_errors_and_no_figure_left_open():
    before = plt.get_fignums()
    fig, found = drawn(tas, ROCKS, {"Zr": 1.})
    plt.close(fig)
    assert not found and plt.get_fignums() == before


# ── Repeated analyses ───────────────────────────────────────────────────────────

def test_one_mean_for_each_sample():
    df = pd.DataFrame({"Sample": ["A", "B", "A", "A"], "Zn": [10., 5, 20, 30], "Sr": [1., 2, np.nan, 3], "Unit": ["x", "y", "x", "z"]})
    errors = pd.DataFrame({"Zn": [1., .5, 1, 1]})
    mean, spread, members = average(df, df["Sample"], errors)
    assert mean["Zn"].tolist() == [20, 5] and mean["Sr"].tolist() == [2, 2] and mean["Unit"].tolist() == ["x", "y"]
    assert members == [[0, 2, 3], [1]]
    assert spread["Zn"].tolist() == [10, .5]               # a single analysis keeps its own error
    assert spread["Sr"].iloc[0] == pytest.approx(np.sqrt(2)) and np.isnan(spread["Sr"].iloc[1])


def test_analyses_without_a_name_stay_apart():
    df = pd.DataFrame({"Zn": [1., 2, 3]})
    assert len(average(df, pd.Series([None, None, "A"]), pd.DataFrame(index=df.index))[0]) == 3


@pytest.mark.parametrize("name, short", [("AB-1_2", "AB-1"), ("AB-1 - 12", "AB-1"), ("G3.1", "G3"), ("AB_a", "AB"), ("MAR2_20", "MAR2"),
                                         ("AB12", "AB12"), ("12", "12"), ("AB #3", "AB")])
def test_a_name_without_its_last_number(name, short):
    assert stem(name) == short


def test_a_table_without_its_list_of_columns():
    assert geochem.RecognizedDataset(df=ROCKS).uncertainties == {}


def test_means_of_a_long_table_do_not_take_seconds():
    """25 s for a core of 1900 analyses with its columns of text: the page looked frozen."""
    n = 2000
    df = pd.DataFrame({"Zr": range(n), **{f"Note {i}": ["a", "b"] * (n // 2) for i in range(15)}})
    start = time.perf_counter()
    mean, _, members = geochem.average(df, [f"S{i}" for i in range(n)])
    assert time.perf_counter() - start < 3
    assert len(mean) == n and mean["Note 3"].tolist()[:3] == ["a", "b", "a"] and members[5] == [5]


def test_the_text_of_a_mean_is_the_most_frequent():
    df = pd.DataFrame({"Zr": [1, 2, 3, 4, 5], "Rock": ["dacite", "basalt", "basalt", None, None]})
    mean, _, _ = geochem.average(df, ["A", "A", "A", "B", "B"])
    assert mean["Rock"][0] == "basalt" and pd.isna(mean["Rock"][1])
