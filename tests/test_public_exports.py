"""Headers met in public files (USGS, Zenodo) that were left aside, or taken for another element. Values are invented."""
import pytest

import geochem
from geochem.aliases import recognize
from geochem.units import split_unit


def load(tmp_path, text):
    path = tmp_path / "t.csv"
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


@pytest.mark.parametrize("header, element, unit", [
    # the method after the unit, as the USGS writes it
    ("Ag_ppm_ICPOES_MS", "Ag", "ppm"), ("Al_pct_ICPAES_MS", "Al", "wt%"), ("As_ppm_ICPOES_MS-60", "As", "ppm"), ("As_ppm_HGAAS", "As", "ppm"),
    ("Hg_ppm_CVAFS", "Hg", "ppm"), ("Al2O3_pct_WDXRF", "Al2O3", "wt%"), ("Al2O3_pctWDXRF", "Al2O3", "wt%"), ("LOI_pct_WDXRF", "LOI", "wt%"),
    ("CaO_pct_WDX", "CaO", "wt%"), ("SiO2_perc_WDXRF", "SiO2", "wt%"), ("FeO_pct_TITR", "FeO", "wt%"), ("F_pct_ISE", "F", "wt%"), ("CO2_pct_IR", "CO2", "wt%"),
    ("S_%_S_IR", "S", "wt%"), ("Au_ppb_FA", "Au", "ppb"), ("Ir_ppb_NiS-FA-INAA", "Ir", "ppb"), ("La_ppm_MS_ST", "La", "ppm"), ("Ca_pct_AES_ST", "Ca", "wt%"),
    ("SiO2_pct_AES_Fuse", "SiO2", "wt%"), ("Na_WTpct_EPMA", "Na", "wt%"), ("23Na_PPM_LAICPMS", "Na", "ppm"),
    # or before it
    ("Ag_ICP49_ppm", "Ag", "ppm"), ("Al_ICP60_percent", "Al", "wt%"), ("AgICPppm", "Ag", "ppm"), ("SICPpct", "S", "wt%"), ("AuFAppb", "Au", "ppb"),
    ("EDXRF_Al_mg.kg-1", "Al", "ppm"),
    # the unit written otherwise
    ("SiO2_wt_perc", "SiO2", "wt%"), ("SiO2_Wt_Perc", "SiO2", "wt%"), ("Na2O_WtPerc", "Na2O", "wt%"), ("B_(ppm)", "B", "ppm"), ("ppm_U", "U", "ppm"),
    ("Approx_U_PPM", "U", "ppm"), ("Li /ppm", "Li", "ppm"), ("Sc/ppm", "Sc", "ppm"), ("Na+ /ppb", "Na", "ppb"), ("SO4 / mg L-1", "SO4", "mg/L"), ("MgO / wt.%", "MgO", "wt%"),
])
def test_the_method_and_the_unit_do_not_hide_the_element(header, element, unit):
    assert recognize(header) == element
    assert split_unit(header)[1] == unit


@pytest.mark.parametrize("header", ["Ag_ppm_MS_AR_P", "Al_pct_AES_AR_P",             # partly dissolved by aqua regia: not the content of the rock
                                    "23Na_DL_LAICPMS", "Fe_AT_PCT", "Quartz_pct", "Perc_DISC", "Zr/Hf", "87Sr/86Sr err", "Si_CDL99", "C_TRACE-H2O_Ag_ppb"])
def test_what_is_not_the_content_is_left(header):
    assert recognize(header) in (None, "87Sr/86Sr") and recognize(header) is None


@pytest.mark.parametrize("header, name", [("Lat_WGS84dd", "Latitude"), ("Lon_WGS84dd", "Longitude"), ("Longitude (degrees W)", "Longitude"), ("Latitude (degrees N)", "Latitude"),
                                          ("Depth /m", "Depth")])
def test_places(header, name):
    assert recognize(header) == name


def test_degrees_west_are_negative(tmp_path):
    df = load(tmp_path, "Sample,Latitude (degrees N),Longitude (degrees W),Zr (ppm)\nA,40.1,110.5,100\nB,40.2,110.6,120\n").canonical_df()
    assert list(df["Longitude"]) == [-110.5, -110.6]


def test_total_sulfur_is_not_the_total(tmp_path):
    assert recognize("Total S (%)") == "S" and recognize("Total_S_percent") == "S" and recognize("Total S") is None and recognize("Totals") == "Total"


