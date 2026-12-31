"""Zircon headers cut over several rows, an error under each value, units in a column of their own. Values are invented."""
import numpy as np
import pandas as pd
import pytest

import geochem

# ── The table of an ion probe, as SQUID and the papers that use it write it ──────

SHRIMP = [
    ["Summary of SHRIMP zircon results"] + [None] * 25,
    [None] * 11 + ["Radiogenic Ratios"] + [None] * 8 + ["Age (Ma)"] + [None] * 5,
    [None] * 7 + ["Total", None, None, None, "(1)"] + [None] * 6 + ["(2)", None, "(1)", None, "(2)", None, "(1)", None],
    ["Grain.", "U", "Th", "Th/U", "206Pb*", "204Pb/", "f206", "238U/", None, "207Pb/", None, "207Pb/", None, "207Pb/", None, "206Pb/", None, None,
     "206Pb/", None, "206Pb/", None, "206Pb/", None, "207Pb/", None],
    ["spot", "(ppm)", "(ppm)", None, "(ppm)", "206Pb", "%", "206Pb", "±%", "206Pb", "±%", "206Pb", "±%", "235U", "±%", "238U", "±%", "r",
     "238U", "±%", "238U", "±", "238U", "±", "206Pb", "±"],
    ["1.1", 110, 85, 0.77, 7.7, 0.00012, 0.22, 12.0, 1.9, 0.0593, 1.6, 0.0575, 2.6, 0.659, 3.2, 0.0831, 1.9, 0.59, 0.0832, 0.6, 515, 10, 516, 11, 511, 55],
    ["2.1", 84, 73, 0.87, 6.1, 0.00001, "-", 11.8, 2.5, 0.0580, 1.7, 0.0579, 3.7, 0.676, 4.5, 0.0846, 2.5, 0.56, 0.0847, 0.8, 524, 13, 525, 14, 526, 80],
    ["3.1", 95, 65, 0.68, 6.7, 0.00006, 0.10, 12.2, 3.4, 0.0582, 1.6, 0.0572, 3.0, 0.645, 4.6, 0.0818, 3.5, 0.76, 0.0819, 1.1, 507, 17, 508, 18, 499, 66],
]


@pytest.fixture
def shrimp(tmp_path):
    path = tmp_path / "shrimp.xlsx"
    pd.DataFrame(SHRIMP).to_excel(path, header=False, index=False)
    return geochem.load(path)


def test_the_names_cut_over_two_rows_are_whole_again(shrimp):
    df = shrimp.canonical_df()
    assert list(df["Sample"].astype(str)) == ["1.1", "2.1", "3.1"]
    assert list(df["U"]) == [110, 84, 95] and list(df["Th"]) == [85, 73, 65]
    assert list(df["206Pb/238U"]) == [0.0831, 0.0846, 0.0818]
    assert list(df["207Pb/235U"]) == [0.659, 0.676, 0.645]


def test_the_lead_corrected_goes_before_the_total(shrimp):
    assert list(shrimp.canonical_df()["207Pb/206Pb"]) == [0.0575, 0.0579, 0.0572]


def test_radiogenic_lead_is_not_the_lead_of_the_zircon(shrimp):
    assert not {"Pb", "F"} & set(shrimp.canonical_df())      # nor is f206 fluorine


def test_the_ratios_under_ages_are_ages(shrimp):
    df = shrimp.canonical_df()
    assert list(df["206Pb/238U age"]) == [515, 524, 507] and list(df["207Pb/206Pb age"]) == [511, 526, 499]


def test_the_errors_go_with_what_is_before_them(shrimp):
    df = shrimp.canonical_df()
    assert df["206Pb/238U 2σ"].tolist() == pytest.approx([2 * 0.0831 * 0.019, 2 * 0.0846 * 0.025, 2 * 0.0818 * 0.035])
    assert df["206Pb/238U age 2σ"].tolist() == [20, 26, 34]
    assert df["206Pb/238U ρ"].tolist() == [0.59, 0.56, 0.76]


def test_the_same_table_in_csv(tmp_path):
    path = tmp_path / "shrimp.csv"
    pd.DataFrame(SHRIMP).to_csv(path, header=False, index=False)
    df = geochem.load(path).canonical_df()
    assert list(df["206Pb/238U age"]) == [515, 524, 507] and list(df["206Pb/238U"]) == [0.0831, 0.0846, 0.0818]


