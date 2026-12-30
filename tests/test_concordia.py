"""U-Pb: ages, discordia, concordia age, and the columns of a U-Pb table. The analyses are invented."""
import io

import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.catalog import DIAGRAMS
from geochem.concordia import (
    PB6U8, PB7PB6, PB7U5, U8PB6, age_of, concordia_age, concordia_data, fit_discordia, tera_wasserburg, wetherill,
)
from geochem.diagrams import concordia_tera_wasserburg, concordia_wetherill
from geochem.recognizer import CORRELATION, ERROR, recognize

WETHERILL, TW = "Concordia U-Pb (Wetherill)", "Concordia U-Pb (Tera-Wasserburg)"
# 207Pb/235U, 2σ, 206Pb/238U, 2σ, ρ: drawn at random around the line from 2700 to 600 Ma
DISCORDANT = [(1.4295, .034308, .11886, .0023735, .85), (3.3121, .079228, .18165, .0036415, .85),
              (5.2011, .12415, .24514, .0049094, .85), (7.0393, .16907, .31089, .0061774, .85),
              (8.5923, .205, .35992, .0071917, .85), (10.724, .25891, .43467, .0087133, .85),
              (12.394, .29784, .48777, .0098122, .85)]
SCATTERED = [(1.5591, .034308, .1253, .0023735, .85), (3.3069, .079228, .18262, .0036415, .85),
             (5.4578, .12415, .2532, .0049094, .85), (7.2928, .16907, .31263, .0061774, .85),
             (8.2157, .205, .34527, .0071917, .85), (10.8, .25891, .44211, .0087133, .85),
             (12.671, .29784, .49705, .0098122, .85)]
CONCORDANT = [(.73608, .014718, .091082, .0012706, .7), (.74579, .014718, .091148, .0012706, .7),
              (.74991, .014718, .091021, .0012706, .7), (.74944, .014718, .091471, .0012706, .7),
              (.7452, .014718, .091443, .0012706, .7), (.73473, .014718, .0906, .0012706, .7)]


def table(rows, **more):
    return pd.DataFrame(rows, columns=[PB7U5, PB7U5 + ERROR, PB6U8, PB6U8 + ERROR, PB6U8 + CORRELATION]).assign(**more)


