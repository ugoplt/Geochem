"""Axes typed by hand: elements, sums, ratios. Every sample here is invented."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import density_scatter, ternary, xy
from geochem.diagrams.free import default_axes
from geochem.diagrams.sediments import alteration_indices, cia
from geochem.diagrams.normalization import CHONDRITE_MCDONOUGH1995 as CHONDRITE
from geochem.formula import Formula, FormulaError, read

ROCKS = pd.DataFrame({
    "Sample": list("abcd"), "Kind": ["x", "x", "y", "y"], "SiO2": [50., 60, 70, 75], "TiO2": [1., 0.8, 0.5, 0.2],
    "Al2O3": [15., 16, 14, 13], "FeO": [10., 6, 3, 1], "MgO": [8., 4, 1, 0.5], "CaO": [10., 6, 2, 1],
    "Na2O": [2., 3, 4, 4], "K2O": [0.5, 2, 4, 5], "La": [5., 20, 40, 30], "Yb": [3., 2, 2, 0.], "Y": [30., 20, 20, 10],
    "Nb": [3., 10, 15, 20], "87Sr/86Sr": [0.703, 0.705, 0.71, 0.72], "Mica (%)": ["1", "2,5", "4", "n.d."]})


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def of(text, df=ROCKS):
    return list(read(text, df).values)


@pytest.mark.parametrize("text, expected", [
    ("SiO2", ROCKS["SiO2"]),
    ("Na2O + K2O", ROCKS["Na2O"] + ROCKS["K2O"]),
    ("Na2O+K2O-CaO", ROCKS["Na2O"] + ROCKS["K2O"] - ROCKS["CaO"]),
    ("Na2O - (K2O - CaO)", ROCKS["Na2O"] - ROCKS["K2O"] + ROCKS["CaO"]),
    ("Y+Nb", ROCKS["Y"] + ROCKS["Nb"]),
    ("Nb/2*3", ROCKS["Nb"] * 1.5),
    ("2.5*Nb", ROCKS["Nb"] * 2.5), ("3Y", ROCKS["Y"] * 3), ("2,5 × Nb", ROCKS["Nb"] * 2.5),
    ("SiO₂", ROCKS["SiO2"]), ("sio2", ROCKS["SiO2"]),
    ("87Sr/86Sr", ROCKS["87Sr/86Sr"]),
    ("Mica (%)", [1, 2.5, 4, np.nan]),
    ("CIA", cia(ROCKS)), ("AI", alteration_indices(ROCKS)[0]), ("CCPI", alteration_indices(ROCKS)[1]),
    ("log(La)", np.log10(ROCKS["La"])),
    ("-La", -ROCKS["La"]),
    ("LaN", ROCKS["La"] / CHONDRITE["La"]), ("La_N", ROCKS["La"] / CHONDRITE["La"]),
    ("Ti", ROCKS["TiO2"] * 1e4 * 47.867 / 79.865),
    ("K/Ti", ROCKS["K2O"] * 2 * 39.098 / 94.195 / (ROCKS["TiO2"] * 47.867 / 79.865)),
    ("FeOT", ROCKS["FeO"]), ("Fe2O3T", ROCKS["FeO"] / 0.8998),
    ("Mg#", 100 * (ROCKS["MgO"] / 40.304) / (ROCKS["MgO"] / 40.304 + ROCKS["FeO"] / 71.844)),
])
def test_what_is_typed_is_computed(text, expected):
    assert of(text) == pytest.approx(list(expected), nan_ok=True, rel=1e-4)


def test_a_normalized_ratio_and_a_zero_below():
    values = of("(La/Yb)N")
    assert values[0] == pytest.approx(5 / 3 * CHONDRITE["Yb"] / CHONDRITE["La"]) and np.isnan(values[3])


def test_an_index_that_cannot_be_computed_is_missing():
    with pytest.raises(FormulaError, match="no CIA"):
        read("CIA", ROCKS.assign(Al2O3=np.nan))


def test_an_oxide_from_its_element():
    df = pd.DataFrame({"Ti": [5993.5], "La": [1.]})
    assert of("TiO2", df) == pytest.approx([1.0], rel=1e-3)


@pytest.mark.parametrize("text, label, unit", [
    ("SiO2", "SiO$_2$ (wt%)", "wt%"), ("La", "La (ppm)", "ppm"), ("Na2O+K2O", "Na$_2$O + K$_2$O (wt%)", "wt%"),
    ("La/Yb", "La/Yb", ""), ("(La/Yb)N", "(La/Yb)$_N$", ""), ("LaN", "La$_N$", ""), ("87Sr/86Sr", "$^{87}$Sr/$^{86}$Sr", ""),
    ("Nb/2", "Nb/2 (ppm)", "ppm"), ("Y+2Nb", "Y + 2Nb (ppm)", "ppm"), ("Mg#", "Mg#", ""), ("FeOT/MgO", "FeO$_T$/MgO", ""), ("La/TiO2", "La/TiO$_2$ (ppm/wt%)", "ppm/wt%"),
    ("log(La)", "log(La)", ""), ("Mica (%)", "Mica (%)", None),
])
def test_the_axis_is_named_as_in_print(text, label, unit):
    found = read(text, ROCKS)
    assert (found.label, found.unit) == (label, unit)


def test_waters_are_in_mg_per_liter():
    water = pd.DataFrame({"Ca": [10.], "Cl": [5.]})
    water.attrs["water"] = True
    assert read("Ca", water).label == "Ca (mg/L)"


@pytest.mark.parametrize("text, said", [
    ("", "empty"), ("Zz", "Zz"), ("La/", "end"), ("(La", "\\)"), ("La Yb", "Yb"), ("La//Yb", "/"), ("207Pb/206Pb", "207"),
    ("SiO2 + La", "wt% .* ppm"), ("SiO2N", "SiO2"), ("Sample", "Sample"), ("La)", "\\)"), ("3", "column"), ("__import__('os')", "_"),
    ("La" + "+La" * 200, "long"),
])
def test_what_cannot_be_read_is_explained(text, said):
    with pytest.raises(ValueError, match=said):
        read(text, ROCKS)


def dots(ax):
    return np.vstack([np.ma.filled(c.get_offsets(), np.nan) for c in ax.collections if c.get_gid() != "reference"])


def test_two_axes():
    ax = xy(ROCKS, "Kind", x="SiO2", y="Na2O+K2O", log_x=True).axes[0]
    assert dots(ax) == pytest.approx(np.column_stack([ROCKS["SiO2"], ROCKS["Na2O"] + ROCKS["K2O"]]))
    assert ax.get_xscale() == "log" and ax.get_yscale() == "linear"
    assert ax.get_ylabel() == "Na$_2$O + K$_2$O (wt%)" and [t.get_text() for t in ax.get_legend().get_texts()] == ["x", "y"]


def test_axes_are_chosen_when_none_is_typed():
    ax = xy(ROCKS).axes[0]
    assert ax.get_xlabel() == "SiO$_2$ (wt%)" and ax.get_ylabel() != ax.get_xlabel()
    with pytest.raises(ValueError):
        xy(ROCKS[["Sample", "SiO2"]])


def test_a_point_that_cannot_be_on_a_log_axis_is_left_out_not_moved():
    ax = xy(ROCKS, x="SiO2", y="Yb", log_y=True).axes[0]
    assert np.isnan(dots(ax)[3]).any() and len(dots(ax)) == 4


def test_lines_through_the_points():
    df = pd.DataFrame({"Kind": list("aaabbb"), "Zr": [1., 2, 3, 1, 2, 3], "Hf": [3., 5, 7, 1, 2, 3.]})
    ax = xy(df, "Kind", x="Zr", y="Hf", fit="group").axes[0]
    lines = {line.get_gid(): np.ptp(line.get_ydata()) / np.ptp(line.get_xdata()) for line in ax.lines}
    assert lines == {"group:a": pytest.approx(2), "group:b": pytest.approx(1)}
    said = " ".join(t.get_text() for t in ax.texts)
    assert "y = 2x + 1" in said and "R² = 1" in said and "n = 3" in said
    one = xy(df, "Kind", x="Zr", y="Hf", fit="all").axes[0]
    assert len(one.lines) == 1 and one.lines[0].get_gid() == "reference"
    power = xy(pd.DataFrame({"Zr": [1., 10, 100], "Hf": [2., 200, 20000]}), x="Zr", y="Hf", log_x=True, log_y=True, fit="all").axes[0]
    assert "y = 2x$^{2}$" in power.texts[0].get_text()


def test_the_equations_stay_clear_of_the_points():
    df = pd.DataFrame({"Kind": list("abcdef") * 4, "Zr": np.linspace(1, 30, 24), "Hf": np.linspace(30, 1, 24)})
    for log in (False, True):
        fig = xy(df, "Kind", x="Zr", y="Hf", log_x=log, log_y=log, fit="group")
        fig.draw_without_rendering()
        ax = fig.axes[0]
        text = ax.texts[0].get_window_extent()
        assert not any(text.contains(*place) for place in ax.transData.transform(dots(ax)))


def test_the_first_axes_stay_among_the_oxides():
    assert default_axes(ROCKS)[0] == "SiO2" and default_axes(ROCKS)[1] in {"TiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O", "FeO"}


def test_the_density_of_a_ratio():
    ax = density_scatter(ROCKS, x="SiO2", y="Na2O+K2O").axes[0]
    assert (ax.get_xlabel(), ax.get_ylabel()) == ("SiO$_2$ (wt%)", "Na$_2$O + K$_2$O (wt%)")


def test_a_triangle():
    fig = ternary(ROCKS, "Kind", top="FeOT", left="Na2O+K2O", right="MgO")
    ax = fig.axes[0]
    total = 10 + 2.5 + 8
    assert dots(ax)[0] == pytest.approx(((8 + 5) / total, np.sqrt(3) / 2 * 10 / total))
    assert {"FeO$_T$", "Na$_2$O + K$_2$O", "MgO"} <= {t.get_text() for t in ax.texts}


def test_a_triangle_wants_one_unit_and_no_negative_share():
    with pytest.raises(ValueError, match="ppm and wt%"):
        ternary(ROCKS, top="La", left="Yb", right="SiO2")
    assert np.isnan(dots(ternary(ROCKS, top="CaO-8", left="Na2O", right="K2O").axes[0])[2]).all()


def test_a_formula_says_what_it_takes():
    assert Formula("(La/Yb)N + 87Sr/86Sr", ROCKS).names == ["La", "Yb", "87Sr/86Sr"]