# ── An error under each value ───────────────────────────────────────────────────

def read(tmp_path, text):
    path = tmp_path / "t.csv"
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


def test_a_column_says_which_line_is_the_error(tmp_path):
    data = read(tmp_path, "Name,Depth (cm),Kind,Zr (ppm),206Pb/204Pb,207Pb/204Pb\n"
                          "V0,0,Mean,100,18.37,15.61\nV0,0,StdErr (abs),2,0.0004,0.0005\n"
                          "V50,50,Mean,120,18.41,15.60\nV50,50,StdErr (abs),3,0.0003,0.0004\n"
                          "V80,80,Mean,140,18.44,15.62\nV80,80,StdErr (abs),4,0.0002,0.0006\n")
    df = data.canonical_df()
    assert list(df["Zr"]) == [100, 120, 140] and list(df["206Pb/204Pb"]) == [18.37, 18.41, 18.44]
    assert list(data.errors()["Zr"]) == [2, 3, 4]
    assert data.lines == [2, 4, 6]
    assert any("sous chaque valeur" in note for note in data.notes)


@pytest.mark.parametrize("names", [["±"] * 3, ["2σ"] * 3, [f"{s} 2σ" for s in ("AB-1", "AB-2", "AB-3")], [f"{s}_2SD" for s in ("AB-1", "AB-2", "AB-3")]])
def test_the_name_of_the_line_says_that_it_is_the_error(tmp_path, names):
    rows = [(f"AB-{i + 1}", 100 + i, 50 + i, 20 + i, names[i], 4, 2, 1) for i in range(3)]
    data = read(tmp_path, "Sample,Zr (ppm),Rb (ppm),Y (ppm)\n" + "".join(f"{a},{b},{c},{d}\n{e},{f},{g},{h}\n" for a, b, c, d, e, f, g, h in rows))
    df = data.canonical_df()
    assert list(df["Sample"]) == ["AB-1", "AB-2", "AB-3"] and list(df["Zr"]) == [100, 101, 102]
    assert list(data.errors()["Zr"]) == ([4, 4, 4] if names[0] == "±" else [2, 2, 2])


def test_relative_errors_stay_relative(tmp_path):
    data = read(tmp_path, "Sample,Zr (ppm),Rb (ppm),Y (ppm)\nA,200,50,20\nRSD %,5,2,1\nB,100,60,30\nRSD %,5,2,1\n")
    assert list(data.canonical_df()["Zr"]) == [200, 100] and list(data.errors()["Zr"]) == [10, 5]


def test_the_number_of_analyses_is_not_an_analysis(tmp_path):
    data = read(tmp_path, "Sample,Stat,SiO2 (wt%),MgO (wt%),CaO (wt%)\nA,Average,50,8,10\nA,SD,0.5,0.1,0.2\nA,N,12,12,12\nB,Average,52,7,9\nB,SD,0.4,0.2,0.3\nB,N,10,10,10\n")
    assert list(data.canonical_df()["SiO2"]) == [50, 52] and list(data.errors()["SiO2"]) == [0.5, 0.4]


def test_the_column_that_says_it_may_have_no_name(tmp_path):
    data = read(tmp_path, "Sample,Phase,,Li,B,V\n,,,ppm,ppm,ppm\nA,ill,Av.,70,152,292\n,,SD,40,78,75\nB,ill,Av.,71,145,297\n,,SD,42,31,62\n")
    assert list(data.canonical_df()["Sample"]) == ["A", "B"] and list(data.canonical_df()["B"]) == [152, 145]
    assert list(data.errors()["Li"]) == [40, 42]


def test_an_error_in_the_next_column_when_samples_are_in_columns(tmp_path):
    data = read(tmp_path, "Element,A,±,B,±\nZr (ppm),100,2,120,3\nRb (ppm),50,1,60,2\nY (ppm),20,1,22,1\nNb (ppm),5,1,6,1\n")
    df = data.canonical_df()
    assert list(df["Sample"]) == ["A", "B"] and list(df["Zr"]) == [100, 120] and list(data.errors()["Zr"]) == [2, 3]


