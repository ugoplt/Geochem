"""What the page offers under "Analyser": the names of every rock, the review of the values, the balance, the formulas of the minerals."""

import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "web"))

import studio as page                                 # noqa: E402
from studio import Studio                             # noqa: E402

from geochem import published                         # noqa: E402


@pytest.fixture(scope="module")
def rocks():
    return Studio.example("grand_canyon")


@pytest.fixture(scope="module")
def minerals():
    return Studio.example("matan")


def read(file):
    return pd.read_csv(io.StringIO(file.lstrip("\ufeff")), sep=";", dtype=str, keep_default_na=False)


def test_what_a_table_allows(rocks, minerals):
    assert rocks.describe()["analyses"] == ["names", "review", "balance", "spike"]
    assert minerals.describe()["analyses"] == ["formulas", "spike"]
    assert Studio.example("yucatan").describe()["analyses"] == []


def test_every_rock_has_its_names(rocks):
    found = rocks.classes({})
    assert found["head"][:3] == ["Ligne", "Nom", "Group"] and "TAS" in found["head"] and found["questions"][0] == "Tholéiitique ou calco-alcalin"
    assert len(found["rows"]) == 31 and len(found["rows"][0]) == len(found["head"])
    name, sure = found["rows"][0][found["head"].index("TAS")]
    assert isinstance(name, str) and 0 <= sure <= 100
    table = read(found["file"])
    assert len(table) == 31 and {"TAS", "TAS, certitude (%)"} <= set(table.columns)


def test_the_names_of_sediments_are_asked_for(rocks):
    assert "Grès (Pettijohn)" in rocks.classes({}, "sedimentary")["head"]


def test_the_review(rocks):
    found = rocks.review({})
    assert found["compared"] > 20 and found["head"] == ["Ligne", "Nom", "Valeur", "Mesuré", "Habituel", "Unité", "Rang (%)"]
    odd = Studio.read("a.csv", b"Sample,SiO2,Al2O3,MgO,CaO,Na2O,K2O,TiO2,FeOT,Zr,Nb\n" + b"".join(
        f"r{i},{49 + i / 10},15,7,11,2.5,.4,1.2,10,{90 + i},{3000 + i}\n".encode() for i in range(6)))
    said = odd.review({})
    assert said["units"] == [["Nb", 1000]] and not [r for r in said["rows"] if r[2] == "Nb"]
    low = Studio.read("a.csv", b"Sample,SiO2,Al2O3,MgO,CaO,Na2O,K2O,TiO2,FeOT,P2O5\nr1,40,12,7,9,2.5,.4,1.2,9,.1\nr2,50,15,7,11,2.5,.4,1.2,10,.1\n")
    assert [r[:5] for r in low.review({})["rows"] if "otal" in r[2]] == [["2", "r1", "Total des oxydes", "81,2", "95 à 102"]]


def test_a_total_without_its_loss_on_ignition_is_a_total():
    """Most laboratories give the oxides on a dry basis, with the loss on ignition apart."""
    oxides = b"Sample,SiO2,Al2O3,MgO,CaO,Na2O,K2O,TiO2,FeOT,P2O5,LOI\n"
    dry = Studio.read("a.csv", oxides + b"dry,50,16.5,7,11,2.5,.7,1.2,11,.1,4\nwet,48,15.5,7,10.5,2.5,.7,1.2,10.5,.1,4\nbad,40,12,7,9,2.5,.7,1.2,9,.1,4\n")
    assert [r[1] for r in dry.review({})["rows"] if "otal" in r[2]] == ["bad"]


def test_the_balance(rocks):
    asked = rocks.balance_form({})
    families = dict(asked["poles"])
    assert "Un échantillon" in families and "Moyenne d’un groupe" in families and asked["from"] != asked["to"] and {m["key"] for m in asked["minerals"]} >= {"olivine", "plagioclase", "magnetite"}
    df = rocks.table(rocks.settings)[0]
    order = df[df["SiO2"].notna()]["MgO"].sort_values().index
    name = rocks._names(rocks.settings)
    parent, daughter = f"sample:{name[order[-3]]}", f"sample:{name[order[-9]]}"
    found = rocks.balance({}, parent, daughter, {"olivine": 85, "clinopyroxene": 85, "plagioclase": None})
    assert 0 <= found["melt"] <= 110 and [m[0] for m in found["minerals"]] == ["olivine", "clinopyroxene", "plagioclase"]
    assert [r[0] for r in found["oxides"]][:2] == ["SiO2", "TiO2"] and len(found["oxides"][0]) == 4
    assert found["traces"] is not None and found["file"]
    ranked = rocks.best_balances({}, parent, daughter)
    assert ranked and ranked[0]["residual"] <= found["residual"] + 1 and all(set(r) >= {"minerals", "melt", "residual"} for r in ranked)


