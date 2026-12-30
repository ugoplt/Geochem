"""Isotope dilution on the page: the spike of the laboratory, the dose to weigh, the contents of a series."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, "web")
from dilution import spike_table, spiked, spiking  # noqa: E402
from geochem import spike  # noqa: E402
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
    assert "Le rapport est corrigé" not in page and "Donne un rapport déjà corrigé du biais de masse et des interférences" in page