def test_the_mean_at_the_foot_of_a_table_is_no_alternation(tmp_path):
    data = read(tmp_path, "Sample,Zr (ppm),Rb (ppm),Y (ppm)\nA,100,50,20\nB,110,55,21\nC,120,60,22\nMean,110,55,21\nSD,10,5,1\n")
    assert list(data.canonical_df()["Zr"]) == [100, 110, 120] and not any("sous chaque valeur" in n for n in data.notes)


def test_samples_named_like_an_error_stay(tmp_path):
    data = read(tmp_path, "Sample,Zr (ppm),Rb (ppm),Y (ppm)\nKB-1S,100,50,20\nKB-2S,110,55,21\nKC-1S,120,60,22\nKC-2S,130,62,24\n")
    assert len(data.canonical_df()) == 4
    data = read(tmp_path, "Sample,Zr (ppm),Rb (ppm),Y (ppm)\nKB,100,50,20\nKB_1S,110,55,21\nKC,120,60,22\nKC_1S,130,62,24\n")
    assert len(data.canonical_df()) == 4                     # as large as the values: other samples


# ── Units in a column of their own ──────────────────────────────────────────────

def test_a_unit_beside_the_name_of_each_element(tmp_path):
    """Samples in columns, the units anywhere before or after them."""
    for header, rows in (("Element,Unit,A,B", ("SiO2,wt%,50,52", "MgO,wt%,8,7", "Au,ppb,3,4", "Zr,ppm,100,110")),
                         ("Element,Method,Unit,A,B", ("SiO2,XRF,wt%,50,52", "MgO,XRF,wt%,8,7", "Au,FA,ppb,3,4", "Zr,ICP,ppm,100,110")),
                         ("Element,A,B,Units", ("SiO2,50,52,wt%", "MgO,8,7,wt%", "Au,3,4,ppb", "Zr,100,110,ppm"))):
        df = read(tmp_path, "\n".join((header, *rows)) + "\n").canonical_df()
        assert list(df["Sample"]) == ["A", "B"], header
        assert list(df["SiO2"]) == [50, 52] and list(df["Au"]) == [0.003, 0.004] and list(df["Zr"]) == [100, 110], header


def test_one_unit_for_the_whole_line(tmp_path):
    df = read(tmp_path, "Sample,Units,Au,Zr,Ag\nA,ppb,3,5000,20\nB,ppb,4,6000,30\nC,ppm,0.005,7,0.04\n").canonical_df()
    assert df["Au"].tolist() == pytest.approx([0.003, 0.004, 0.005])
    assert df["Zr"].tolist() == pytest.approx([5, 6, 7])


def test_the_unit_of_the_line_leaves_the_columns_that_have_theirs(tmp_path):
    df = read(tmp_path, "Sample,Unit,SiO2 (wt%),Zr,Au,Ba\nA,ppb,50,5000,3,1000\nB,ppb,52,6000,4,2000\n").canonical_df()
    assert list(df["SiO2"]) == [50, 52] and df["Zr"].tolist() == pytest.approx([5, 6])


def test_a_unit_after_each_value(tmp_path):
    for header in ("Sample,As,Unit,Pb,Unit,Hg,Unit", "Sample,As,As_unit,Pb,Pb_unit,Hg,Hg_unit"):
        data = read(tmp_path, f"{header}\nA,12,mg/kg,0.01,%,150,ug/kg\nB,14,mg/kg,0.02,%,250,ug/kg\n")
        df = data.canonical_df()
        assert df["As"].tolist() == [12, 14] and df["Pb"].tolist() == pytest.approx([100, 200]) and df["Hg"].tolist() == pytest.approx([0.15, 0.25]), header


def test_what_is_under_a_limit_stays_so_in_another_unit(tmp_path):
    data = read(tmp_path, "Sample,Unit,Au,Zr,Ag\nA,ppb,<3,5000,20\nB,ppb,4,6000,30\nC,ppm,<0.005,7,0.04\n")
    assert data.canonical_df()["Au"].tolist() == pytest.approx([0.0015, 0.004, 0.0025])


def test_a_column_of_words_named_unit_is_not_one_of_units(tmp_path):
    data = read(tmp_path, "Sample,Unit,Zr (ppm),Rb (ppm),Y (ppm)\nA,Upper granite,100,50,20\nB,Lower granite,110,55,21\n")
    assert "Unit" in data.df and np.allclose(data.canonical_df()["Zr"], [100, 110])