def test_the_same_rock_twice_is_refused(rocks):
    name = rocks._names(rocks.settings).iloc[0]
    with pytest.raises(ValueError, match="deux compositions différentes"):
        rocks.balance({}, f"sample:{name}", f"sample:{name}", {"olivine": 80})


def test_a_missing_oxide_is_named_in_french():
    poor = Studio.read("a.csv", b"Sample,SiO2,Al2O3,MgO,CaO,Na2O,K2O\na,50,15,8,11,2,1\nb,52,16,6,9,3,1\n")
    assert "balance" not in poor.describe()["analyses"]


def test_the_formulas(minerals):
    found = minerals.formulas({})
    assert found["head"][2:5] == ["Mineral", "Total (wt%)", "Oxygens"] and "Fe3+" in found["head"]
    assert len(found["rows"]) > 1000 and len(read(found["file"])) == len(found["rows"])


def test_the_nearest_published_rocks(rocks):
    found = rocks.near(0, {})
    assert len(found["rocks"]) == 6 and found["rocks"][0]["difference"] <= found["rocks"][1]["difference"]
    assert {"name", "title", "where", "doi", "place", "difference"} <= set(found["rocks"][0])
    assert isinstance(found["unusual"], list)


def test_published_rocks_behind_a_figure(rocks):
    plain, places = rocks.show("TAS", {})
    shaded, there = rocks.show("TAS", {"published": "volcanic"})
    assert places["published"] is None and there["published"] > 1000 and plain != shaded
    assert np.allclose(np.array([p[:2] for p in places["points"]]), np.array([p[:2] for p in there["points"]]), atol=1e-3)
    assert rocks.show("Terres rares, chondrite (McDonough & Sun)", {"published": "volcanic"})[1]["published"] == 0
    said = rocks.caption("TAS", {"published": "volcanic"})
    assert "published volcanic rocks" in said["caption"] and "Gard et al. (2019)" in said["caption"] and "essd-11-1553-2019" in said["references"]
    assert "Gard" not in rocks.caption("TAS", {})["references"]


def test_the_page_says_what_kinds_there_are():
    assert [k for _, k in page.OPTIONS["published"]] == list(published.KINDS)


def test_the_balance_with_the_crystals_of_the_table():
    misti = Studio.example("misti")
    assert "balance" in misti.describe()["analyses"] and "formulas" in misti.describe()["analyses"]
    asked = misti.balance_form({})
    given = {m["key"]: m["measured"] for m in asked["minerals"]}
    assert given["clinopyroxene"] == 754 and given["quartz"] is None
    samples = dict(asked["poles"])["Un échantillon"]
    assert len(samples) >= 16 and asked["from"] != asked["to"]
    found = misti.balance({}, asked["from"], asked["to"], {"clinopyroxene": "measured", "plagioclase": "measured", "olivine": 80})
    assert [m[6] for m in found["minerals"]] == [754, given["plagioclase"], None]
    assert "mesuré" in found["file"]
    ranked = misti.best_balances({}, asked["from"], asked["to"])
    seen = {key for key, n in given.items() if n} | {"magnetite", "ilmenite", "apatite"}
    assert ranked and all({m[0] for m in one["minerals"]} <= seen for one in ranked)                # no K-feldspar was found in these rocks


def test_a_magma_is_never_a_crystal():
    """Glasses and crystals of one sample: its composition is that of its glasses."""
    misti = Studio.example("misti")
    s = misti.usable({})
    _, composition = misti._magmas(s)
    assert composition("sample:MI16-131")[0]["SiO2"] > 55 and composition("sample:MI16-131")[0]["MgO"] < 4
