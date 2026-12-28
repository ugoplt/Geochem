"""Headers of the tables that geological surveys publish. The values are invented."""
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.units import split_unit


def loaded(tmp_path, header, *rows):
    path = tmp_path / "survey.csv"
    path.write_text("\n".join([header, *rows]), encoding="utf-8")
    return geochem.load(path)


@pytest.mark.parametrize("header, name, unit", [
    ("SiO2_%_ME_XRF26", "SiO2", "wt%"), ("Fe2O3_%_ME_ICP06", "Fe2O3", "wt%"), ("Ba_ppm_ME_MS81", "Ba", "ppm"), ("As_ppm_ME_MS42L", "As", "ppm"),
    ("Li_ppm_ME_4ACD81", "Li", "ppm"), ("Pt_ppb_PGM_MS25NS", "Pt", "ppb"), ("Dy_ppm_MS61L_REE", "Dy", "ppm"), ("Au_ppm_Au_AA23", "Au", "ppm"),
    ("Total_%_TOT_ICP06", "Total", "wt%"), ("LOI 1000_%_OA_GRA05", "LOI", "wt%"), ("Zn_%_Zn_OG62", "Zn", "wt%"), ("Ce_%_Ce_OGREE", "Ce", "wt%"),
    ("U_%_ME_XRF15b", "U", "wt%"), ("Al2O3_pct_XRF", "Al2O3", "wt%"), ("Zn_ppm_ICPMS", "Zn", "ppm"), ("La_ppm_INAA", "La", "ppm")])
def test_the_code_of_the_method_after_the_unit(header, name, unit):
    assert recognize(header) == name and split_unit(header)[1] == unit


@pytest.mark.parametrize("header", ["Sr_ppm_error", "Sr_ppm_LOD", "Sr_ppm_2SE", "Sr_ppm_ms_2SE"])
def test_an_error_or_a_limit_is_no_method(header):
    assert recognize(header) is None


@pytest.mark.parametrize("header, name", [
    ("207Pb_235Uc_Ratio  ", "207Pb/235U"), ("206Pb_238U_Ratio", "206Pb/238U"), ("207Pb_206Pb_Ratio", "207Pb/206Pb"), ("238U_206Pb_ratio", "238U/206Pb"),
    ("207Pb_235Uc_Age", "207Pb/235U age"), ("U_Th_ratio", None), ("204Pbcorr_238U_206Pb_Ratio", "238U/206Pb"), ("Pb204CorrPb207U235", "207Pb/235U"),
    ("204Pbcorr_207Pb_235U_Ratio_Unc_1sig_perc", None), ("Pb207CorrPb206U238Age", "206Pb/238U age"), ("207Pbcorr_206Pb_238U_Age", "206Pb/238U age"),
    ("Pb204CorrPb207Pb206AgeUnc1S", None), ("Preferred_SHRIMP_Age", "Best age"), ("207Pb_206Pb_Ratio_Unc_1sig_abs", None)])
def test_ratios_of_dating_with_underscores(header, name):
    assert recognize(header) == name


def test_errors_and_correlations_of_a_dating_table(tmp_path):
    data = loaded(tmp_path, "Sample,U_conc_ppm,207Pb_235U_Ratio,207Pb_235U_Ratio_Unc_1sig_abs,206Pb_238U_Ratio,206Pb_238U_Unc_1sig,Error_Correlation,"
                  "207Pb_206Pb_Ratio,207Pb_206Pb_Ratio_Unc_1sig_abs,206Pb_238U_Age,206Pb_238U_Age_Unc_1sig",
                  "a,92,0.2140,0.0215,0.0287,0.0004,0.04,0.05393,0.00545,182.9,2.8", "a,99,0.2204,0.0105,0.0307,0.0007,0.15,0.05194,0.00259,195.4,4.5")
    df = data.canonical_df()
    assert df["206Pb/238U 2σ"].tolist() == pytest.approx([.0008, .0014]) and df["207Pb/235U 2σ"].tolist() == pytest.approx([.043, .021])
    assert df["207Pb/206Pb 2σ"].tolist() == pytest.approx([.0109, .00518]) and df["206Pb/238U age 2σ"].tolist() == pytest.approx([5.6, 9])
    assert df["206Pb/238U ρ"].tolist() == [.04, .15]