@pytest.mark.parametrize("header, table", [
    ("NA", "Sample,NA,Zr\nA,1413408,100\nB,1414000,120\nC,1414100,90\n"),                       # no name, written by R
    ("CO", "Sample,CO,CO2 (ppm)\nA,18,400\nB,20,410\nC,25,420\n"),                              # a gas
    ("MO (%)", "Sample,MO (%),Zn (ppm)\nA,3.5,100\nB,4.1,120\nC,2.2,90\n"),                      # matière organique
    ("Or", "Sample,SiO2,Q,Or,Ab,An\nA,70,25,30,35,5\nB,71,26,31,34,4\nC,72,27,30,33,4\n"),       # the orthoclase of a norm
])
def test_names_that_look_like_an_element(tmp_path, header, table):
    data = load(tmp_path, table)
    assert next(c for c in data.columns if c.raw_name == header).canonical is None


def test_elements_in_capitals_are_still_read(tmp_path):
    df = load(tmp_path, "Sample,NA (ppm),CO (ppm),MO (ppm),CU (ppm),ZN (ppm)\nA,100,20,2,30,40\nB,110,22,3,31,42\n").canonical_df()
    assert {"Na", "Co", "Mo", "Cu", "Zn"} <= set(df.columns)


def test_gold_in_french(tmp_path):
    assert "Au" in load(tmp_path, "Échantillon,Or (ppb),Cuivre (ppm)\nA,12,30\nB,15,31\n").canonical_df()


def test_the_name_of_a_metal_above_100_is_not_a_percentage_of_oxide(tmp_path):
    df = load(tmp_path, "Site,Copper,Manganese,Zinc\nA,300,5775,900\nB,250,1056,800\nC,90,410,300\n").canonical_df()
    assert list(df["Mn"]) == [5775, 1056, 410] and "MnO" not in df


def test_oxides_of_traces_above_100_are_in_ppm(tmp_path):
    """The sheet of an XRF laboratory: Ni in ppm, and further NiO, that says nothing."""
    df = load(tmp_path, "Sample,SiO2,MgO,Ni,Cr,V,NiO,Cr2O3,V2O3\nA,48,13,100,515,322,127.3,753,474\nB,49,6,22.5,19.4,374,28.6,28.4,550\n").canonical_df()
    assert list(df["Ni"]) == [100, 22.5] and list(df["Cr"]) == [515, 19.4] and list(df["V"]) == [322, 374]
    assert list(df["NiO"]) == pytest.approx([.01273, .00286])


def test_micromoles_under_the_headers(tmp_path):
    """A flag of quality beside each value, under the header "NA", does not hide the row of units."""
    data = load(tmp_path, "Depth,Na,NA,Ca,Mg,SO4\n[m],[µM],QF,[µM],[µM],[µM]\n5,1000,1,500,70,20\n10,2000,1,510,72,22\n")
    df = data.canonical_df()
    assert list(df["Na"]) == pytest.approx([22.99, 45.98], rel=1e-3) and list(df["Ca"]) == pytest.approx([20.04, 20.44], rel=1e-3)
    assert list(df["Depth"]) == [5, 10]


def test_a_micrometre_is_not_a_micromole():
    assert split_unit("NO3 [µM]") == ("no3", "µmol/L") and split_unit("Cl (mM)") == ("cl", "mmol/L") and split_unit("Zr (µm)")[1] is None


def test_the_metals_of_a_water_keep_their_names_when_one_is_above_100(tmp_path):
    df = load(tmp_path, 'Site,Copper,Manganese,"Manganese, unfiltered",Zinc\nA,300,5775,5800,900\nB,250,1056,1100,800\nC,90,410,420,300\n').canonical_df()
    assert "MnO" not in df and list(df["Mn"]) == [5775, 1056, 410]


def test_a_mole_of_nitrogen_is_a_mole_of_nitrate(tmp_path):
    df = load(tmp_path, "Depth (m),NO3-N [µM],NH4_N (umol/L),Cl [mM]\n1,10,100,2\n2,20,200,3\n").canonical_df()
    assert list(df["NO3"]) == pytest.approx([0.62004, 1.24008]) and list(df["NH4"]) == pytest.approx([1.8039, 3.6078])
    assert list(df["Cl"]) == pytest.approx([70.9, 106.35])


def test_points_picked_twice_on_a_sample_are_not_classes_of_sizes(tmp_path):
    rows = "".join(f"#{i} S{i} BSE_stitch,{1000 + 9 * k},{300 + 7 * k * i}\n" for i in range(1, 13) for k in (1, 2))
    assert len(load(tmp_path, "Sample,GrainA(SEM)X,GrainA(SEM)Y\n" + rows).df) == 24
