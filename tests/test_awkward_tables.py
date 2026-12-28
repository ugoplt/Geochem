"""Tables that are not made of numbers only. The values are invented."""
import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.diagrams.stats import scatter_matrix
from geochem.hafnium import hafnium


def loaded(tmp_path, text):
    path = tmp_path / "table.csv"
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


@pytest.mark.parametrize("cell, value", [("12.3 ± 0.4", 12.3), ("12.3±0.4", 12.3), ("0.0 ¬± 1.09", 0), ("5 Â± 1", 5), ("7.5 +/- 0.2", 7.5), ("< 3 ± 1", 1.5), ("± 0.4", None)])
def test_a_value_and_its_error_in_one_cell(tmp_path, cell, value):
    df = loaded(tmp_path, f"Sample,Ag ppm,Cu ppm\na,{cell},3\nb,{cell},4\nc,2,5\n").canonical_df()
    assert df["Ag"].iloc[0] == value if value is not None else np.isnan(df["Ag"].iloc[0])


def test_a_column_of_sentences_is_no_element(tmp_path):
    data = loaded(tmp_path, 'ID,Copper,In,SiO2,Zn ppm\n1,"known since 1902, in veins",in the north,50,n.d.\n2,unknown,in the south,52,n.d.\n3,"probably, see map",in the west,53,n.d.\n')
    assert {c.canonical for c in data.columns} >= {"SiO2", "Zn"} and not {"Cu", "In"} & {c.canonical for c in data.columns}


def test_age_given_to_the_grain_and_ratio_at_this_age(tmp_path):
    data = loaded(tmp_path, "Sample_ID,Assigned_Age,Hf176Hf177,Hf176Hf177UncAbs,Lu176Hf177,176Hf_177Hf_T,eHf,eHf_2sigma\n"
                            "a,1486,0.281774,0.000023,0.00102,0.281746,-3.3,0.8\nb,1693,0.281772,0.000023,0.000216,0.281765,2.1,0.8\n")
    assert recognize("Assigned_Age") == "Best age" and "176Hf/177Hf" in data.initial
    out = hafnium(data.canonical_df(), initial=data.initial)
    assert out["value"].tolist() == pytest.approx([-3.3, 2.1], abs=0.2)


def test_scatter_matrix_of_elements_never_measured_together():
    n = np.arange(1, 9.)
    df = pd.DataFrame({"Au": np.r_[10 ** (n / 2), [np.nan] * 8], "Cu": np.r_[[np.nan] * 8, 10 ** (n / 2)], "Zn": np.r_[n, n]})
    scatter_matrix(df, elements=["Au", "Cu", "Zn"]).canvas.draw()


def test_the_name_of_a_header_is_looked_for_once():
    recognize("Une colonne sans rapport")
    before = recognize.cache_info().hits
    recognize("Une colonne sans rapport")
    assert recognize.cache_info().hits == before + 1


@pytest.mark.parametrize("header, name", [
    ("4corr_206_238", "206Pb/238U"), ("4corr_207_235", "207Pb/235U"), ("4corr_238_206", "238U/206Pb"), ("Total_207_206", "207Pb/206Pb"), ("Total_238_206", "238U/206Pb"),
    ("Total 238U/206Pb", "238U/206Pb"), ("Total 238 /206", "238U/206Pb"), ("4-corr 206Pb*/238U", "206Pb/238U"), ("204corr 207*/235", "207Pb/235U"), ("207corr 206Pb/238U", "206Pb/238U"),
    ("4corr_206_238_pct_err", None), ("4corr_pct_comm_206", None), ("4corr_238_206_1s_pct_err", None), ("TotalHf", None), ("TotAlk_LT", None), ("Totals", "Total"), ("Total (wt%)", "Total")])
def test_ratios_of_an_ion_probe(header, name):
    assert recognize(header) == name


def test_ratios_of_an_ion_probe_with_their_errors(tmp_path):
    data = loaded(tmp_path, "Sample,207_206_Age_Ma,Age_1s_err_Ma,Total_238_206,238_206_pct_err,Total_207_206,207_206_pct_err,4corr_238_206,4corr_238_206_1s_pct_err,"
                            "4corr_207_206,4corr_207_206_1s_pct_err,4corr_207_235,4corr_207_235_1s_pct_err,4corr_206_238,4corr_206_238_1s_pct_err,err_corr\n"
                            'a,"1,571",56,3.66,6,0.11,2,3.7,5,0.1,3,3.62,7,0.27,5,0.9\nb,"1,578",89,3.7,3,0.12,2,3.8,3,0.1,5,3.54,5.6,0.26,3,0.52\n')
    df = data.canonical_df()
    assert df["238U/206Pb"].tolist() == [3.7, 3.8] and df["207Pb/206Pb"].tolist() == [.1, .1]                 # not the total ones
    assert df["206Pb/238U 2σ"].tolist() == pytest.approx([.027, .0156]) and df["207Pb/206Pb age 2σ"].tolist() == [112, 178]
    assert df["206Pb/238U ρ"].tolist() == [.9, .52]


def test_the_error_beside_a_total_ratio(tmp_path):
    df = loaded(tmp_path, "Sample,Total_238_206,238_206_1s_pct_err,Total_207_206,207_206_1s_pct_err\na,4,5,0.1,2\nb,5,5,0.2,2\n").canonical_df()
    assert df["238U/206Pb 2σ"].tolist() == pytest.approx([.4, .5]) and df["207Pb/206Pb 2σ"].tolist() == pytest.approx([.004, .008])


PROSE = ("Smith (2010),\"Smith, Ann, 2010, Geology of the {} copper deposits in the northern hills, or what is known of them after fifty years of drilling and mapping "
         "by several companies, with a note on arsenic: Journal {}, p. {}\",Somewhere")


def test_a_list_of_references_is_no_table_of_analyses(tmp_path):
    text = "Short reference,Reference,State\n" + "\n".join(PROSE.format(f"district {i}", i, 3 * i) for i in range(30))
    assert not [c.canonical for c in loaded(tmp_path, text).columns if c.group not in ("metadata", "unknown")]


def test_a_table_cut_by_spaces_still_is(tmp_path):
    names = " ".join(f"mass{i}" for i in range(12))
    data = loaded(tmp_path, f"SiO2 TiO2 MgO CaO {names}\n50 1 7 9 {'1 ' * 12}\n52 1 6 8 {'2 ' * 12}\n")
    assert {"SiO2", "TiO2", "MgO", "CaO"} <= {c.canonical for c in data.columns}


def test_monazite_is_no_rock():
    from geochem.diagrams.fertility import is_mineral
    df = pd.DataFrame({"La": [130000.] * 3, "Ce": [217000.] * 3, "Nd": [110000.] * 3, "P2O5": [29.8] * 3, "SiO2": [1.9] * 3, "CaO": [.3] * 3})
    assert is_mineral(df) and not is_mineral(df.assign(La=5000., Ce=9000., Nd=3000., SiO2=40.))
