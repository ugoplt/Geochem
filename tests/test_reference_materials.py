"""Reference materials: who is recognized, the values, the comparison with the measurements."""
import numpy as np
import pandas as pd
import pytest

import matplotlib.pyplot as plt

from geochem.aliases import ALIASES
from geochem.diagrams import measured_vs_recommended
from geochem.reference_materials import MATERIALS, accuracy_table, find_material, materials_of, shared_elements


@pytest.mark.parametrize("written, key", {
    "NIST612_5": "NIST612", "NIST 612": "NIST612", "NIST SRM 612": "NIST612", "SRM612 - 3": "NIST612",
    "NIST612 (GeoRem)": "NIST612", "nist-610": "NIST610", "NIST614": "NIST614", "NIST 616_2": "NIST616",
    "BHVO-2G": "BHVO-2G", "BHVO2G_1": "BHVO-2G", "USGS BCR-2G": "BCR-2G", "BIR1G": "BIR-1G",
    "GSD-1G - 4": "GSD-1G", "GSE1G": "GSE-1G", "ATHO-G": "ATHO-G", "StHs6/80-G": "StHs6/80-G",
    "StHs680-G": "StHs6/80-G", "KL2-G_3": "KL2-G", "GOR128-G": "GOR128-G", "BM90/21-G": "BM90/21-G",
    "GJ-1": "GJ-1", "GJ1_10": "GJ-1", "GJ-1 - 5": "GJ-1", "MKED1": "MKED1", "MKED-1_2": "MKED1",
    "BLR-1": "BLR-1", "R632_04": "R632",
    "Durango": "Durango", "DUR_286": "Durango", "Dur1": "Durango", "Apatite Durango 3": "Durango",
    "Durango apatite": "Durango", "MAD-UCSB_4": "Madagascar", "MAD 12": "Madagascar",
    "Madagascar apatite": "Madagascar", "McClure_11": "McClure", "McClure Mountain": "McClure",
    "OD306-2": "OD306", "CTA-AC-1": "CTA-AC-1", "91500": "91500", "Z91500_3": "91500", "zircon 91500": "91500",
    "BHVO-2": "BHVO-2", "BHVO2_3": "BHVO-2", "USGS BHVO-2 (n=5)": "BHVO-2", "BCR-2": "BCR-2", "AGV-2": "AGV-2", "GSP2": "GSP-2",
    "BIR-1a": "BIR-1", "W-2a": "W-2", "DNC-1": "DNC-1", "NIST 2710": "SRM2710", "SRM 2711": "SRM2711", "NIST SRM-2709": "SRM2709",
    "NBS 2704": "SRM2704", "TILL-4": "TILL-4",
    "Plešovice": "Plesovice", "PLES_7": "Plesovice", "Plesovice-2": "Plesovice",
}.items())
def test_a_material_is_recognized_however_it_is_written(written, key):
    assert find_material(written) == key


@pytest.mark.parametrize("written", [
    "GSD-1", "NIST 2710a", "SRM 2711a", "2710", "BHVO-22", "BCR-20", "GJ10", "GJ-12", "R6321", "KL2", "DURBACH 1", "Dura-3", "Madagascar",
    "612", "sample 91500a", "", None, np.nan, 12.5,
])
def test_a_rock_is_not_taken_for_a_material(written):
    assert find_material(written) is None


def test_every_material_has_values_and_a_source():
    for key, m in MATERIALS.items():
        assert find_material(m.name) == key, key
        assert m.kind and all(name and doi.startswith("10.") for name, doi in m.sources.items()), key
        assert len(m.values) >= 3, key
        assert set(m.values) <= set(ALIASES), key
        assert all(0 < v < 1e6 for v in m.values.values()), key


@pytest.mark.parametrize("key, values", {
    "NIST612": {"La": 36.0, "Ce": 38.4, "Sr": 78.4, "Th": 37.79, "U": 37.38, "SiO2": 72.1},
    "NIST610": {"La": 440, "Rb": 425.7, "U": 461.5},
    "BHVO-2G": {"La": 15.2, "Sr": 396, "Yb": 2.01},
    "BCR-2G": {"La": 24.7, "Th": 5.9, "U": 1.69},
    "GSD-1G": {"La": 39.1, "Yb": 50.9},
}.items())
def test_the_glasses_have_the_georem_values(key, values):
    found = MATERIALS[key].values
    assert {e: found[e] for e in values} == pytest.approx(values)


@pytest.mark.parametrize("key", MATERIALS)
def test_oxides_and_elements_of_a_material_agree(key):
    """Ti in ppm and TiO2 in wt% are typed apart: a slip in one shows here."""
    share = {"SiO2": ("Si", 0.4674), "TiO2": ("Ti", 0.5993), "Al2O3": ("Al", 0.5293), "MgO": ("Mg", 0.6030),
             "CaO": ("Ca", 0.7147), "Na2O": ("Na", 0.7419), "K2O": ("K", 0.8301), "P2O5": ("P", 0.4364)}
    values = MATERIALS[key].values
    for oxide, (element, part) in share.items():
        if oxide in values and element in values:
            assert values[element] == pytest.approx(values[oxide] * part * 1e4, rel=0.12), oxide


