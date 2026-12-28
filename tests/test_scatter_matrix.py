"""Pairs of elements under the diagonal, how they follow each other above it. Values are invented."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams.stats import scatter_matrix

DF = pd.DataFrame({"Zr": [100., 150, 200, 260, 300], "Hf": [2.6, 3.7, 5.2, 6.4, 7.6], "Cu": [1., 30, 5, 900, 20], "Nb": [9., 7, 6, np.nan, 2],
                   "Type": ["a", "a", "b", "b", "b"]})


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def panels(**kw):
    fig = scatter_matrix(DF, elements=["Zr", "Hf", "Cu", "Nb"], **kw)
    return fig, np.array(fig.axes[:16]).reshape(4, 4)


def test_the_points_are_under_the_diagonal_and_the_coefficients_above():
    fig, axes = panels(group_col="Type")
    for i in range(4):
        for j in range(4):
            assert bool(axes[i, j].collections) == (j < i) and bool(axes[i, j].texts) == (j > i)


def test_the_coefficient_is_that_of_the_axes():
    """An element over several orders of magnitude has log axes: r is that of the logarithms."""
    fig, axes = panels()
    expected = np.corrcoef(DF["Zr"], DF["Hf"])[0, 1]
    assert f"{expected:.2f}" in axes[0, 1].texts[0].get_text()
    logs = np.corrcoef(DF["Zr"], np.log10(DF["Cu"]))[0, 1]
    said = " ".join(t.get_text() for t in axes[0, 2].texts)
    assert f"{logs:.2f}" in said and "log" in said


def test_the_pairs_that_count_are_said_when_some_are_missing():
    fig, axes = panels()
    assert "n = 4" in " ".join(t.get_text() for t in axes[0, 3].texts) and "n = 5" in " ".join(t.get_text() for t in axes[0, 1].texts)


def test_no_coefficient_with_two_analyses():
    fig = scatter_matrix(DF.head(2), elements=["Zr", "Hf"])
    assert "–" in fig.axes[1].texts[0].get_text()