def test_each_correlation_goes_with_its_diagram(tmp_path):
    data = loaded(tmp_path, "Sample_ID ,U ,U238Pb206 ,U238Pb206Unc ,Pb207Pb206 ,Pb207Pb206Unc ,RHOTeraWasserburg ,Pb207U235,Pb207U235Unc,Pb206U238,Pb206U238Unc,RHOWetherill",
                  "a,9,1.477,0.029,0.399,0.013,0.46,37.334,0.745,0.678,0.013,0.61", "a,28,1.809,0.028,0.28,0.007,0.45,21.5,0.306,0.555,0.008,0.65")
    df = data.canonical_df()
    assert df["206Pb/238U ρ"].tolist() == [.61, .65] and df["238U/206Pb ρ"].tolist() == [.46, .45]
    assert {"206Pb/238U 2σ", "207Pb/235U 2σ", "238U/206Pb 2σ", "207Pb/206Pb 2σ"} <= set(df)


def test_descriptions_in_prose_are_not_indium_and_arsenic(tmp_path):
    data = loaded(tmp_path, "Thin_section_ID,Description,Zone", 'A-1,"Quartz-rich rock, fine-grained",one', 'A-2,"As above, but in thin planes with quartz In veins, as in A-1, as seen in others",one',
                  'A-3,"Tuff, probably",two')
    assert not {"In", "As"} & {c.canonical for c in data.columns} and [str(c) for c in data.df.columns] == ["Thin_section_ID", "Description", "Zone"]


def test_errors_in_percent_that_do_not_say_it_stay_out(tmp_path):
    data = loaded(tmp_path, "Sample,206Pb/238U,1s,207Pb/235U,1s", "a,0.0287,1.4,0.214,2.1", "a,0.0307,1.1,0.2204,1.9")
    assert not [c for c in data.canonical_df() if "σ" in c]


METHODS = ("Sample,SiO2_%_ME_XRF26,MgO_%_ME_XRF26,SiO2_%_ME_ICP06,MgO_%_ME_ICP06,Zn_ppm_ME_MS61,Zn_%_Zn_OG62",
           "a,,,50.1,7.2,85,", "b,,,51.3,6.9,90,", "c,,,49.8,8.1,110,", "d,71.2,0.4,,,>10000,2.35", "e,68.9,0.9,68.5,1.1,60,")


def test_one_method_fills_the_gaps_of_another(tmp_path):
    data = loaded(tmp_path, *METHODS)
    df = data.canonical_df()
    assert df["SiO2"].tolist() == [50.1, 51.3, 49.8, 71.2, 68.5] and df["MgO"].tolist() == [7.2, 6.9, 8.1, .4, 1.1]
    assert df["Zn"].tolist() == [85, 90, 110, 23500, 60]                 # above what the first method can measure
    assert data.fillers == {"SiO2_%_ME_XRF26": "SiO2_%_ME_ICP06", "MgO_%_ME_XRF26": "MgO_%_ME_ICP06", "Zn_%_Zn_OG62": "Zn_ppm_ME_MS61"}
    assert any("méthode" in n for n in data.notes)


def test_a_chosen_column_stays_alone(tmp_path):
    df = loaded(tmp_path, *METHODS).read_as({"SiO2_%_ME_XRF26": "SiO2"}).canonical_df()
    assert df["SiO2"].dropna().tolist() == [71.2, 68.9]


def test_two_columns_without_a_method_are_not_mixed(tmp_path):
    data = loaded(tmp_path, "Sample,Sr (ppm),Sr ppm,Rb", "a,300,,20", "b,310,,21", "c,,410,22")
    assert data.canonical_df()["Sr"].notna().sum() == 2 and not data.fillers


def test_a_shrimp_table(tmp_path):
    data = loaded(tmp_path, "Sample,Pb207CorrPb206U238Age,Pb207CorrPb206U238AgeUnc,238U_206Pb_Ratio,238U_206Pb_Ratio_Unc_1sig_perc,207Pb_206Pb_Ratio,207Pb_206Pb_Ratio_Unc_1sig_perc",
                  "a,1450,12,3.96,0.8,0.0911,1.2", "a,1462,10,3.93,0.7,0.0915,1.1")
    df = data.canonical_df()
    assert df["206Pb/238U age 2σ"].tolist() == [24, 20]
    assert df["238U/206Pb 2σ"].tolist() == pytest.approx([.06336, .05502]) and df["207Pb/206Pb 2σ"].tolist() == pytest.approx([.0021864, .002013])