def test_natural_minerals_come_with_their_published_range():
    """One crystal of Durango is not another: the mean of the studies alone would mislead."""
    durango = MATERIALS["Durango"]
    assert len(durango.sources) == 4
    assert durango.values["Sr"] == pytest.approx(515, rel=0.01) and durango.values["La"] == pytest.approx(3800, rel=0.01)
    assert durango.spread["La"][0] < 3000 and durango.spread["La"][1] > 5000
    for key, m in MATERIALS.items():
        for element, (low, high) in m.spread.items():
            assert low <= m.values[element] <= high, (key, element)


def test_values_a_study_was_calibrated_on_are_not_counted_as_its_own():
    """Apen (2022) sets U and Th on 91500 and on Madagascar: only the other sources count there."""
    assert MATERIALS["91500"].values["U"] == 80 and "U" not in MATERIALS["91500"].spread
    assert MATERIALS["Madagascar"].values["U"] == pytest.approx(26.3)


@pytest.mark.parametrize("key", [k for k, m in MATERIALS.items() if m.kind in ("Apatites", "Titanites")])
def test_the_rare_earths_of_a_mineral_make_a_smooth_curve(key):
    """A misplaced decimal would make a tooth: each heavy REE lies near the line between its neighbors."""
    from geochem.diagrams.normalization import CHONDRITE_MCDONOUGH1995 as chondrite
    heavy = ["Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu"]
    values = MATERIALS[key].values
    if set(heavy) <= set(values):
        curve = np.log([values[e] / chondrite[e] for e in heavy])
        assert np.abs(curve[1:-1] - (curve[:-2] + curve[2:]) / 2).max() < 0.25


@pytest.fixture
def session():
    """Three analyses of NIST 612, two of BHVO-2G, and rocks."""
    nist, bhvo = MATERIALS["NIST612"].values, MATERIALS["BHVO-2G"].values
    cols = ["La", "Ce", "Nd", "Sr", "Yb"]
    rows = [["NIST612_1", *(nist[c] * 1.1 for c in cols)], ["A1", 20, 40, 21, 300, 2],
            ["NIST612_2", *(nist[c] * 0.9 for c in cols)], ["BHVO-2G-1", *(bhvo[c] for c in cols)],
            ["A2", 22, 44, 23, 310, 2.1], ["NIST612_3", *(nist[c] * 1.3 for c in cols)],
            ["BHVO-2G-2", *(bhvo[c] * 1.05 for c in cols)]]
    return pd.DataFrame(rows, columns=["Sample", *cols])


def test_the_rows_of_the_materials(session):
    assert list(materials_of(session).fillna("")) == [
        "NIST612", "", "NIST612", "BHVO-2G", "", "NIST612", "BHVO-2G"]


def test_a_table_without_names_has_no_material(session):
    assert materials_of(session.drop(columns="Sample")).isna().all()


def test_the_names_can_be_in_another_column(session):
    moved = session.rename(columns={"Sample": "Spot"})
    assert materials_of(moved, "Spot").notna().sum() == 5


def test_the_accuracy_of_the_session(session):
    table = accuracy_table(session)
    row = table[(table.material == "NIST612") & (table.element == "La")].iloc[0]
    assert row["n"] == 3 and row["recommended"] == 36.0
    assert row["mean"] == pytest.approx(36.0 * 1.1)
    assert row["difference_%"] == pytest.approx(10)
    assert row["rsd_%"] == pytest.approx(100 * 0.2 / 1.1)
    single = accuracy_table(session.iloc[[3]])
    assert single["rsd_%"].isna().all() and single["difference_%"].abs().max() < 1e-9


def test_the_powders_have_the_values_of_the_survey():
    """USGS Open-File Report 02-223 and Bulletin 1623, read apart from the script that extracted them."""
    basalt, andesite, soil = (MATERIALS[k].values for k in ("BHVO-2", "AGV-2", "SRM2710"))
    assert (basalt["La"], basalt["Nd"], basalt["Yb"], basalt["Sr"], basalt["Cr"], basalt["CaO"]) == (15, 25, 2, 389, 280, 11.4)
    assert (andesite["SiO2"], andesite["Al2O3"], andesite["Zr"], andesite["Th"]) == (59.3, 16.91, 230, 6.1)
    assert andesite["FeOT"] == pytest.approx(6.69 * .8998, rel=1e-3)
    assert (soil["Pb"], soil["Zn"], soil["As"], soil["Cu"]) == (5532, 6952, 626, 2950)
    assert (MATERIALS["DNC-1"].values["Ni"], MATERIALS["BIR-1"].values["Ni"]) == (246.7, 173.5)     # corrected in Report 86-220


