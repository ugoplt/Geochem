"""Isotope dilution on the page: the spike of the laboratory, the dose to weigh, the contents of a series."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, "web")
from dilution import QUARTETS, calibrated, double_table, doubled, doubling, pairs, spike_table, spiked, spiking  # noqa: E402
from geochem import doublespike, spike  # noqa: E402
from studio import Studio  # noqa: E402

SM = {"element": "Sm", "tracer": 149, "reference": 147, "content": 1.0, "unit": "element", "tracer_share": 97.0, "reference_share": 0.3, "ratio": None, "error": 0.2, "blank": 0,
      "ppm": 4.2, "sample": 0.1, "rows": []}
OWN = spike.Spike("Sm", 149, 147, 1.0, 97.0, 0.3)
RATIO = float(spike.ratio_of(OWN, 4.2, 0.1, 0.35))


def test_what_the_form_offers():
    found = spiking()
    assert found["elements"]["Sm"]["usual"] == [149, 147] and [147, 14.99] in found["elements"]["Sm"]["isotopes"]
    assert [236, 0] in found["elements"]["U"]["isotopes"] and "columns" not in found


def test_the_plan_and_the_contents():
    found = spiked({**SM, "rows": [["A", 0.1, 0.35, RATIO, 0.05], ["B", 0.1, 0.35, 0.9, None], ["C", None, 0.35, 5, None]]})
    assert found["plan"]["dose"] == pytest.approx(float(spike.dose(OWN, 4.2, 0.1))) and len(found["plan"]["table"]) == 7
    assert found["head"][:2] == ["Nom", "Teneur (ppm)"]
    assert found["rows"][0][:2] == ["A", "4,2"] and found["rows"][0][3] == ""
    assert found["rows"][1][1] == "" and "mélange" in found["rows"][1][3] and "manque" in found["rows"][2][3]
    assert found["file"].startswith("\ufeff") and "4,2" in found["file"]


def test_small_contents_are_in_ppb():
    os = spike.Spike("Os", 190, 192, 0.01, 97.0, 1.0)
    ratio = float(spike.ratio_of(os, 0.003, 1.0, 0.1))
    found = spiked({**SM, "element": "Os", "tracer": 190, "reference": 192, "content": 0.01, "tracer_share": 97.0, "reference_share": 1.0, "rows": [["A", 1.0, 0.1, ratio, None]]})
    assert found["head"][1] == "Teneur (ppb)" and found["rows"][0][1] == "3"


def test_without_a_content_there_is_only_the_table_and_the_reverse():
    assert spiked({**SM, "ppm": None})["plan"] is None
    assert spiked(SM)["rows"] == []


@pytest.mark.parametrize("change, said", [({"content": None}, "teneur du spike"), ({"tracer_share": None}, "composition du spike"), ({"tracer": 147}, "deux isotopes différents"), ({"tracer_share": 5.0, "reference_share": 60.0}, "plus riche"),
                                          ({"tracer_share": 80.0, "reference_share": 30.0}, "100 %"), ({"ratio": -1.0}, "positif")])
def test_what_is_missing_is_said(change, said):
    with pytest.raises(ValueError, match=said):
        spiked({**SM, **change})


def test_the_columns_of_the_table_fill_the_form():
    table = pd.DataFrame({"Sample": ["A", "B"], "Sample weight (mg)": [100.0, 50.2], "Spike weight (g)": [0.35, 0.2], "149Sm/147Sm": [RATIO, 2.0], "2SE": [0.002, 0.001]})
    found = spike_table(table)
    assert found["pair"] == ["Sm", 149, 147]
    assert found["rows"][0] == ["A", 0.1, 0.35, pytest.approx(RATIO, rel=1e-5), pytest.approx(0.2 / RATIO, rel=1e-3)]
    assert found["columns"] == ["Sample weight (mg)", "Spike weight (g)", "149Sm/147Sm"]
    assert spike_table(table.drop(columns="Spike weight (g)")) is None
    turned = spike_table(table.rename(columns={"149Sm/147Sm": "147Sm/149Sm"}).assign(**{"147Sm/149Sm": [1 / RATIO, 0.5]}))
    assert turned["pair"] == ["Sm", 149, 147] and turned["rows"][1][3] == pytest.approx(2)


def test_the_table_of_a_laboratory_opens_with_it():
    text = "Échantillon;Masse échantillon (mg);Masse spike (mg);206Pb/205Pb;2SE %\nA;1,02;5,3;0,85;0,05\nB;2,4;5,1;1,9;0,04\n"
    studio = Studio.read_together([("tims.csv", text.encode())])
    assert "spike" in studio.describe()["analyses"]
    found = spiking(studio.dataset.df)
    assert found["columns"]["pair"] == ["Pb", 205, 206] and found["columns"]["rows"][1][:3] == ["B", pytest.approx(0.0024), pytest.approx(0.0051)]


def test_every_table_but_waters_has_it():
    rocks = Studio.example("grand_canyon")
    assert rocks.describe()["analyses"][-1] == "spike"
    assert "spike" not in Studio.example("yucatan").describe()["analyses"]


def test_the_form_says_that_the_ratio_must_already_be_corrected():
    page = (Path(__file__).parent.parent / "web" / "site.js").read_text(encoding="utf-8")
    assert "Le rapport est corrigé" not in page and "Donne un rapport déjà corrigé des interférences. Sans standard ci-dessous, il doit aussi être corrigé du biais de masse" in page


def test_a_standard_corrects_the_mass_bias_of_every_row():
    nature = spike.natural_ratio(OWN)
    biased = spiked({**SM, "standard_measured": nature * 1.03, "rows": [["A", 0.1, 0.35, RATIO * 1.03, 0.05]]})
    assert biased["rows"][0][1] == "4,2" and spiked({**SM, "rows": [["A", 0.1, 0.35, RATIO * 1.03, 0.05]]})["rows"][0][1] != "4,2"
    with pytest.raises(ValueError, match="vrai rapport"):
        spiked({**SM, "element": "Pb", "tracer": 205, "reference": 206, "tracer_share": 99.0, "reference_share": 0.01, "standard_measured": 1.0})


def test_the_spike_is_calibrated_on_the_page():
    rows = [["m1", 0.1, 0.35, RATIO, 0.05], ["m2", 0.1, 0.5, float(spike.ratio_of(OWN, 4.2, 0.1, 0.5)), 0.05], ["m3", None, 0.5, 2, None]]
    found = calibrated({**SM, "content": None, "known": 4.2, "known_rows": rows})
    assert found["content"] == pytest.approx(1.0, rel=1e-4) and found["count"] == 2 and "manque" in found["rows"][2][3]
    with pytest.raises(ValueError, match="solution connue"):
        calibrated({**SM, "known": None})


FE = {"element": "Fe", "isotopes": [56, 54, 57, 58], "shares": [2.5, 0.5, 52.0, 45.0], "standard": "irmm", "content": None, "rows": []}


def mixture(per_amu, bias=1.8, p=0.45):
    import numpy as np
    logs, spiked_, nature = doublespike._system(doublespike.DoubleSpike("Fe", tuple(FE["isotopes"]), tuple(FE["shares"])))
    mixed, _ = doublespike._mixture(logs, spiked_, nature, p, per_amu, bias)
    return [float(v) for v in np.round(mixed[1:] / mixed[0], 12)]


def test_the_double_spike_gives_delta_against_the_standard():
    rows = [["IRMM-014 a", *mixture(0.01)], ["BIR-1", *mixture(0.03, 2.0, 0.5)], ["IRMM-014 b", *mixture(0.01, 1.5)], ["IRMM-014 c", *mixture(0.011)], ["X", 1, None, 2], ["Y", 1e5, 1e-5, 3], ["Z", *mixture(0.01, 1.8, 0.02)]]
    found = doubled({**FE, "rows": rows})
    assert found["head"][1] == "δ⁵⁶Fe (‰)" and found["standards"]["count"] == 3 and found["standards"]["spread"] > 0
    expected = doublespike.delta(0.03 - 0.031 / 3, "Fe")
    assert float(found["rows"][1][1].replace(",", ".")) == pytest.approx(expected, abs=6e-4) and found["rows"][1][3] == "50"
    assert "manque" in found["rows"][4][2] and "mélange" in found["rows"][5][2] and "Peu de spike" in found["rows"][6][2]
    alone = doubled({**FE, "standard": "", "rows": rows[:2]})
    assert alone["standards"]["count"] == 0 and float(alone["rows"][0][1].replace(",", ".")) == pytest.approx(doublespike.delta(0.01, "Fe"), abs=6e-4)
    weighed = doubled({**FE, "content": 1.0, "rows": [["A", *mixture(0.0), 0.1, 1.0]]})
    assert weighed["head"][-1] == "Teneur (ppm)" and float(weighed["rows"][0][-1].replace(",", ".")) == pytest.approx(11.96, abs=0.3)


@pytest.mark.parametrize("change, said", [({"isotopes": [56, 56, 57, 58]}, "quatre isotopes"), ({"shares": [1, None, 2, 3]}, "composition"), ({"shares": [50, 50, 50, 50]}, "100 %"),
                                          ({"shares": [91.754, 5.845, 2.119, 0.282]}, "nature")])
def test_what_is_missing_of_a_double_spike_is_said(change, said):
    with pytest.raises(ValueError, match=said):
        doubled({**FE, **change})


def test_every_element_has_four_isotopes_and_its_pairs():
    assert set(QUARTETS) == set(doublespike.DELTAS) == set(doubling()["elements"])
    for element, (four, two) in QUARTETS.items():
        assert set(two) < set(four) <= set(spike.ELEMENTS[element]) and len(set(four)) == 4
        shares = [47.0 if k in two else 3.0 for k in four]
        assert doubled({**FE, "element": element, "isotopes": list(four), "shares": shares})["plan"]["error"] < 1
    assert pairs("Fe")[0][0] == "56-58"


def test_three_ratios_to_the_same_isotope_fill_the_double_spike():
    a = mixture(0.02)
    table = pd.DataFrame({"Sample": ["A", "B"], "54Fe/56Fe": [a[0]] * 2, "57Fe/56Fe": [a[1]] * 2, "57Fe/56Fe 2SE": [1e-5] * 2, "58Fe/56Fe": [a[2]] * 2, "Sample mass (mg)": [100, 50]})
    found = double_table(table)
    assert found["element"] == "Fe" and found["isotopes"] == [56, 54, 57, 58] and found["rows"][0] == ["A", *(pytest.approx(v, rel=1e-8) for v in a), 0.1, None]
    assert spiking(table)["double"] and not spiking(table.drop(columns="58Fe/56Fe"))["double"] and not spiking()["double"]
    assert doubling(table)["columns"] == found and double_table(table.drop(columns="58Fe/56Fe")) is None
