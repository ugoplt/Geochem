"""Stable isotopes: which columns hold them, on which scale, and the four figures."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import carbon_oxygen, mercury, stable_water, sulfur
from geochem.stable import from_vsmow, mercury_places, stable, to_vsmow, water_places
from geochem.recognizer import load


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def words(fig):
    return "\n".join(t.get_text() for ax in fig.axes for t in ax.texts) + "\n".join(ax.get_title() + ax.get_xlabel() + ax.get_ylabel() for ax in fig.axes)


def dots(fig, axis=0):
    return np.vstack([np.asarray(c.get_offsets(), float) for c in fig.axes[axis].collections if c.get_gid() != "reference" and len(c.get_offsets())])


@pytest.mark.parametrize("header, isotope, scale", [
    ("d18O", "18O", None), ("δ18O (‰ VSMOW)", "18O", "VSMOW"), ("δ¹⁸O", "18O", None), ("delta 18O", "18O", None), ("d18O_VPDB", "18O", "VPDB"), ("d18O SMOW", "18O", "VSMOW"),
    ("D18O", "18O", None), ("Mean d18O (PDB)", "18O", "VPDB"), ("d 18O/16O", "18O", None), ("d(18_16)Mean", "18O", None), ("δO18", "18O", None),
    ("dD", "2H", None), ("δD (‰)", "2H", None), ("d2H", "2H", None), ("d(D_H)Mean", "2H", None), ("δ²H [permil]", "2H", None),
    ("d13C", "13C", None), ("d13Ccarb", "13C", None), ("δ13C_VPDB", "13C", "VPDB"), ("d 13C/12C", "13C", None),
    ("δ34S CDT", "34S", None), ("d34S_pyrite", "34S", None), ("d202Hg", "202Hg", None), ("D199Hg", "Δ199Hg", None), ("∆199Hg (‰)", "Δ199Hg", None), ("Δ201Hg", "Δ201Hg", None),
    ("d199Hg", "199Hg", None), ("Cap199Hg", "Δ199Hg", None)])
def test_headers(header, isotope, scale):
    df = pd.DataFrame({"Sample": ["a", "b"], header: [1.0, 2.0]})
    found = stable(df, isotope)
    assert found is not None and list(found.values) == [1, 2] and found.scale == scale and found.column == header
    assert not [other for other in ("18O", "2H", "13C", "34S", "202Hg", "199Hg", "Δ199Hg", "Δ201Hg") if other != isotope and stable(df, other)]


@pytest.mark.parametrize("header", ["d18O 1σ", "d18O_sd", "2SD d18O", "d18O err", "d18O std dev", "n d18O", "d18O n", "O18", "Dy", "dD_2SE", "Δ47", "Δ33S", "18O_flag", "D", "dDepth"])
def test_what_is_not_one(header):
    df = pd.DataFrame({header: [1.0, 2.0]})
    assert not [i for i in ("18O", "2H", "13C", "34S", "Δ199Hg") if stable(df, i)]


def test_the_carbonate_goes_before_the_organic_matter_and_the_corrected_before_the_raw():
    df = pd.DataFrame({"d13Corg": [-25.0], "d13Ccarb": [1.0], "d18O raw": [3.0], "d18O corrected": [2.0]})
    assert stable(df, "13C").column == "d13Ccarb" and stable(df, "18O").column == "d18O corrected"
    assert stable(df[["d13Corg"]], "13C", skip="org") is None


def test_the_two_scales():
    """NBS 19, by definition -2.20 ‰ VPDB: 28.65 ‰ VSMOW (Brand et al. 2014)."""
    assert to_vsmow(-2.20) == pytest.approx(28.65, abs=0.005) and from_vsmow(to_vsmow(-7.3)) == pytest.approx(-7.3)


def test_columns_survive_the_reading_of_a_file(tmp_path):
    (tmp_path / "a.csv").write_text("Sample;δ18O (‰ VSMOW);δD (‰)\nA;-8,2;-55,1\nB;-10,4;-73\n", encoding="utf-8")
    data = load(tmp_path / "a.csv")
    df = data.canonical_df(keep=data.unknown)
    assert list(water_places(df)[0]) == [-8.2, -10.4] and list(water_places(df)[1]) == [-55.1, -73]


RAIN = pd.DataFrame({"d18O": [-8.0, -10.0, -12.0, np.nan], "dD": [-54.0, -70.0, -86.0, -20.0], "Site": ["a", "a", "b", "b"]})


def test_meteoric_water():
    fig = stable_water(RAIN, group_col="Site")
    ax = fig.axes[0]
    assert (dots(fig)[:2] == [[-8, -54], [-10, -70]]).all()
    line = next(l for l in ax.lines if len(l.get_xdata()) == 2)
    assert np.asarray(line.get_ydata()) == pytest.approx(8 * np.asarray(line.get_xdata()) + 10)
    assert "Magmatic" not in words(fig) and "VSMOW" in words(fig)
    assert ax.get_xlim()[1] < 0                                                       # the view stays on the samples
    local = words(stable_water(RAIN, local_line=True))
    assert "8.00" in local and "10.0" in local


def test_waters_of_a_deposit_see_the_magmatic_box():
    fig = stable_water(pd.DataFrame({"d18O": [6.0, -5.0], "dD": [-60.0, -90.0]}))
    assert "Magmatic water" in words(fig) and fig.axes[0].get_xlim()[1] > 9


def test_a_carbonate_scale_is_changed_for_a_water():
    x, _ = water_places(pd.DataFrame({"d18O VPDB": [-30.0], "dD": [-60.0]}))
    assert x[0] == pytest.approx(1.03092 * -30 + 30.92)


def test_carbonates():
    shells = pd.DataFrame({"d13C": [1.0, 2.0, 0.5], "d18O": [-3.0, -5.0, -1.0], "Bed": list("aab")})
    fig = carbon_oxygen(shells, group_col="Bed")
    assert (dots(fig)[0] == [-3, 1]).all() and "VPDB" in fig.axes[0].get_xlabel() and "Carbonatites" not in words(fig)
    other = carbon_oxygen(shells, scale="VSMOW")
    assert dots(other)[0][0] == pytest.approx(1.03092 * -3 + 30.92) and "VSMOW" in other.axes[0].get_xlabel()


def test_the_scale_of_carbonates_is_read_or_told_or_guessed():
    veins = pd.DataFrame({"d13C": [-5.0, -4.0], "d18O": [8.0, 14.0]})                 # no carbonate is at +8 ‰ VPDB
    fig = carbon_oxygen(veins, scale="VSMOW")
    assert dots(fig)[0] == pytest.approx([8, -5]) and "Primary carbonatites" in words(fig)
    assert dots(carbon_oxygen(veins, given="VPDB", scale="VSMOW"))[0][0] == pytest.approx(1.03092 * 8 + 30.92)
    written = veins.rename(columns={"d18O": "d18O VPDB"})
    assert dots(carbon_oxygen(written, scale="VPDB"))[0][0] == 8


def test_sulfur_by_source():
    df = pd.DataFrame({"d34S": [0.5, 1.0, 1.0, -30.0, 21.0, np.nan], "Type": ["ore", "ore", "ore", "shale", "gypsum", "gypsum"]})
    fig = sulfur(df, group_col="Type")
    ax = fig.axes[0]
    assert [t.get_text() for t in ax.get_yticklabels()] == ["shale", "ore", "gypsum"]            # upwards
    assert "MORB" in words(fig) and "seawater sulfate" in words(fig)
    ore = np.array([p for p in dots(fig) if 0 < p[0] < 2])
    assert set(ore[:, 0]) == {0.5, 1.0} and len({tuple(p) for p in ore}) == 3          # equal values stay side by side
    assert "MORB" not in words(sulfur(df, sources=False)) and [t.get_text() for t in sulfur(df).axes[0].get_yticklabels()] == [""]


def test_mercury_and_its_odd_isotopes():
    df = pd.DataFrame({"d202Hg": [-1.0, -2.0], "d199Hg": [-0.352, -0.304], "d201Hg": [-0.852, -1.304]})
    x, odd, second = mercury_places(df)
    assert list(x) == [-1, -2] and odd.tolist() == pytest.approx([-0.1, 0.2]) and second.tolist() == pytest.approx([-0.1, 0.2])
    fig = mercury(df)
    assert len(fig.axes) == 2 and [t.get_text()[-4:] for t in fig.axes[1].get_legend().get_texts()] == ["1.00", "1.36"]
    assert len(mercury(pd.DataFrame({"d202Hg": [-1.0], "D199Hg": [0.3]})).axes) == 1


@pytest.mark.parametrize("figure", [stable_water, carbon_oxygen, sulfur, mercury])
def test_without_its_columns(figure):
    with pytest.raises(ValueError, match="required"):
        figure(pd.DataFrame({"SiO2": [50.0]}))


@pytest.mark.parametrize("figure, df", [(stable_water, {"d18O": [1.0, np.nan], "dD": [np.nan, 1.0]}), (carbon_oxygen, {"d18O": [1.0, np.nan], "d13C": [np.nan, 1.0]}),
                                        (sulfur, {"d34S": [np.nan]}), (mercury, {"d202Hg": [1.0, np.nan], "D199Hg": [np.nan, 1.0]})])
def test_without_one_complete_analysis(figure, df):
    with pytest.raises(ValueError):
        figure(pd.DataFrame(df))