@pytest.mark.parametrize("powder, glass", [("BCR-2", "BCR-2G"), ("BHVO-2", "BHVO-2G"), ("BIR-1", "BIR-1G")])
def test_a_powder_is_close_to_the_glass_made_from_it(powder, glass):
    """Two compilations that do not share their source: a column read for another would show here."""
    values, melted = MATERIALS[powder].values, MATERIALS[glass].values
    both = set(values) & set(melted)
    assert len(both) > 25
    for element in both:
        assert values[element] == pytest.approx(melted[element], rel=.12), element


def test_a_portable_xrf_compares_its_elements_with_the_oxides():
    """It writes Fe and K in ppm, the certificates of the rocks Fe2O3 and K2O."""
    values = MATERIALS["AGV-2"].values
    assert values["Fe"] == pytest.approx(46800, rel=.01) and values["K"] == pytest.approx(23900, rel=.01)
    assert MATERIALS["SRM2710"].values["FeOT"] == pytest.approx(4.35, rel=.01)


def test_an_oxide_calculated_from_its_element_is_compared_once():
    values = MATERIALS["AGV-2"].values
    spot = pd.DataFrame({"Sample": ["AGV-2"], "Ti": [6000.], "K": [24000.], "Zr": [225.]})
    assert shared_elements(spot.assign(TiO2=6000 / 5993.4, K2O=24000 / 8301.3), "AGV-2") == ["K", "Ti", "Zr"]
    assert "TiO2" in shared_elements(spot.assign(TiO2=1.05), "AGV-2") and "TiO2" in values          # measured apart


def test_a_short_name_needs_the_values_of_the_material():
    """W-2 is also a well, G-2 a granite of anyone."""
    basalt = {e: MATERIALS["W-2"].values[e] for e in ("La", "Sr", "Zr", "V", "Rb")}
    table = pd.DataFrame([{"Sample": "W-2", **basalt}, {"Sample": "W-1", **basalt}])
    assert list(materials_of(table).fillna("")) == ["W-2", ""]
    granite = {**basalt, "La": 60, "Sr": 90, "Zr": 300, "V": 12, "Rb": 240}
    assert materials_of(pd.DataFrame([{"Sample": "W-2", **granite}])).isna().all()
    assert materials_of(pd.DataFrame([{"Sample": "W-2", "La": basalt["La"]}])).isna().all()          # one element proves nothing


def curves(ax):
    return [line for line in ax.lines if (line.get_gid() or "").startswith("group:")]


def test_one_panel_per_material(session):
    fig = measured_vs_recommended(session)
    assert [ax.get_title().split(",")[0] for ax in fig.axes] == ["NIST SRM 612", "BHVO-2G"]
    assert "3 analyses" in fig.axes[0].get_title() and "Jochum" in fig.axes[0].get_title()
    y = curves(fig.axes[0])[0].get_ydata()
    assert np.nanmin(y) == pytest.approx(0.9) and np.nanmax(y) == pytest.approx(1.3)
    low, high = fig.axes[0].get_ylim()
    assert low < 0.9 and high > 1.3
    plt.close(fig)


def test_the_band_is_the_published_range_of_a_mineral():
    values = MATERIALS["Durango"].values
    spots = pd.DataFrame({"Sample": ["DUR-1", "DUR-2"], **{e: [values[e]] * 2 for e in ("Sr", "La", "Ce")}})
    fig = measured_vs_recommended(spots)
    assert "4 sources" in fig.axes[0].get_title() and "published" in fig.axes[0].get_ylabel()
    low, high = MATERIALS["Durango"].spread["La"]
    band = fig.axes[0].collections[0].get_paths()[0].vertices
    assert band[:, 1].min() == pytest.approx(low / values["La"]) and band[:, 1].max() == pytest.approx(high / values["La"])
    plt.close(fig)


def test_elements_follow_the_atomic_number(session):
    fig = measured_vs_recommended(session)
    assert [t.get_text() for t in fig.axes[-1].get_xticklabels()] == ["Sr", "La", "Ce", "Nd", "Yb"]
    plt.close(fig)


def test_a_material_out_of_the_groups_is_drawn_all_the_same(session):
    """The facies of a glass is empty in most tables."""
    session["Rock_type"] = ["" if s.startswith(("NIST", "BHVO")) else "Granite" for s in session.Sample]
    session["Rock_type"] = session["Rock_type"].where(session["Rock_type"] != "")
    fig = measured_vs_recommended(session, group_col="Rock_type")
    assert np.isfinite(curves(fig.axes[0])[0].get_ydata()).sum() == 15
    plt.close(fig)


def test_a_wild_value_stays_in_the_figure(session):
    session.loc[0, "La"] = 36 * 50
    fig = measured_vs_recommended(session)
    assert fig.axes[0].get_yscale() == "log" and fig.axes[0].get_ylim()[1] > 50
    plt.close(fig)


def test_without_material_the_figure_is_refused(session):
    rocks = session[session.Sample.str.startswith("A")]
    with pytest.raises(ValueError, match="reference material.*required"):
        measured_vs_recommended(rocks)


def test_too_few_shared_elements_are_refused(session):
    with pytest.raises(ValueError, match="at least 3"):
        measured_vs_recommended(session[["Sample", "La", "Ce"]])
