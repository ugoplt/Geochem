"""Sulfides, ore minerals and white micas under the electron microprobe. The analyses are calculated from formulas."""
import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd
import pytest

from geochem import minerals
from geochem.diagrams import sulfides, white_mica
from geochem.diagrams.fertility import is_mineral
from geochem.minerals import ATOMIC_MASS, mineral_of, mostly_minerals, sulfide_shares, white_mica_places
from test_minerals import OTHERS, hydrated

FORMULAS = {"Pyrite": dict(Fe=1, S=2), "Pyrrhotite": dict(Fe=7, S=8), "Chalcopyrite": dict(Cu=1, Fe=1, S=2), "Bornite": dict(Cu=5, Fe=1, S=4),
            "Cubanite": dict(Cu=1, Fe=2, S=3), "Chalcocite": dict(Cu=2, S=1), "Covellite": dict(Cu=1, S=1), "Sphalerite": dict(Zn=.85, Fe=.15, S=1),
            "Galena": dict(Pb=1, S=1), "Arsenopyrite": dict(Fe=1, As=1, S=1), "Pentlandite": dict(Fe=4.5, Ni=4.5, S=8), "Molybdenite": dict(Mo=1, S=2),
            "Tetrahedrite-tennantite": dict(Cu=10, Zn=1, Fe=1, Sb=3, As=1, S=13)}


def analysis(total=100, **atoms):
    """ppm of the elements of this formula"""
    grams = {e: n * ATOMIC_MASS[e] for e, n in atoms.items()}
    return {e: g / sum(grams.values()) * total * 1e4 for e, g in grams.items()}


SULFIDES = pd.DataFrame([analysis(**f) for f in FORMULAS.values()]).fillna(0)


def test_sulfides_are_recognized_by_their_formula():
    assert mineral_of(SULFIDES).tolist() == list(FORMULAS) and mostly_minerals(SULFIDES) and is_mineral(SULFIDES)
    noisy = SULFIDES * (1 + .01 * np.sin(np.arange(SULFIDES.size)).reshape(SULFIDES.shape))
    assert mineral_of(noisy).tolist() == list(FORMULAS)


def test_an_ore_with_its_gangue_is_no_sulfide():
    ore = pd.DataFrame([{**analysis(60, Fe=1, S=2), "SiO2": 38.}])
    assert mineral_of(ore).isna().all()


def test_copper_iron_and_sulfur_of_each():
    cu, fe, s = sulfide_shares(SULFIDES)
    row = dict(zip(FORMULAS, zip(cu.round(1), fe.round(1), s.round(1))))
    assert row["Chalcopyrite"] == (25, 25, 50) and row["Pyrite"] == (0, 33.3, 66.7) and row["Bornite"] == (50, 10, 40)
    assert all(np.isnan(row[name][0]) for name in ("Galena", "Sphalerite", "Molybdenite", "Arsenopyrite", "Pentlandite"))


def test_figure_of_the_sulfides():
    ax = sulfides(SULFIDES.assign(Mineral=list(FORMULAS)), "Mineral").axes[0]
    assert {"Pyrite", "Chalcopyrite", "Bornite", "Pyrrhotite"} <= {t.get_text().strip() for t in ax.texts}
    with pytest.raises(ValueError, match="[Nn]o analyses of"):
        sulfides(pd.DataFrame({"SiO2": [50., 52], "FeO": [9., 10], "MgO": [7., 8]}))


def test_uraninite_is_no_rock():
    assert is_mineral(pd.DataFrame({"U": [714000.] * 3, "Pb": [11000.] * 3, "SiO2": [1.1] * 3}))
    assert not is_mineral(pd.DataFrame({"Zn": [90000.] * 3, "Pb": [40000.] * 3, "SiO2": [50.] * 3}))


def test_places_of_the_white_micas():
    table = pd.DataFrame([hydrated(95, **f) for _, f in OTHERS.values()])
    si, al, sodium = white_mica_places(table)
    assert np.allclose(si.dropna(), [3.05, 3.4], atol=.06) and np.allclose(al.dropna(), [2.85, 2.2], atol=.06) and np.allclose(sodium.dropna(), [.1, 0], atol=.001)
    fig = white_mica(table)
    line = fig.axes[0].lines[0].get_xydata()
    assert np.allclose(line, [[3, 3], [4, 1]])                     # muscovite, celadonite
    with pytest.raises(ValueError, match="No analyses of muscovite"):
        white_mica(table.iloc[1:2])


def test_calculated_values():
    found = minerals.described(pd.DataFrame([hydrated(95, **OTHERS["phengite"][1])]))
    assert found["Si (white mica)"].iloc[0] == pytest.approx(3.4, abs=.05)
