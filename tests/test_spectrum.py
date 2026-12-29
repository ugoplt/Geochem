"""Ages of detrital grains: which age, which grains, their distribution, the tables they come in."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.concordia import PB6U8, PB7PB6, PB7U5, tera_wasserburg, wetherill
from geochem.diagrams import age_spectrum
from geochem.recognizer import ERROR, TITLES
from geochem.spectrum import AGE, best_bandwidth, density, grain_ages, peaks, youngest_age

# Invented: 60 grains around 320 Ma, 40 around 560, 30 around 1110, 20 around 1855, 6 around 2700
AGES = np.array([
    347.4, 305.6, 311.7, 315.1, 308.4, 308.6, 329, 318.6, 321.8, 346.3, 324.3, 352.6, 347.4, 323.9, 342.8, 325.6,
    309.3, 316.3, 319.9, 331.9, 330.1, 328.5, 335.7, 303.3, 335.3, 322.2, 329, 327.1, 308.2, 316.7, 309.5, 328.6,
    321.3, 319.1, 315, 313.3, 332, 306.7, 318.3, 323.8, 334.6, 311.6, 316.6, 304.3, 315.3, 315.2, 336.2, 327.1, 321.2,
    331.2, 316.8, 319.9, 324.4, 340.5, 328.7, 325.8, 301.2, 323.8, 322, 309.2, 561.9, 564, 573.6, 577.6, 568, 587.7,
    579.2, 588.8, 591.5, 577.5, 570.8, 536.9, 544.6, 538.3, 519, 526.9, 537.8, 546.1, 558.4, 620.6, 568.6, 560.1,
    560.7, 550.2, 540.2, 552.2, 551.3, 552.4, 515.4, 574.7, 600.9, 543.9, 575.5, 565.9, 581.2, 545.7, 587.9, 521.5,
    549, 556.2, 1123.4, 1126.4, 1096.4, 1047.2, 1113.9, 1027.8, 1144.6, 1146, 1137.8, 1105.4, 1080.8, 1120.7, 1129,
    1127.5, 1060, 1169.5, 1044.1, 1149.7, 1144.2, 1113.7, 1030, 1170.6, 1131, 1092, 1132.8, 1169, 1122.8, 1101.5,
    1034, 1145.9, 1832.2, 1874.4, 1876, 1861, 1884, 1827.3, 1863.4, 1877.5, 1858.1, 1880.2, 1806.2, 1823.8, 1855,
    1856.2, 1864.5, 1847.9, 1823.3, 1864.6, 1860.2, 1817.1, 2692.9, 2721.9, 2681.9, 2695.9, 2713.6, 2684])
AT = np.array([320, 560, 1100, 1850, 2700])


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def read(tmp_path, text, name="t.csv"):
    (tmp_path / name).write_text(text, encoding="utf-8")
    return geochem.load(tmp_path / name)


# ── The distribution, against IsoplotR 7.2 ────────────────────────────────────

def test_bandwidth():
    assert best_bandwidth(AGES) == pytest.approx(9.1997, rel=0.01)
    assert best_bandwidth(AGES[:60]) == pytest.approx(6.784, rel=0.02)


@pytest.mark.parametrize("adaptive, width, expected", [
    (True, 9.199708, [1.26310e-02, 4.16962e-03, 1.07673e-03, 1.67891e-03, 6.15692e-04]),
    (True, 30, [6.43433e-03, 2.89978e-03, 1.28646e-03, 1.09301e-03, 2.17109e-04]),
    (False, 9.199708, [1.03266e-02, 3.97027e-03, 1.22550e-03, 1.54706e-03, 6.69454e-04]),
    (False, 30, [4.75177e-03, 2.71931e-03, 1.29048e-03, 1.32308e-03, 4.54645e-04])])
def test_kernel_density(adaptive, width, expected):
    assert density(AGES, AT, width, adaptive=adaptive) == pytest.approx(expected, rel=0.02)


def test_probability_density():
    """Each age spread by its own error."""
    errors = np.round(AGES * 0.012 + 1, 2)
    assert density(AGES, AT, errors) == pytest.approx([1.21160e-02, 3.95700e-03, 1.26857e-03, 1.48357e-03, 4.17815e-04], rel=1e-3)


def test_the_area_is_one():
    grid = np.linspace(0, 3500, 7001)
    for adaptive in (True, False):
        assert np.trapezoid(density(AGES, grid, 20, adaptive=adaptive), grid) == pytest.approx(1, abs=1e-3) if hasattr(np, "trapezoid") else True


@pytest.mark.parametrize("ages", [[500.0], [500.0, 500.0, 500.0], [500.0, 700.0], [1.0, 2.0, 4000.0], [0.4, 0.5, 0.6, 0.55]])
def test_few_grains_still_have_a_bandwidth(ages):
    width = best_bandwidth(ages)
    assert np.isfinite(width) and width > 0 and np.isfinite(density(ages, np.array([450.0]), width)).all()


def test_peaks():
    grid = np.linspace(0, 3500, 3501)
    found = peaks(grid, density(AGES, grid, best_bandwidth(AGES)))
    assert [round(a, -1) for a in found[:2]] == [320, 550] and len(found) <= 6
    assert any(1050 < a < 1180 for a in found) and any(1800 < a < 1900 for a in found)


# ── The youngest grains ───────────────────────────────────────────────────────

# Invented: age, error at 1σ. Three grains near 172 Ma, a fourth that still overlaps them at 2σ
YOUNG = np.array([(171.2, 2.1), (172.5, 1.8), (173.1, 2.4), (178.4, 2.0), (185.0, 2.2), (190.3, 2.5), (210.5, 2.6),
                  (240.1, 3.0), (260.7, 3.1), (301.2, 3.5), (305.5, 3.6), (410.3, 5.0)])


def weighted(rows):
    w = rows[:, 1] ** -2.0
    mean = np.sum(w * rows[:, 0]) / w.sum()
    return mean, 1.96 * w.sum() ** -0.5, np.sum(w * (rows[:, 0] - mean) ** 2) / (len(rows) - 1)


@pytest.mark.parametrize("method, rows", [("yc1s", YOUNG[:3]), ("yc2s", YOUNG[:4])])
def test_youngest_cluster(method, rows):
    found = youngest_age(*YOUNG[::-1].T, method)                # whatever the order of the table
    assert (found.age, found.error, found.mswd) == pytest.approx(weighted(rows), rel=1e-4) and found.n == len(rows)


def test_two_grains_are_enough_at_one_sigma():
    pair = np.vstack([[(90.0, 1.0), (91.0, 1.0)], YOUNG])
    assert youngest_age(*pair.T, "yc1s").age == pytest.approx(90.5) and youngest_age(*pair.T, "yc2s").n == 4


def test_a_lonely_young_grain_is_not_a_cluster():
    lonely = np.vstack([(90.0, 1.0), YOUNG])
    assert youngest_age(*lonely.T, "yc2s").age == pytest.approx(weighted(YOUNG[:4])[0])
    found = youngest_age(*lonely.T, "ysg")
    assert found.age == 90 and found.error == pytest.approx(1.96) and found.n == 1 and found.mswd is None


def test_an_imprecise_old_grain_does_not_join_the_youngest():
    vague = np.vstack([YOUNG, (230.0, 40.0)])
    assert youngest_age(*vague.T, "yc2s").n == 4


@pytest.mark.parametrize("ages, errors, age, error", [
    (AGES, np.round(AGES * 0.012 + 1, 2), 316.178, 1.172), (*YOUNG.T, 172.336, 1.368)])
def test_maximum_likelihood_age(ages, errors, age, error):
    """Against IsoplotR 7.2, minimum age model on the logarithms of the ages."""
    found = youngest_age(ages, errors, "mla")
    assert found.age == pytest.approx(age, abs=0.02) and found.error == pytest.approx(1.96 * error, rel=0.01)


def test_the_likelihood_of_grains_of_one_age():
    rng = np.random.default_rng(1)
    found = youngest_age(200 + 2 * rng.standard_normal(40), np.full(40, 2.0), "mla")
    assert found.age == pytest.approx(200, abs=2) and 0 < found.error < 4


def test_no_youngest_age():
    assert youngest_age([100, 200, 300], [1, 1, 1], "yc2s") is None
    assert youngest_age([100, 200], [np.nan, np.nan], "ysg") is None and youngest_age([100, 200], [1, 1], "mla") is None
    with pytest.raises(ValueError, match="ysg"):
        youngest_age([100], [1], "yc3s")


# ── One age for each grain ────────────────────────────────────────────────────

def ratios(*pairs):
    """Grains whose 206Pb/238U and 207Pb/206Pb ages are these."""
    rows = [(float(wetherill(young)[1]), float(tera_wasserburg(old)[1])) for young, old in pairs]
    return pd.DataFrame(rows, columns=[PB6U8, PB7PB6])


def test_young_grains_by_uranium_and_old_ones_by_lead():
    grains = grain_ages(ratios((500, 510), (1900, 1950)))
    assert grains["age"].tolist() == pytest.approx([500, 1950], abs=0.1) and grains["kept"].all()
    assert grain_ages(ratios((500, 510), (1900, 1950)), cutoff=400)["age"].tolist() == pytest.approx([510, 1950], abs=0.1)
    assert grain_ages(ratios((500, 510), (1900, 1950)), cutoff=3000)["age"].tolist() == pytest.approx([500, 1900], abs=0.1)


def test_discordant_grains_are_left_out():
    df = ratios((1500, 2000), (1900, 2000), (2150, 2000), (2500, 2000))
    grains = grain_ages(df)
    assert grains["discordance"].tolist() == pytest.approx([25, 5, -7.5, -25], abs=0.05)
    assert grains["kept"].tolist() == [False, True, True, False]
    assert grain_ages(df, discordance=None)["kept"].all() and grain_ages(df, discordance=30)["kept"].all()


def test_young_grains_are_compared_with_the_other_uranium():
    """207Pb/206Pb says nothing below some hundred million years."""
    x, y = map(float, wetherill(100))
    grains = grain_ages(pd.DataFrame({PB6U8: [y, y], PB7U5: [x * 1.05, x * 1.3]}))
    assert grains["kept"].tolist() == [True, False] and grains["discordance"][0] == pytest.approx(4.5, abs=0.4)


def test_ages_of_the_table_go_before_its_ratios():
    df = ratios((1900, 1950)).assign(**{AGE[PB6U8]: 1890.0, AGE[PB7PB6]: 1940.0, AGE[PB7PB6] + ERROR: 24.0})
    grains = grain_ages(df)
    assert grains["age"][0] == 1940 and grains["error"][0] == 12


def test_errors_of_the_ratios_become_those_of_the_age():
    df = ratios((500, 510), (1900, 1950)).assign(**{PB6U8 + ERROR: [.002, .008], PB7PB6 + ERROR: [.001, .002]})
    young = float(wetherill(500)[1])
    per_ma = 1.55125e-4 * (1 + young)
    old = (float(tera_wasserburg(1951)[1]) - float(tera_wasserburg(1949)[1])) / 2
    assert grain_ages(df)["error"].tolist() == pytest.approx([.001 / per_ma, .001 / old], rel=0.01)


def test_an_age_alone_is_enough():
    assert grain_ages(pd.DataFrame({"Best age": [300.0, 900.0]}))["age"].tolist() == [300, 900]
    assert grain_ages(pd.DataFrame({"Age": [300.0, np.nan], "SiO2": [50, 60]}))["kept"].tolist() == [True, False]
    with pytest.raises(ValueError, match="required"):
        grain_ages(pd.DataFrame({"SiO2": [50.0]}))


# ── The tables they come in ───────────────────────────────────────────────────

ARIZONA = """Table S1: U-Pb analyses,,,,,,,,,,,,,,,,,,
,,,,Isotope ratios,,,,,,,Apparent ages (Ma),,,,,,,
,,,,,,,,,,,,,,,,,,
Analysis,U,206Pb,U/Th,206Pb*,±2s,207Pb*,±2s,206Pb*,±2s,error,206Pb*,±2s,207Pb*,±2s,206Pb*,±2s,Best age,±2s
,(ppm),204Pb,,207Pb*,(%),235U*,(%),238U,(%),corr.,238U*,(Ma),235U,(Ma),207Pb*,(Ma),(Ma),(Ma)
,,,,,,,,,,,,,,,,,,
Unit One (AB1),,,,,,,,,,,,,,,,,,
AB1 spot 1,389,38347,6.7,16.74,1.8,0.734,3.6,0.0899,2.9,0.82,554.8,15.8,558.9,15.4,576.5,43.6,554.8,15.8
AB1 spot 2,358,80973,2.3,9.91,1.3,3.747,2.9,0.2703,2.5,0.88,1542.5,35.0,1581.5,23.1,1634.8,25.1,1634.8,25.1
Rejected Analyses,,,,,,,,,,,,,,,,,,
AB1 spot 3,100,900,2.3,9.91,1.3,2.747,2.9,0.1903,2.5,0.88,1122.5,35.0,1341.5,23.1,1634.8,25.1,1634.8,25.1
Unit Two (AB2),,,,,,,,,,,,,,,,,,
AB2 spot 1,200,40000,1.5,20.70,3.1,0.055,4.0,0.0083,2.0,0.50,53.3,1.1,54.4,2.1,,,53.3,1.1
AB2 spot 2,210,41000,1.4,20.60,3.0,0.056,4.0,0.0084,2.0,0.50,53.9,1.1,55.3,2.2,,,53.9,1.1
"""


@pytest.mark.parametrize("excel", [False, True])
def test_many_lines_about_the_sample_above_the_table(tmp_path, excel):
    """A form of twenty lines first: place, method, laboratory…"""
    about = [["Aliquot Name", "X-1"], ["Age", "Archean"], ["Rock Type", "Gneiss"], ["Latitude (WGS84)", 45.1], ["Elevation (m ASL)", 3909],
             *[[f"Setting {i}", f"value {i}"] for i in range(16)], [None, None]]
    names = [[None, "U", "Th", "206Pb*", "± 1σ", "207Pb*", "± 1σ", "Best Age", "± 1σ"], ["Analysis ID", "(ppm)", "(ppm)", "238U", "(Ma)", "235U", "(Ma)", "(Ma)", "(Ma)"]]
    rows = [[f"X-1 Spot {i}", 300 + i, 140 + i, 2812 + i, 33, 2806 + i, 15, 2802 + i, 11] for i in range(5)]
    width = len(names[0])
    table = pd.DataFrame([[*row, *[None] * (width - len(row))] for row in [*about, *names, *rows]])
    if excel:
        table.to_excel(path := tmp_path / "t.xlsx", header=False, index=False)
    else:
        table.to_csv(path := tmp_path / "t.csv", header=False, index=False)
    df = geochem.load(path).canonical_df()
    assert list(df["Best age"]) == [2802 + i for i in range(5)] and list(df["U"]) == [300 + i for i in range(5)]
    assert list(df["Best age" + ERROR]) == [22] * 5


def test_the_table_of_squid(tmp_path):
    """The software of the SHRIMP: units before the names, an age for each correction of the common lead."""
    pd.DataFrame([
        ["Spot Name", "%\ncomm\n206", "ppm\nU", "ppm\nTh", "232Th\n/238U", "ppm\nRad\n206Pb", "204corr\n206Pb\n/238U\nAge", "1s\nerr",
         "207corr\n206Pb\n/238U\nAge", "1s\nerr", "204corr\n207Pb\n/206Pb\nAge", "1s\nerr", "204corr\n208Pb\n/232Th\nAge", "1s\nerr"],
        ["P-1.1", .01, 420, 116, .28, 31.8, 544.6, 1.5, 545.8, 2.0, 532.6, 8.8, 541, 3.2],
        ["P-2.1", .02, 300, 90, .31, 20.1, 160.2, 1.1, 160.5, 1.2, 171.6, 9.9, 158, 4.2]]).to_excel(tmp_path / "s.xlsx", header=False, index=False)
    data = geochem.load(tmp_path / "s.xlsx")
    df = data.canonical_df()
    assert list(df["Sample"]) == ["P-1.1", "P-2.1"] and list(df["U"]) == [420, 300] and list(df["Th"]) == [116, 90] and "Pb" not in df
    assert list(df["206Pb/238U age"]) == [544.6, 160.2] and list(df["206Pb/238U age" + ERROR]) == pytest.approx([3.0, 2.2])
    assert list(df["207Pb/206Pb age"]) == [532.6, 171.6] and list(df["207Pb/206Pb age" + ERROR]) == pytest.approx([17.6, 19.8])
    assert any("204corr" in n and "207corr" in n for n in data.notes)


@pytest.mark.parametrize("excel", [False, True])
def test_names_cut_on_two_rows(tmp_path, excel):
    """The layout of the Arizona LaserChron Center, the commonest for detrital zircon."""
    if excel:
        import csv
        import io
        rows = [[float(v) if v.replace(".", "").isdigit() else v or None for v in row] for row in csv.reader(io.StringIO(ARIZONA))]
        pd.DataFrame(rows).to_excel(tmp_path / "t.xlsx", header=False, index=False)
        data = geochem.load(tmp_path / "t.xlsx")
    else:
        data = read(tmp_path, ARIZONA)
    df = data.canonical_df(keep=[TITLES])
    assert df["Sample"].tolist() == ["AB1 spot 1", "AB1 spot 2", "AB2 spot 1", "AB2 spot 2"]
    assert df[TITLES].tolist() == ["Unit One (AB1)"] * 2 + ["Unit Two (AB2)"] * 2
    assert any("1 " in note and "rejet" in note.lower() for note in data.notes)
    assert df[PB6U8].tolist() == [.0899, .2703, .0083, .0084] and df[PB7U5][0] == .734 and df["U"][0] == 389
    assert df[AGE[PB6U8]].tolist() == [554.8, 1542.5, 53.3, 53.9] and df[AGE[PB7PB6]][1] == 1634.8
    assert df["Best age"][1] == 1634.8 and df["Best age" + ERROR][1] == 25.1
    assert df[AGE[PB6U8] + ERROR].tolist() == [15.8, 35.0, 1.1, 1.1] and df[PB6U8 + ERROR][0] == pytest.approx(.0899 * .029)
    assert "206Pb/204Pb" not in df                          # 38347 is the measured ratio, not a composition
    assert grain_ages(df)["age"].tolist() == [554.8, 1634.8, 53.3, 53.9]


@pytest.mark.parametrize("header, name", [
    ("206Pb/238U age (Ma)", AGE[PB6U8]), ("207Pb/206Pb (Ma)", AGE[PB7PB6]), ("Age 207Pb/235U", AGE[PB7U5]), ("6/8 Age (Ma)", AGE[PB6U8]),
    ("7/6 age", AGE[PB7PB6]), ("Best age (Ma)", "Best age"), ("Preferred Age", "Best age"), ("FinalAge206_238", AGE[PB6U8]),
    ("Final Age 207/206", AGE[PB7PB6]), ("206Pb*/238U date (Ma)", AGE[PB6U8]), ("Age (Ma)", "Age"), ("w_mean_age_Ma", "Age"), ("Weighted mean age (Ma)", "Age"), ("Wtd. mean age", "Age"), ("w_mean_age_Ma_2sigma", None),
    ("206Pb/238U age 2s", None), ("FinalAge206_238_Int2SE", None), ("age type", None), ("206/238", None)])
def test_the_ages_are_recognized(header, name):
    assert geochem.recognizer.recognize(header) == name


def test_ages_written_under_the_name_of_the_ratio(tmp_path):
    df = read(tmp_path, "U,207Pb/206Pb,1σ,207Pb/235U,1σ,206Pb/238U,1σ,age\n71,1812.9,89,1782.5,24,1756.2,21,1812.9\n"
                        "466,927.7,25,900.0,7,886.2,6,886.2\n88,1873.1,19,1847.4,10,1816.6,10,1873.1\n").canonical_df()
    assert df[AGE[PB7U5]].tolist() == [1782.5, 900.0, 1847.4] and PB7U5 not in df and PB6U8 not in df
    assert df[AGE[PB6U8] + ERROR].tolist() == [42, 12, 20]
    assert grain_ages(df)["age"].tolist() == [1812.9, 886.2, 1873.1]


@pytest.mark.parametrize("header", [
    "Sample,206Pb/238U age,206Pb/238U age 2 s,207Pb/206Pb age,207Pb/206Pb age 2 s",
    "Sample,Final Pb206/U238 age_mean,Final Pb206/U238 age_2SE(prop),Final Pb207/Pb206 age_mean,Final Pb207/Pb206 age_2SE(prop)",
    "Sample,FinalAge206_238,FinalAge206_238_Prop2SE,FinalAge207_206,FinalAge207_206_Prop2SE",
    "Sample,206Pb/238U age (Ma),206Pb/238U age 2 s,207Pb/206Pb age (Ma),207Pb/206Pb age 2 s",
    "Sample,206Pb/238U age (Ma),206Pb/238U age 2σ (Ma),207Pb/206Pb age (Ma),207Pb/206Pb age 2σ (Ma)"])
def test_errors_named_after_the_age(tmp_path, header):
    df = read(tmp_path, header + "\nA,570,3,575,9\nB,571,4,580,8\n").canonical_df()
    assert df[AGE[PB6U8] + ERROR].tolist() == [3, 4] and df[AGE[PB7PB6] + ERROR].tolist() == [9, 8]


# ── The figure ────────────────────────────────────────────────────────────────

def table(**more):
    return pd.DataFrame({"Best age": AGES, "Unit": np.where(np.arange(len(AGES)) % 3, "B", "A")}).assign(**more)


def words(fig):
    return "\n".join(t.get_text() for t in fig.findobj(plt.Text))


def test_one_panel_for_each_group():
    fig = age_spectrum(table(), group_col="Unit")
    assert len(fig.axes) == 2 and "n = 104" in words(fig) and "n = 52" in words(fig)
    assert fig.axes[0].get_xlim() == fig.axes[1].get_xlim()
    assert len(age_spectrum(table(), group_col="Unit", by_group=False).axes) == 1 == len(age_spectrum(table()).axes)


def test_the_curve_and_the_bars_have_the_same_area():
    ax = age_spectrum(table(), bin_width=50).axes[0]
    counts = sum(p.get_height() for p in ax.patches)
    curve = ax.lines[0].get_xydata()
    assert counts == len(AGES)
    assert np.sum((curve[1:, 1] + curve[:-1, 1]) / 2 * np.diff(curve[:, 0])) == pytest.approx(counts * 50, rel=0.01)


def test_the_left_out_grains_are_counted():
    fig = age_spectrum(ratios((1500, 2000), (1900, 2000), (500, 505), (510, 511)))
    assert "n = 3 of 4" in words(fig) and "10 %" in words(fig)
    assert "n = 4" in words(age_spectrum(ratios((1500, 2000), (1900, 2000)) .pipe(lambda d: pd.concat([d, d])), discordance=None))


def test_every_grain_keeps_its_place():
    """One dot for each row, so that a click finds its sample; none for a grain left out."""
    fig = age_spectrum(ratios((1500, 2000), (1900, 2000), (500, 505)))
    assert np.isnan(np.ma.filled(fig.axes[0].collections[-1].get_offsets()[:, 0], np.nan)).tolist() == [True, False, False]


def test_a_sample_named_as_an_element(tmp_path):
    """Forty grains of "A" and "B" are not a table lying on its side, with boron in twenty rows."""
    df = read(tmp_path, "Sample,Age (Ma),±\n" + "".join(f"{'AB'[i % 2]},{300 + i},3\n" for i in range(40))).canonical_df()
    assert len(df) == 40 and df["Sample"].nunique() == 2 and df["Age"][1] == 301 and df["Age" + ERROR][0] == 6


def test_the_method_stays_under_the_title():
    from geochem.customize import customize
    fig = age_spectrum(table(), group_col="Unit")
    customize(fig, title_fontsize=16)
    fig.draw_without_rendering()
    ax = fig.axes[0]
    method = next(t for t in ax.texts if "bandwidth" in t.get_text())
    assert ax.title.get_window_extent().y0 >= method.get_window_extent().y1


def test_every_panel_has_a_scale():
    fig = age_spectrum(table(), group_col="Unit")
    assert all(len(ax.get_yticks()) >= 2 for ax in fig.axes)
    one = age_spectrum(pd.DataFrame({"Best age": [300.0, 900.0]}))
    assert set(one.axes[0].get_yticks()) >= {0, 1}


def test_curves():
    bare = age_spectrum(table(), curve=None)
    assert [line.get_gid() for line in bare.axes[0].lines] == ["reference"]
    with pytest.raises(ValueError, match="errors"):
        age_spectrum(table(), curve="pdp")
    assert "probability" in words(age_spectrum(table(**{"Best age" + ERROR: AGES * .02}), curve="pdp")).lower()
    assert "bandwidth 25 Ma" in words(age_spectrum(table(), bandwidth=25))


def test_the_youngest_age_is_written_in_each_panel():
    df = pd.DataFrame({"Best age": [*YOUNG[:, 0], *YOUNG[:, 0] + 100], "Best age" + ERROR: [*2 * YOUNG[:, 1]] * 2, "Unit": ["A"] * 12 + ["B"] * 12})
    fig = age_spectrum(df, group_col="Unit", youngest="yc2s")
    text = words(fig)
    age, error, mswd = weighted(YOUNG[:4])
    assert f"MDA = {age:.1f} ± {error:.1f} Ma" in text and f"MDA = {age + 100:.1f} ± {error:.1f} Ma" in text
    assert f"MSWD = {mswd:.2g}, n = 4" in text and "2σ" in text and "95 %" in text
    marks = [line.get_xdata()[0] for ax in fig.axes for line in ax.lines if line.get_linestyle() == "--"]
    assert marks == pytest.approx([age, age + 100])
    assert "MDA" not in words(age_spectrum(df, group_col="Unit"))
    assert "MDA" not in words(age_spectrum(df.drop(columns="Best age" + ERROR), youngest="yc2s"))


def test_the_dashed_line_stops_under_the_name_of_a_peak():
    rng = np.random.default_rng(4)
    ages = np.concatenate([rng.normal(200, 2, 30), rng.normal(900, 4, 60)])
    fig = age_spectrum(pd.DataFrame({"Best age": ages, "Best age" + ERROR: 8.0}), youngest="yc2s")
    fig.canvas.draw()
    ax = fig.axes[0]
    line = next(line for line in ax.lines if line.get_linestyle() == "--").get_window_extent()
    name = min((t for t in ax.texts if t.get_text().isdigit()), key=lambda t: abs(int(t.get_text()) - 200)).get_window_extent()
    assert name.x0 < line.x0 < name.x1 and line.y1 <= name.y0 + 1


def test_peaks_can_be_named_or_not():
    assert any(t.startswith("32") for t in words(age_spectrum(table())).split("\n"))
    named, bare = age_spectrum(table()), age_spectrum(table(), name_peaks=False)
    assert len(named.axes[0].texts) > len(bare.axes[0].texts)


# ── Room for the names ────────────────────────────────────────────────────────

def _struck(fig) -> list[str]:
    """The words of the panels that a curve, a dashed line or the age of a peak goes through."""
    fig.canvas.draw()
    found = []
    for ax in fig.axes:
        words = [t for t in ax.texts if t.get_text() and "\n" not in t.get_text() and "kernel" not in t.get_text()]
        boxes = {t: t.get_window_extent() for t in words}
        paths = [line.get_path().interpolated(50).transformed(line.get_transform()) for line in ax.lines if line.get_gid() != "axis"]
        for i, t in enumerate(words):
            if any(path.intersects_bbox(boxes[t], filled=False) for path in paths) or any(
                    boxes[t].overlaps(boxes[u]) and not (t.get_text().isdigit() and u.get_text().isdigit()) for u in words[i + 1:]):
                found.append(t.get_text())
    return found


@pytest.mark.parametrize("groups", [
    {"A": [(240, 15), (440, 30), (1860, 20)], "B": [(2500, 60), (2690, 20)], "C": [(130, 4), (2520, 70)]},      # room on the right
    {"A": [(300, 40), (2900, 40)], "B": [(300, 40), (2900, 40)]},                                              # in the middle
    {"A": [(300, 40), (1500, 10)], "B": [(2900, 40), (1500, 10)]}])                                            # not the same for each
def test_nothing_goes_through_the_names(groups):
    rng = np.random.default_rng(1)
    rows = [(g, age) for g, peaks in groups.items() for center, n in peaks for age in rng.normal(center, 8, n)]
    df = pd.DataFrame(rows, columns=["Group", "Age"]).assign(**{"Age" + ERROR: 10.0})
    assert _struck(age_spectrum(df, "Group", youngest="yc2s")) == []


def test_the_error_of_a_weighted_mean_age(tmp_path):
    (tmp_path / "a.csv").write_text("sample,w_mean_age_Ma,w_mean_age_Ma_2sigma,MSWD\nA,97.2,0.8,1.2\nB,104.1,0.9,0.8\nC,99,1.1,2\n")
    ds = geochem.load(tmp_path / "a.csv")
    assert ds.uncertainties["w_mean_age_Ma_2sigma"][0] == "Age" and ds.canonical_df()["Age"].tolist() == [97.2, 104.1, 99]
