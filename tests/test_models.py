"""Mixing, fractional crystallization and partial melting, drawn on two axes. Values are invented."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams.free import xy
from geochem.formula import FormulaError
from geochem.models import Model, needed_elements

A = pd.Series({"Rb": 10.0, "Sr": 500.0, "SiO2": 50.0, "MgO": 8.0, "FeO": 9.0, "87Sr/86Sr": 0.7030, "La": 5.0, "Yb": 2.0})
B = pd.Series({"Rb": 200.0, "Sr": 100.0, "SiO2": 70.0, "MgO": 1.0, "FeO": 3.0, "87Sr/86Sr": 0.7300, "La": 40.0, "Yb": 2.0})
DF = pd.DataFrame([A, B, (A + B) / 2])


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def at(model, x, y, share):
    xs, ys, shares = model.places(x, y, DF)
    i = int(np.argmin(abs(shares - share)))
    assert shares[i] == pytest.approx(share)
    return xs[i], ys[i]


def test_mixing_is_straight_for_two_contents_and_not_for_a_ratio():
    mixed = Model("mix", A, B)
    assert at(mixed, "Rb", "Sr", 0) == (10, 500) and at(mixed, "Rb", "Sr", 1) == (200, 100)
    assert at(mixed, "Rb", "SiO2", 0.5) == (pytest.approx(105), pytest.approx(60))
    assert at(mixed, "Rb/Sr", "Rb", 0.5)[0] == pytest.approx(105 / 300)


def test_an_isotope_ratio_is_weighted_by_its_element():
    expected = (0.5 * 500 * 0.703 + 0.5 * 100 * 0.73) / 300
    assert at(Model("mix", A, B), "Sr", "87Sr/86Sr", 0.5)[1] == pytest.approx(expected)


def test_an_index_is_that_of_the_mixture():
    x, _ = at(Model("mix", A, B), "Mg#", "Sr", 0.5)
    assert x == pytest.approx(100 * (4.5 / 40.304) / (4.5 / 40.304 + 6 / 71.844), rel=1e-4)


def test_fractional_crystallization_follows_rayleigh():
    """C = C0 F^(D-1); the share is what has crystallized."""
    model = Model("crystals", A, d={"Rb": 0.1, "Sr": 2.0}, until=0.8)
    assert at(model, "Rb", "Sr", 0.5) == (pytest.approx(10 * 0.5 ** -0.9), pytest.approx(500 * 0.5))
    assert model.places("Rb", "Sr", DF)[2].max() == pytest.approx(0.8)
    assert at(model, "Rb/Sr", "87Sr/86Sr", 0.5)[1] == pytest.approx(0.703)            # crystals do not sort the isotopes


def test_partial_melting_in_equilibrium():
    """C = C0 / (D + F (1 - D)); the share is what has melted."""
    model = Model("melt", A, d={"Rb": 0.01, "Sr": 1.0}, until=0.3)
    x, y = at(model, "Rb", "Sr", 0.1)
    assert x == pytest.approx(10 / (0.01 + 0.1 * 0.99)) and y == pytest.approx(500)


def test_the_elements_that_need_a_coefficient():
    assert needed_elements(DF, "Rb/Sr", "La/Yb") == ["Rb", "Sr", "La", "Yb"]
    assert needed_elements(DF, "Mg#", "SiO2") == ["Mg", "Fe", "Si"] and needed_elements(DF, "Sr", "87Sr/86Sr") == ["Sr"]


@pytest.mark.parametrize("model, x, y, what", [
    (Model("mix", A, B.drop("Sr")), "Rb", "87Sr/86Sr", "Sr"),                   # the ratio cannot be weighted
    (Model("mix", A, B.drop("Rb")), "Rb", "SiO2", "Rb"),
    (Model("crystals", A, d={"Rb": 0.1}), "Rb", "Sr", "Sr"),
])
def test_what_is_missing_is_said(model, x, y, what):
    with pytest.raises(FormulaError) as e:
        model.places(x, y, DF)
    assert e.value.what == what and e.value.kind in ("pole", "coefficient")


def test_what_no_model_can_follow():
    df = DF.assign(Age=[10, 20, 30], delta=[1.0, 2.0, 3.0])
    for x in ("Age", "delta"):
        with pytest.raises(FormulaError) as e:
            Model("mix", df.iloc[0], df.iloc[1]).places(x, "Rb", df)
        assert e.value.kind == "unmixed"


def test_the_curve_on_the_figure():
    fig = xy(DF, x="Rb", y="Sr", model=Model("mix", A, B, names=("Basalt", "Granite")))
    ax = fig.axes[0]
    curve = next(line for line in ax.lines if len(line.get_xdata()) > 50)
    assert curve.get_gid() == "reference" and tuple(curve.get_xydata()[0]) == (10, 500)
    marks = next(line for line in ax.lines if line.get_marker() not in ("None", None, ""))
    assert len(marks.get_xdata()) == 11
    words = [t.get_text() for t in ax.texts]
    assert any("Basalt" in w and "Granite" in w for w in words) and "20 %" in words and "80 %" in words


def test_the_curve_with_log_axes_and_a_fit():
    fig = xy(DF, x="Rb", y="Sr", log_x=True, log_y=True, fit="all", model=Model("crystals", A, d={"Rb": 0.1, "Sr": 2}, until=0.9))
    fig.canvas.draw()
    text = next(t.get_text() for t in fig.axes[0].texts if "crystallization" in t.get_text())
    assert "R²" in text and "D(Rb) = 0.1" in text