def test_a_wide_table_opens_quickly(tmp_path):
    import time
    names = ("La", "Ce", "Nd", "Sm", "Eu", "Gd", "Dy", "Er", "Yb", "Lu", "Y", "Zr", "Nb", "Ba", "Sr", "Rb", "Th", "U", "Cr", "V")
    codes = ("ME_MS81", "ME_MS61L", "ME_XRF05", "ME_MS82", "ME_MS42")
    header = ",".join(["Sample", *(f"{n}_ppm_{c}" for c in codes for n in names)])
    rows = [",".join([f"s{i}", *(str(10 + i % 7) if k // 20 == i % 5 else "" for k in range(100))]) for i in range(400)]
    start = time.perf_counter()
    df = loaded(tmp_path, header, *rows).canonical_df()
    assert df[list(names)].notna().all().all() and time.perf_counter() - start < 5


# ── Waters and marks of what is missing ─────────────────────────────────────────

@pytest.mark.parametrize("header, name, unit", [
    ("Ca_mgL", "Ca", "mg/L"), ("Alk_HCO3_mgL", "HCO3", "mg/L"), ("Hg_ngL", "Hg", "ng/L"), ("As_ugL", "As", "µg/L"), ("As_T_mgL", "As", "mg/L"),
    ("SO4_mgL", "SO4", "mg/L"), ("Zn µgL", "Zn", "µg/L")])
def test_units_of_waters_without_a_slash(header, name, unit):
    assert (recognize(header), split_unit(header)[1]) == (name, unit)


@pytest.mark.parametrize("header", ["U_As_T_mgL", "U_Hg_ngL", "U_Ca_mgL"])
def test_unfiltered_arsenic_is_not_uranium(header):
    assert recognize(header) is None


@pytest.mark.parametrize("header", ["Cond_µScm", "FCond_µScm", "Specific conductance (µS/cm)", "Sp. Cond. (uS/cm)", "EC (µS/cm)"])
def test_conductivity(header):
    assert recognize(header) == "EC"


def test_the_middle_of_an_interval():
    assert recognize("Midpoint_depth") == "Depth"


def test_old_mac_line_ends(tmp_path):
    path = tmp_path / "mac.csv"
    path.write_bytes(b"Sample,SiO2,MgO,CaO\ra,50,8,10\rb,52,7,9\r")
    assert geochem.load(path).canonical_df()["SiO2"].tolist() == [50, 52]


def test_9999_and_minus_the_limit(tmp_path):
    """The USGS writes -9999 for what is missing, and -0.1 for "<0.1"."""
    data = loaded(tmp_path, "Sample,LAT,LONG,Ca_mgL,F_mgL,Br_mgL,Zn_mgL", "a,44.9,-115.2,4.33,-0.1,-0.05,-9999", "b,44.8,-115.4,14.8,-0.1,0.2,0.003",
                  "c,44.7,-115.3,-9999,0.3,-0.05,-0.001", "d,44.7,-9999,5.1,0.2,-0.05,0.002")
    df = data.canonical_df()
    assert df["Ca"].isna().tolist() == [False, False, True, False] and df["Zn"].isna().tolist() == [True, False, False, False]
    assert df["F"].tolist() == [.05, .05, .3, .2] and df["Br"].tolist() == pytest.approx([.025, .2, .025, .025]) and df["Zn"][2] == .0005
    assert df["Longitude"].tolist()[:3] == [-115.2, -115.4, -115.3] and pd.isna(df["Longitude"][3])
    assert any("-9999" in n for n in data.notes) and any("négati" in n for n in data.notes)


def test_noise_around_zero_stays(tmp_path):
    """A probe gives small negative values, all different: they are no limits."""
    data = loaded(tmp_path, "Point,SiO2,MgO,K2O", "a,50,8,-0.011", "b,51,7,0.004", "c,50,8,-0.007", "d,51,7,-0.002")
    assert data.canonical_df()["K2O"].tolist() == [-.011, .004, -.007, -.002]


def test_the_method_after_by(tmp_path):
    data = loaded(tmp_path, "Sample,Hg_by_CVAA,Al_by_fusion,Na_by_multi-acid,P_by_fusion,P_by_multi-acid", "a,0.02,7.1,2.2,900,", "b,0.03,6.9,2.1,,850")
    assert [recognize(h) for h in ("Hg_by_CVAA", "Na_by_multi-acid", "Zn by ICP-MS", "Fe2O3 by XRF")] == ["Hg", "Na", "Zn", "Fe2O3"]
    assert any("sans unité" in n and "Al_by_fusion" in n for n in data.notes)