def read(tmp_path, text, name="run.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


# ── Ages ──

@pytest.mark.parametrize("age", [5, 562, 1065, 2700, 4400])
def test_an_age_gives_ratios_and_the_ratios_give_the_age(age):
    (x, y), (u, v) = wetherill(age), tera_wasserburg(age)
    assert u == pytest.approx(1 / y) and v == pytest.approx(x / y / 137.818)
    for ratio, value in ((PB7U5, x), (PB6U8, y), (U8PB6, u), (PB7PB6, v)):
        assert age_of(ratio, value) == pytest.approx(age, rel=1e-6)


def test_ages_of_impossible_ratios_are_missing():
    assert np.isnan(age_of(PB7PB6, np.array([0.01, 5, np.nan, -1]))).all()
    assert np.isnan(age_of(PB6U8, -1.2)) and np.isnan(age_of(U8PB6, 0))


def test_a_known_zircon():
    """91500 (Wiedenbeck et al. 1995): 0.17917 and 1.8502, 1065 Ma; the ratios were given with 238U/235U = 137.88."""
    assert age_of(PB6U8, 0.17917) == pytest.approx(1062.4, abs=0.4)
    assert age_of(PB7U5, 1.8502) == pytest.approx(1063.6, abs=0.4)
    assert age_of(PB7PB6, 0.07488) == pytest.approx(1065.4, abs=1.5)


# ── The points, whatever the ratios of the table ──

def test_every_pair_of_ratios_gives_the_same_points():
    full = concordia_data(table(DISCORDANT))
    x, sx, y, sy, r = (full[c].to_numpy() for c in ("x", "sx", "y", "sy", "r"))
    assert list(x) == [row[0] for row in DISCORDANT] and sx == pytest.approx([row[1] / 2 for row in DISCORDANT])
    inverse = pd.DataFrame({U8PB6: full["u"], U8PB6 + ERROR: 2 * full["su"], PB7PB6: full["v"],
                            PB7PB6 + ERROR: 2 * full["sv"], U8PB6 + CORRELATION: full["q"]})
    back = concordia_data(inverse)
    for column in full:
        assert back[column].to_numpy() == pytest.approx(full[column].to_numpy(), rel=1e-6), column


def test_the_correlation_is_found_from_the_three_errors():
    rows = table(DISCORDANT)
    full = concordia_data(rows)
    three = rows.drop(columns=PB6U8 + CORRELATION).assign(**{PB7PB6: full["v"], PB7PB6 + ERROR: 2 * full["sv"]})
    assert concordia_data(three)["r"].to_numpy() == pytest.approx(np.full(7, .85), abs=1e-6)


def test_without_correlation_the_error_of_206_238_is_taken_as_independent_of_207_206():
    found = concordia_data(table(DISCORDANT).drop(columns=PB6U8 + CORRELATION))
    assert found["r"].iloc[0] == pytest.approx((.0023735 / .11886) / (.034308 / 1.4295))
    assert found["q"].to_numpy() == pytest.approx(0, abs=1e-9) and found["given"].all()


def test_assumed_errors_are_told():
    found = concordia_data(table(DISCORDANT)[[PB7U5, PB6U8]], error_68=4, error_76=1)
    assert not found["given"].any()
    assert (found["sy"] / found["y"]).to_numpy() == pytest.approx(.02)
    assert (found["sv"] / found["v"]).to_numpy() == pytest.approx(.005)


def test_two_ratios_are_needed():
    with pytest.raises(ValueError, match="207Pb/235U"):
        concordia_data(table(DISCORDANT)[[PB6U8]])
    with pytest.raises(ValueError, match="206Pb/238U"):         # the same ratio, twice
        concordia_data(pd.DataFrame({PB7PB6: [.06], "SiO2": [50]}))


# ── Discordia and concordia age. Expected values: IsoplotR 7.2, on the same points ──

def test_the_intercepts():
    found = fit_discordia(concordia_data(table(DISCORDANT)))
    assert found.n == 7 and not found.scattered
    assert found.lower == pytest.approx(599.2, abs=.1) and found.upper == pytest.approx(2702.4, abs=.1)
    assert found.lower_error == pytest.approx(1.96 * 6.409, rel=.01)
    assert found.upper_error == pytest.approx(1.96 * 6.450, rel=.01)
    assert found.mswd == pytest.approx(.9363, abs=.001)


def test_excess_scatter_widens_the_intervals():
    found = fit_discordia(concordia_data(table(SCATTERED)))
    assert found.scattered and found.mswd == pytest.approx(4.356, abs=.005)
    assert found.lower == pytest.approx(615.15, abs=.2) and found.upper == pytest.approx(2714.8, abs=.2)
    assert found.upper_error == pytest.approx(2.571 * 13.479, rel=.01)         # Student, 5 degrees of freedom


def test_recent_lead_loss_has_an_intercept_around_zero():
    x, y = wetherill(2500)
    rows = [(x * f, .02 * x * f, y * f, .02 * y * f, .95) for f in (.3, .5, .7, .95)]
    found = fit_discordia(concordia_data(table(rows)))
    assert found.upper == pytest.approx(2500, abs=1) and found.lower == pytest.approx(0, abs=1)


def test_no_line_with_too_few_points_or_beside_the_concordia():
    assert fit_discordia(concordia_data(table(DISCORDANT[:2]))) is None
    assert fit_discordia(concordia_data(table([DISCORDANT[0]] * 4))) is None
    above = [(x, .01 * x, .5 + .01 * x, .005, .5) for x in (1, 2, 3)]
    found = fit_discordia(concordia_data(table(above)))
    assert found is None or np.isnan(found.upper)


def test_the_concordia_age():
    found = concordia_age(concordia_data(table(CONCORDANT)))
    assert found.concordant and found.n == 6
    assert found.age == pytest.approx(562.84, abs=.05) and found.age_error == pytest.approx(1.96 * 1.4903, rel=.01)
    assert found.mswd == pytest.approx(.8488, abs=.002)
    assert not concordia_age(concordia_data(table(DISCORDANT))).concordant


def test_a_single_concordant_analysis_has_an_age():
    found = concordia_age(concordia_data(table(CONCORDANT[:1])))
    assert found.concordant and found.age == pytest.approx(561.42, abs=.1)


# ── Columns ──

@pytest.mark.parametrize("header, name", [
    ("206Pb/238U", PB6U8), ("Pb206/U238", PB6U8), ("206Pb*/238U", PB6U8), ("²⁰⁶Pb/²³⁸U", PB6U8),
    ("207Pb/235U", PB7U5), ("Pb207/U235", PB7U5), ("238U/206Pb", U8PB6), ("238U/206Pb*", U8PB6),
    ("207Pb/206Pb", PB7PB6), ("207Pb*/206Pb*", PB7PB6), ("Pb207/Pb206", PB7PB6),
    ("Final Pb206/U238 mean", PB6U8), ("Final206_238", PB6U8), ("Final207_235", PB7U5), ("FInal207_206", PB7PB6),
    ("Final U238/Pb206 mean", U8PB6), ("Final238_206", U8PB6),
    ("206Pb/238U age", "206Pb/238U age"), ("206Pb/238U age (Ma)", "206Pb/238U age"), ("Final Pb206/U238 age_mean", "206Pb/238U age"),
    ("FinalAge206_238", "206Pb/238U age"), ("207Pb/206Pb (Ma)", "207Pb/206Pb age"), ("208Pb/232Th", None), ("206Pb/238U 2s", None),
    ("206Pb/204Pb", "206Pb/204Pb"), ("207Pb/204Pb", "207Pb/204Pb"),
])
def test_the_ratios_are_recognized(header, name):
    assert recognize(header) == name


def test_errors_and_correlation_of_a_published_table(tmp_path):
    data = read(tmp_path, "sample,U (ppm),207Pb/235U,207Pb/235U 2 s,206Pb/238U,206Pb/238U 2 s,rho,207Pb/206Pb,"
                          "207Pb/206Pb 2 s,206Pb/238U age (Ma),206Pb/238U age 2 s\n"
                          "A,407,0.762,0.002,0.09333,0.00020,0.79,0.05922,0.00011,575.2,1.2\n"
                          "B,193,0.764,0.003,0.09332,0.00025,0.80,0.05921,0.00013,575.1,1.4\n")
    df = data.canonical_df()
    assert df[PB7U5 + ERROR].tolist() == pytest.approx([.002, .003])
    assert df[PB6U8 + ERROR].tolist() == pytest.approx([.0002, .00025])
    assert df[PB7PB6 + ERROR].tolist() == pytest.approx([.00011, .00013])
    assert df[PB6U8 + CORRELATION].tolist() == [.79, .8] and U8PB6 + CORRELATION not in df
    assert data.companions["rho"] == (PB6U8, CORRELATION)


def test_one_sigma_and_percent(tmp_path):
    df = read(tmp_path, "Spot,207Pb/206Pb,1σ (%),207Pb/235U,1σ (%),206Pb/238U,1σ (%),ρ\n"
                        "A-1,0.36,0.5,38.9,1.4,0.78,1.3,0.98\nA-2,0.37,0.5,40.7,1.3,0.80,1.2,0.93\n").canonical_df()
    assert df[PB7PB6 + ERROR].iloc[0] == pytest.approx(2 * .36 * .005)
    assert df[PB6U8 + ERROR].iloc[0] == pytest.approx(2 * .78 * .013) and df[PB6U8 + CORRELATION].iloc[0] == .98


def test_the_correlation_of_the_inverse_ratios(tmp_path):
    data = read(tmp_path, "Sample,238U/206Pb,abs err (238/206) (2s),207Pb/206Pb,abs err (207/206) (2s),"
                          "207Pb/206Pb v 238U/206Pb err corr\nA,57.9,2.51,0.0490,0.0023,0.78\nB,55.4,2.06,0.0642,0.0040,0.2\n")
    df = data.canonical_df()
    assert df[U8PB6 + CORRELATION].tolist() == [.78, .2] and PB6U8 + CORRELATION not in df
    assert df[U8PB6 + ERROR].tolist() == [2.51, 2.06] and df[PB7PB6 + ERROR].tolist() == [.0023, .004]


def test_errors_written_before_the_ratio(tmp_path):
    df = read(tmp_path, "Sample,238U/206Pb,% err of 238U/206Pb (1s),207Pb/206Pb,% err (1s)\nA,50,2,0.05,3\nB,40,2,0.06,3\n").canonical_df()
    assert df[U8PB6 + ERROR].tolist() == pytest.approx([2, 1.6]) and df[PB7PB6 + ERROR].tolist() == pytest.approx([.003, .0036])


def test_an_iolite_export(tmp_path):
    data = read(tmp_path, "Source,Final207_235,Final207_235_Int2SE,Final207_235_Prop2SE,Final206_238,Final206_238_Int2SE,"
                          "Final206_238_Prop2SE,ErrorCorrelation_6_38vs7_35,Final238_206,Final238_206_Prop2SE,Final207_206,"
                          "Final207_206_Prop2SE,ErrorCorrelation_38_6vs7_6,FinalAge206_238\n"
                          "Z_1,0.76,0.02,0.03,0.0933,0.001,0.0015,0.4,10.718,0.17,0.0592,0.002,0.1,575\n"
                          "Z_2,0.75,0.02,0.03,0.0931,0.001,0.0015,0.5,10.741,0.17,0.0588,0.002,0.2,574\n")
    df = data.canonical_df()
    assert df[PB6U8 + ERROR].tolist() == [.0015, .0015] and df[PB7U5 + ERROR].tolist() == [.03, .03]
    assert df[PB6U8 + CORRELATION].tolist() == [.4, .5] and df[U8PB6 + CORRELATION].tolist() == [.1, .2]



@pytest.mark.parametrize("header", [
    "Final Pb206/U238 mean,Final Pb206/U238 2SE(int),Final Pb206/U238 2SE(prop),Final Pb207/U235 mean,Final Pb207/U235 2SE(int),Final Pb207/U235 2SE(prop),rho 206Pb/238U v 207Pb/235U",
    "Final Pb206/U238_mean,Final Pb206/U238_2SE(int),Final Pb206/U238_2SE(prop),Final Pb207/U235_mean,Final Pb207/U235_2SE(int),Final Pb207/U235_2SE(prop),rho 206Pb/238U v 207Pb/235U",
    "Final 206Pb/238U,Final 206Pb/238U_Int2SE,Final 206Pb/238U_Prop2SE,Final 207Pb/235U,Final 207Pb/235U_Int2SE,Final 207Pb/235U_Prop2SE,ErrorCorrelation_6_38vs7_35",
    "Final_206Pb_238U,Final_206Pb_238U_Int2SE,Final_206Pb_238U_Prop2SE,Final_207Pb_235U,Final_207Pb_235U_Int2SE,Final_207Pb_235U_Prop2SE,rho"])
def test_the_headers_of_every_iolite(tmp_path, header):
    df = read(tmp_path, f"Sample,{header}\nZ_1,0.0933,0.001,0.0015,0.76,0.02,0.03,0.4\nZ_2,0.0931,0.001,0.0015,0.75,0.02,0.03,0.5\n").canonical_df()
    assert df[PB6U8].tolist() == [.0933, .0931] and df[PB6U8 + ERROR].tolist() == [.0015, .0015] and df[PB7U5 + ERROR].tolist() == [.03, .03]
    assert df[PB6U8 + CORRELATION].tolist() == [.4, .5]


TWO_ROWS = ("Table 1. Ages of zircon,,,,,,,,,,,,\n"
            "Analysis No.,Th (ppm),U (ppm),Isotopic ratios,,,,,,,Ages (Ma),,\n"
            ",,,207Pb/206Pb,1σ,207Pb/235U,1σ,206Pb/238U,1σ,ρ,207Pb/206Pb,1σ,206Pb/238U\n"
            "Sample AB1: granite,,,,,,,,,,,,\n"
            "AB1-1,95,243,0.357,0.0042,35.63,0.54,0.724,0.0103,0.94,3736,18,3512\n"
            "AB1-2,108,431,0.348,0.0041,28.37,0.43,0.592,0.0084,0.94,3698,18,2996\n"
            "Sample AB2: gneiss,,,,,,,,,,,,\n"
            "AB2-1,74,141,0.365,0.0046,40.00,0.63,0.795,0.0117,0.93,3771,19,3771\n"
            "AB2-2,70,131,0.381,0.0047,42.34,0.65,0.806,0.0117,0.94,3836,18,3810\n")


@pytest.mark.parametrize("kind", ["csv", "xlsx"])
def test_a_header_on_two_rows_with_the_ages_under_the_same_names(tmp_path, kind):
    if kind == "csv":
        data = read(tmp_path, TWO_ROWS)
    else:
        cells = pd.read_csv(io.StringIO(TWO_ROWS), header=None)
        cells.to_excel(tmp_path / "run.xlsx", header=False, index=False)
        data = geochem.load(tmp_path / "run.xlsx")
    df = data.canonical_df(keep=["Titre de section"])
    assert df["Sample"].tolist() == ["AB1-1", "AB1-2", "AB2-1", "AB2-2"]
    assert df["U"].tolist() == [243, 431, 141, 131]
    assert df[PB7PB6].tolist() == [.357, .348, .365, .381] and df[PB6U8 + CORRELATION].tolist() == [.94, .94, .93, .94]
    assert df[PB6U8 + ERROR].iloc[0] == pytest.approx(.0206)
    assert df["Titre de section"].nunique() == 2


def test_ages_under_the_name_of_a_ratio_are_not_ratios(tmp_path):
    df = read(tmp_path, "Spot,207Pb/206Pb,2s,206Pb/238U,2s,207Pb/206Pb,2s,206Pb/238U,2s\n"
                        ",,,,,,,,\nA,,,,,1762,20,1800,30\nB,0.105,0.002,0.31,0.01,1714,20,1741,30\n"
                        "C,,,,,1700,20,1730,30\n").canonical_df()
    assert df[PB7PB6].dropna().tolist() == [.105] and df[PB6U8].dropna().tolist() == [.31]


def test_a_table_of_ratios_alone_is_enough(tmp_path):
    data = read(tmp_path, "Spot,207Pb/235U,±2σ,206Pb/238U,±2σ\nA,0.762,0.02,0.0933,0.002\nB,0.75,0.02,0.0921,0.002\n")
    assert len(data.canonical_df()) == 2


# ── Figures ──

def text_of(fig):
    return "\n".join(t.get_text() for t in fig.axes[0].texts)


@pytest.mark.parametrize("draw", [concordia_wetherill, concordia_tera_wasserburg])
def test_the_discordia_and_its_two_ages_are_drawn(draw):
    text = text_of(draw(table(DISCORDANT)))
    assert "Upper intercept = 2702 ± 13 Ma" in text and "Lower intercept = 599 ± 13 Ma" in text
    assert "MSWD = 0.94, n = 7" in text


@pytest.mark.parametrize("draw", [concordia_wetherill, concordia_tera_wasserburg])
def test_concordant_points_get_a_concordia_age(draw):
    text = text_of(draw(table(CONCORDANT)))
    assert "Concordia age = 562.8 ± 2.9 Ma" in text and "intercept" not in text


def test_the_calculation_can_be_chosen():
    assert "Concordia age" in text_of(concordia_wetherill(table(DISCORDANT), fit="concordia"))
    assert "not concordant" in text_of(concordia_wetherill(table(DISCORDANT), fit="concordia"))
    assert "intercept" in text_of(concordia_wetherill(table(CONCORDANT), fit="discordia"))
    assert not any(w in text_of(concordia_wetherill(table(DISCORDANT), fit=None)) for w in ("intercept", "Concordia age"))


def test_a_cluster_does_not_get_a_meaningless_discordia():
    """Points around 560 Ma that differ by more than their errors: a line through them would give any age."""
    ages = [555, 558, 560, 563, 566, 561]
    rows = [(x, .008 * x, y, .003 * y, .5) for x, y in (map(float, wetherill(age)) for age in ages)]
    assert "Concordia age = 56" in text_of(concordia_wetherill(table(rows))) and "excess scatter" in text_of(concordia_wetherill(table(rows)))
    beside = [(x * (1.05 if i % 2 else 1.03), ex, y, ey, r) for i, (x, ex, y, ey, r) in enumerate(rows)]
    assert "No age: not concordant, and no clear line" in text_of(concordia_wetherill(table(beside)))
    assert "MSWD" in text_of(concordia_wetherill(table(beside), fit="discordia"))


def test_long_names_stay_in_the_figure():
    fig = concordia_wetherill(table(DISCORDANT, Unit="Sample AB1: potassium-rich trondhjemitic gneiss of the north"), group_col="Unit", by_group=True)
    assert "Sample AB1: potassium-rich t…: 599" in text_of(fig)


def test_common_lead_is_read_on_the_inverse_diagram():
    """Lead of today (0.85) mixed with that of a mineral of 30 Ma: the line leaves the concordia at 30 Ma."""
    u0, v0 = map(float, tera_wasserburg(30))
    rows = [{U8PB6: u0 * f, U8PB6 + ERROR: .02 * u0 * f, PB7PB6: .85 + (v0 - .85) * f, PB7PB6 + ERROR: .01} for f in (.2, .4, .6, .8, .95)]
    text = text_of(concordia_tera_wasserburg(pd.DataFrame(rows)))
    assert "Lower intercept = 30.0" in text and "Common" in text and "0.850" in text and "Upper" not in text


def test_one_line_for_each_group():
    both = pd.concat([table(DISCORDANT, Unit="A"), table(CONCORDANT, Unit="B")], ignore_index=True)
    fig = concordia_wetherill(both, group_col="Unit", by_group=True)
    text = text_of(fig)
    assert "A: 599 ± 13 and 2702 ± 13 Ma" in text and "B: 562.8 ± 2.9 Ma" in text
    assert [line.get_gid() for line in fig.axes[0].lines if "group" in (line.get_gid() or "")] == ["group:A"]
    assert {t.get_text() for t in fig.axes[0].get_legend().get_texts()} == {"A", "B"}


def test_each_point_has_its_ellipse():
    fig = concordia_wetherill(table(DISCORDANT))
    (ellipses,) = [c for c in fig.axes[0].collections if hasattr(c, "_ellipses_of")]
    outline = ellipses.get_paths()[0].vertices
    # 95 % of a law of two variables: 2.45σ on each side
    assert np.ptp(outline[:, 0]) / 2 == pytest.approx(2.4477 * .034308 / 2, rel=.01)
    assert np.ptp(outline[:, 1]) / 2 == pytest.approx(2.4477 * .0023735 / 2, rel=.01)
    assert len(ellipses.get_paths()) == 7


def test_the_ellipse_has_the_color_of_its_point():
    from matplotlib.colors import to_hex
    fig = geochem.customize(concordia_wetherill(table(CONCORDANT, Unit=["A", "B"] * 3), group_col="Unit"),
                            group_styles={"A": {"color": "#ff0000"}}, point_styles={"B": {0: {"color": "#00ff00"}}})
    ellipses = [c for c in fig.axes[0].collections if hasattr(c, "_ellipses_of")]
    colors = [[to_hex(color) for color in c.get_edgecolor()] for c in ellipses]
    assert set(colors[0]) == {"#ff0000"} and colors[1][0] == "#00ff00" and colors[1][1] not in ("#ff0000", "#00ff00")


def test_the_curve_carries_round_ages():
    labels = {t.get_text() for t in concordia_wetherill(table(DISCORDANT)).axes[0].texts}
    assert {"1000", "2000"} <= labels or {"1000", "1500", "2000", "2500"} <= labels
    assert len([t for t in labels if t.isdigit()]) >= 4


def test_nothing_to_draw_is_told():
    with pytest.raises(ValueError, match="206Pb/238U"):
        concordia_wetherill(pd.DataFrame({"SiO2": [50.0]}))
    with pytest.raises(ValueError, match="No analysis"):
        concordia_wetherill(table([(np.nan,) * 5] * 2))


def test_the_catalog_has_both():
    assert DIAGRAMS[WETHERILL][0] is concordia_wetherill and DIAGRAMS[TW][0] is concordia_tera_wasserburg
