"""
Files as the software of the instruments writes them, without any retouching.
The layouts are those of real exports; the values are invented.
"""
import re

import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.grain_size import grain_statistics, size_columns
from geochem.units import split_unit


@pytest.fixture
def read(tmp_path):
    def _read(text, name="export.csv"):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return geochem.load(path)
    return _read


def workbook(path, **sheets):
    with pd.ExcelWriter(path) as book:
        for name, rows in sheets.items():
            width = max(map(len, rows))
            pd.DataFrame([[*row, *[None] * (width - len(row))] for row in rows]).to_excel(book, sheet_name=name, header=False, index=False)
    return geochem.load(path)


# ── Laser ablation ──────────────────────────────────────────────────────────────

GLITTER = """GLITTER4.4.4: Laser Ablation Analysis Results

D:\\data\\run 1.b
Created: Fri Apr 05 10:56:38 2019

All values are reported in ppm

GLITTER!: Trace Element Concentrations MDL filtered.
Element,001N612,002KL2,003AB-1,004AB-1,
Li7,30.6,5.2,<0.30,4.1,
S34,400.0,300.0,<90.0,120.0,
Ti49,44.0,15300.0,9000.0,9100.0,
La139,35.8,13.1,20.0,21.0,
Pb208,38.6,2.1,3.0,3.1,

GLITTER!: Trace Element Concentrations, Not filtered for MDL.
Element,001N612,002KL2,003AB-1,004AB-1,
Li7,30.6,5.2,0.10,4.1,
S34,400.0,300.0,12.0,120.0,
Ti49,44.0,15300.0,9000.0,9100.0,
La139,35.8,13.1,20.0,21.0,
Pb208,38.6,2.1,3.0,3.1,

GLITTER!: 1 sigma error.
Element,001N612,002KL2,003AB-1,004AB-1,
Li7,0.6,0.2,0.1,0.1,
S34,40.0,30.0,9.0,12.0,
Ti49,1.0,153.0,90.0,91.0,
La139,0.8,0.1,0.2,0.2,
Pb208,0.6,0.1,0.1,0.1,

GLITTER!: Mean Raw CPS background subtracted.
Element,001N612,002KL2,003AB-1,004AB-1,
Li7,30600,5200,100,4100,
S34,4000,3000,120,1200,
Ti49,4400,153000,90000,91000,
La139,35800,13100,20000,21000,
Pb208,38600,2100,3000,3100,
"""


def test_glitter_gives_the_concentrations_and_nothing_else(read):
    data = read(GLITTER)
    df = data.canonical_df()
    assert list(df["Sample"]) == ["N612", "KL2", "AB-1", "AB-1"]       # without the counter GLITTER adds
    assert list(df["Ti"]) == [44, 15300, 9000, 9100]
    assert df["Li"][2] == pytest.approx(0.15)                          # half of the limit
    assert {"S", "La", "Pb"} <= set(df)
    assert data.lines == [2, 3, 4, 5] and data.across


def test_the_counter_of_glitter_stays_when_it_is_not_one(read):
    df = read(GLITTER.replace("002KL2", "KL2")).canonical_df()
    assert list(df["Sample"])[:2] == ["001N612", "KL2"]


def test_a_signal_against_time_is_no_table_of_results(read):
    text = ("blank:04/30/2019 09:02:11 AM;\nSoftware:Name=Qtegra;Version=2.8;\nConfiguration:Machine=iCAP Q;\n"
            "Time,23Na,27Al,29Si,57Fe,88Sr,208Pb,\n"
            ",dwell time=0.005;xcal factor=64374.8,dwell time=0.005;xcal factor=64622.7,dwell time=0.005,dwell time=0.01,dwell time=0.01,dwell time=0.01\n"
            + "".join(f"{0.5 * i:.3f},{400000 + i},{8600 + i},{690000 + i},{3200 + i},{40 + i},{10 + i},\n" for i in range(8)))
    data = read(text)
    assert "coups par seconde" in data.notes[0] and not any(c.canonical for c in data.columns)
    assert list(data.df.columns)[:2] == ["Time", "23Na (cps)"] and len(data.df) == 8          # without the dwell times


@pytest.mark.parametrize("header, name, unit", [
    ("Fe_ppm_m57", "Fe", "ppm"), ("Ca_ppm_m43", "Ca", "ppm"), ("7  Li  [ He ] (ug/l)", "Li", "µg/L"),
    ("137Ba (KED) (ppb)", "Ba", "ppb"), ("75 -> 91  As  [ O2 ] (ug/l)", "As", "µg/L"),
    ("Al 396.153 (mg/L)", "Al", "mg/L"), ("Al 396.152 {85} (Axial)", "Al", None), ("Zn 213.857", "Zn", None),
    ("Zn_icp_ppm", "Zn", "ppm"), ("Pb_pxrf_ppm", "Pb", "ppm"), ("Cu_wt_pct", "Cu", "wt%"), ("Pb_mass", "Pb", "wt%"),
    ("Fe_mg_per_kg", "Fe", "ppm"), ("Cu_ug_per_g", "Cu", "ppm"), ("Mg, filtered µg/L", "Mg", "µg/L"),
    ("As [75] ug/L", "As", "µg/L"), ("Pb [208] (µg/L)", "Pb", "µg/L"), ("Cr[52] ppb", "Cr", "ppb"),
    ("Wt: SiO2", "SiO2", "wt%"), ("wt%: Na2O", "Na2O", "wt%"), ("Wt SiO2", "SiO2", "wt%"), ("wt_Fe2O3", "Fe2O3", "wt%"),
    ("Al Concentration", "Al", None), ("Fe Conc.", "Fe", None), ("As mkg/L", "As", "µg/L"),
])
def test_headers_of_the_software(header, name, unit):
    assert recognize(header) == name and split_unit(header)[1] == unit


@pytest.mark.parametrize("header", [
    "Ca_ppm_m43_LOD", "Al Error1s", "AlSeuil", "AlComposé", "LE Concentration", "Al Err", "Al_ppm_m27_Int2SE",
    "Total Concentration time", "206Pb_ppm", "Si(Cation)", "SiO2(K-ratio)", "SiO2(mole%)", "Fe_CPS",
])
def test_headers_beside_the_concentrations(header):
    assert recognize(header) is None


def test_masses_with_their_detection_limits_are_in_ppm(read):
    data = read("ID,Fe_m57,Fe_LOD,Mg_m25,Mg_LOD,P_m31,P_LOD\nMag-1,665825,5.9,8761,0.5,< 12,12\nMag-2,656617,7.2,9144,0.6,< 15,15\n")
    df = data.canonical_df()
    assert list(df["Fe"]) == [665825, 656617] and list(df["P"]) == [6, 7.5]


# ── Portable XRF ────────────────────────────────────────────────────────────────

VANTA = ("Lecture n°,Date,Durée,Nom de la méthode,État collimation, ,Famille d’analyse,Type analyse,ID utilis.,Sample ID,Sample Type,"
         "Taux compt. entrée 1, Unités,MgSeuil,Mg Concentration,Mg Error1s,MgComposé,MgNiveau du composé,AlSeuil,Al Concentration,Al Error1s,AlComposé,"
         "SSeuil,S Concentration,S Error1s,FeSeuil,Fe Concentration,Fe Error1s,RbSeuil,Rb Concentration,Rb Error1s,LESeuil,LE Concentration,LE Error1s\n"
         "1,2024-05-29,09:49:31,Geochem(2),No,,Géochimie,NORMAL,Administrator,MAOA,In Situ,35996.4,PPM,,<LOD,4240,,,,61000,380,,,<LOD,101,,39000,82,,37,1,,578000,735\n"
         "2,2024-05-29,09:57:36,Geochem(2),No,,Géochimie,NORMAL,Administrator,T-256,In Situ,39149.9,PPM,,<LOD,7017,,,,62000,378,,,410,262,,17000,50,,93,1,,736000,614\n"
         "3,2024-05-29,10:01:02,Geochem(2),No,,Géochimie,NORMAL,Administrator,T-257,In Situ,39100.1,PPM,,9000,2100,,,,70000,402,,,<LOD,262,,19000,56,,102,1,,713000,600\n")


def test_vanta_in_french(read):
    data = read(VANTA)
    df = data.canonical_df()
    assert list(df["Sample"]) == ["MAOA", "T-256", "T-257"]
    assert list(df["Al"]) == [61000, 62000, 70000]
    assert list(df["Rb"]) == [37, 93, 102]
    assert df["S"].tolist()[1] == 410                    # the column of units says ppm for all


def test_niton_with_a_column_of_units(read):
    data = read('"","Nr","Object","Time","Type","Duration","Units","Mo","Mo.Error","Hg","Hg.Error","Fe","Fe.Error","S","S.Error"\n'
                '"1",123,"M_20","25.09.2023 12:34","TestAll Geo","330.25","ppm","<LOD","1.5","0.8","0.1","35012.77","190","323","80"\n'
                '"2",124,"M_21","25.09.2023 13:04","TestAll Geo","330.24","ppm","2.1","0.3","<LOD","0.3","32150.4","204","296","47"\n')
    df = data.canonical_df()
    assert df["Hg"][0] == 0.8 and list(df["S"]) == [323, 296] and list(df["Fe"]) == [35012.77, 32150.4]
    assert list(df["Sample"]) == ["M_20", "M_21"]
    assert not any("sans unité" in n for n in data.notes)


def test_units_that_change_with_the_reading(read):
    data = read("Reading No,Type,Units,SAMPLE,Fe,Fe Error,Zn,Zn Error\n1,Soil,ppm,A,30000,200,80,5\n2,Mining,%,B,3.1,0.02,0.009,0.001\n3,Mining,%,C,<LOD,0.02,0.008,0.001\n")
    df = data.canonical_df()
    assert list(df["Fe"])[:2] == pytest.approx([30000, 31000]) and np.isnan(df["Fe"][2])
    assert list(df["Zn"]) == pytest.approx([80, 90, 80])
    assert any("ligne" in n and "%" in n for n in data.notes)


BRUKER = ("Serial#,XRF_File#,Site,Type,MgO,MgO Err,Al2O3,Al2O3 Err,SiO2,SiO2 Err,P,P Err,S,S Err,K2O,K2O Err,Ca,Ca Err,Fe,Fe Err,Rb,Rb Err,Hg,Hg Err\n"
          "5500,10872,S14,OUT,3.2246,0.3,5.53,0.11,27.4,0.15,0.174,0.012,0.0451,0.0067,0.61,0.01,18.2,0.06,1.65,0.02,0.0031,0.0002,< LOD,0.0005\n"
          "5501,10873,S14,OUT,3.4605,0.3,5.94,0.12,30.4,0.16,0.164,0.012,0.0421,0.0066,0.66,0.01,17.9,0.06,1.70,0.02,0.0033,0.0002,< LOD,0.0005\n"
          "5502,10874,S14,OUT,3.6616,0.3,6.03,0.12,28.9,0.16,0.094,0.011,< LOD,0.0060,0.64,0.01,18.8,0.06,1.72,0.02,0.0032,0.0002,< LOD,0.0005\n")


def test_bruker_writes_everything_in_percent_without_saying_it(read):
    data = read(BRUKER)
    df = data.canonical_df()
    assert list(df["Ca"]) == pytest.approx([182000, 179000, 188000])
    assert list(df["Rb"]) == pytest.approx([31, 33, 32])
    assert df["S"][0] == pytest.approx(451)
    assert list(df["SiO2"]) == [27.4, 30.4, 28.9]
    assert any("lues en %" in n and "Ca" in n for n in data.notes)


def test_ppm_with_errors_stay_in_ppm(read):
    df = read("sample,Al,Al_error,Si,Si_error,Fe,Fe_error,Rb,Rb_error\nB1,61284,378,162282,393,16952,50,93,1\nB2,70150,402,163301,401,19459,56,102,1\n").canonical_df()
    assert list(df["Fe"]) == [16952, 19459] and list(df["Rb"]) == [93, 102]


def test_a_water_with_errors_stays_in_ppm(read):
    df = read("sample,Na,Na_error,Ca,Ca_error,Si,Si_error,Fe,Fe_error\nW1,12,1,40,2,5,0.1,0.1,0.01\nW2,15,1,44,2,6,0.1,0.2,0.01\n").canonical_df()
    assert list(df["Ca"]) == [40, 44]


# ── Electron microprobe ─────────────────────────────────────────────────────────

JEOL = """ 
{title}  \t      Group : 211029_run\t  Sample : 211029_run_0008_QNT  \t Page \t  1 \t 
 
   No. \t   SiO2  \t   Al2O3 \t   FeO   \t   MgO   \t   F     \t   BaO   \t  Total  \tComment  
    1  \t 38.1662 \t 17.0000 \t 17.5700 \t 12.5119 \t  0.4200 \t  0.1000 \t 95.3192 \tba1b_11-3_Bt1 
    2  \t 37.1079 \t 17.2086 \t 18.3600 \t 12.3386 \t  0.3900 \t  0.2000 \t 94.9083 \tba1b_11-3_Bt2 
    3  \t 37.1576 \t 17.1000 \t 18.1700 \t 12.4154 \t  0.4000 \t  0.0000 \t 94.8431 \tba1b_11-3_Bt3 
 
Minimum\t 37.1079 \t 17.0000 \t 17.5700 \t 12.3386 \t  0.3900 \t  0.0000 \t 94.8431  
Maximum\t 38.1662 \t 17.2086 \t 18.3600 \t 12.5119 \t  0.4200 \t  0.2000 \t 95.3192  
Average\t 37.4772 \t 17.1029 \t 18.0333 \t 12.4220 \t  0.4033 \t  0.1000 \t 95.0236  
Sigma  \t  0.5967 \t  0.1043 \t  0.4124 \t  0.0869 \t  0.0153 \t  0.1000 \t  0.2582  
"No. of data"   3 
"""


def test_jeol_summary(read):
    data = read(JEOL.format(title="Weight percent"), "Unk.txt")
    df = data.canonical_df()
    assert list(df["Sample"]) == ["ba1b_11-3_Bt1", "ba1b_11-3_Bt2", "ba1b_11-3_Bt3"]      # nor Sigma, nor the count
    assert list(df["F"]) == pytest.approx([4200, 3900, 4000])
    assert list(df["Ba"]) == pytest.approx([895.7, 1791.3, 0], abs=0.1)


def test_a_table_of_elements_in_mass_percent(read):
    text = "\nMass percent \t Group : Sulf \t Sample : 1 \t Page \t 1\n\n No. \t S \t Fe \t Cu \t Total \t Comment\n 1 \t 34.9 \t 30.4 \t 34.6 \t 99.9 \t cpy1\n 2 \t 34.8 \t 30.5 \t 34.5 \t 99.8 \t cpy2\n"
    df = read(text, "s.txt").canonical_df()
    assert list(df["Cu"]) == pytest.approx([346000, 345000]) and list(df["S"]) == pytest.approx([349000, 348000])


@pytest.mark.parametrize("title", ["Mole%", "Atom%", "K-ratio", "Cation"])
def test_moles_are_not_drawn_as_concentrations(read, title):
    text = f"\n{title} \t Group : Ol \t Sample : 1 \t Page \t 1\n\n No. \t Mg \t Fe \t Si \t Total \t Comment\n 1 \t 60.5 \t 6.5 \t 32.4 \t 100.0 \t ol1\n 2 \t 60.4 \t 6.6 \t 32.5 \t 100.0 \t ol2\n"
    with pytest.raises(ValueError, match="mass"):
        read(text, "mole.txt")


def test_the_full_report_of_the_microprobe_is_refused_at_once(read):
    text = "\n\nIntensity & Mass%      Group : Ol        Sample : 1        Page 1 \n\n" + "".join(
        f"Unknown Specimen No. {i} \n Group        : Ol        Sample  : 1      \n UNK No.      :    {i}            Comment : ol{i}\n"
        "Element Peak(mm) Net(cps)   Bg-   Bg+  S.D.(%)   D.L.(ppm)  \n 1 Mg   129.476    231.6    0.0   14.5    2.14      145 \n 2 Si   171.948      2.1    5.9    4.9   30.75      113 \n"
        " 3 Fe   134.739    186.3    3.5    4.1    1.67      453 \n\n" for i in range(1, 400))
    with pytest.raises(ValueError, match="tableau r"):
        read(text, "all.txt")


def test_cations_per_formula_beside_the_oxides_are_left_out(tmp_path):
    data = workbook(tmp_path / "amp.xlsx", amphibole=[
        ["Raw EPMA measurements"],
        ["Comment", "Sample", "SiO2", "Al2O3", "MgO", "CaO", "Total", "Si", "Al", "Mg", "Ca", "F", "Cl", "Total"],
        ["a1", "AR-1", 45.0, 11.0, 14.0, 11.5, 97.0, 6.5, 1.87, 3.0, 1.78, 0.1, 0.02, 15.2],
        ["a2", "AR-1", 46.0, 10.0, 15.0, 11.4, 97.5, 6.6, 1.70, 3.2, 1.75, 0.1, 0.03, 15.1],
        ["a3", "AR-1", 47.0, 9.0, 15.5, 11.6, 97.2, 6.7, 1.52, 3.3, 1.77, 0.1, 0.02, 15.1]])
    df = data.canonical_df()
    assert not {"Si", "Al", "Mg", "Ca", "F", "Cl"} & set(df)
    assert list(df["SiO2"]) == [45, 46, 47]
    assert any("cations" in n for n in data.notes)


def test_real_ppm_beside_the_oxides_are_kept(read):
    df = read("Sample,SiO2,TiO2,CaO,Ti,Ca,Sr\nA,45,0.5,11,3100,80000,120\nB,46,0.6,12,3500,84000,130\n").canonical_df()
    assert list(df["Ti"]) == [3100, 3500] and list(df["Sr"]) == [120, 130]


def test_halogens_among_the_oxides_are_in_percent(read):
    df = read("Sample,SiO2,K2O,F,Cl,TOTAL\nB1,48.7,10.7,0.04,0.012,97.3\nB2,45.8,10.6,0.106,0.009,94.9\n").canonical_df()
    assert list(df["F"]) == pytest.approx([400, 1060]) and list(df["Cl"]) == pytest.approx([120, 90])


def test_halogens_in_ppm_among_the_oxides_stay_in_ppm(read):
    df = read("Sample,SiO2,P2O5,F,Cl,LOI,Total\nB1,48.7,0.2,540,120,1.2,99.3\nB2,45.8,0.3,610,90,1.1,99.9\n").canonical_df()
    assert list(df["F"]) == [540, 610]


def test_stage_coordinates_are_not_yttrium(read):
    data = read("Point,Comment,SiO2(Mass%),MgO(Mass%),Total(Mass%),SiO2(Norm%),SiO2(Cation),X,Y,Z\nUnk1,ol_1,40.1,48.2,99.8,40.2,1.0,31.9,-5.3,10.7\nUnk2,ol_2,40.0,48.1,99.9,40.1,1.0,31.8,-5.4,10.7\n")
    assert not {"Y", "Altitude"} & set(data.canonical_df())


# ── Solutions: ICP-MS, ICP-OES ──────────────────────────────────────────────────

def test_two_rows_of_headers(read):
    data = read(
        "Sample,,,,,,7  Li  [ No Gas ] ,,75  As  [ He ] ,,137  Ba  [ No Gas ] ,\n"
        "Rjct,Data File,Acq. Date-Time,Type,Level,Sample Name,Conc. [ ug/l ],Conc. RSD,Conc. [ ug/l ],Conc. RSD,Conc. [ ug/l ],Conc. RSD\n"
        ",001BLK.d,7/7/2023 10:01,CalBlk,1,Cal Blank,0.001,60.2,0.002,55.0,0.01,40.0\n"
        ",002STD.d,7/7/2023 10:04,CalStd,2,Mix 10,10.01,1.2,9.98,1.1,10.02,0.9\n"
        ",003SMP.d,7/7/2023 10:07,Sample,,AB-1,5.21,1.0,1.10,2.0,46.1,0.8\n"
        ",004SMP.d,7/7/2023 10:10,Sample,,AB-2,6.33,1.1,<0.050,N/A,51.7,0.7\n")
    df = data.canonical_df()
    assert list(df["Sample"]) == ["AB-1", "AB-2"]
    assert list(df["Ba"]) == pytest.approx([0.0461, 0.0517])
    assert list(df["As"]) == pytest.approx([0.0011, 0.000025])
    assert any("Mix 10" in n for n in data.notes)


def test_wavelengths_with_their_units_below(tmp_path):
    data = workbook(tmp_path / "oes.xlsx", Hoja1=[
        ["Samples of the core"], ["SAMPLES", None, "Al 396.153", "Ca 317.933", "S 181.975"],
        [None, None, "mg/L", "mg/L", "mg/L"],
        ["24-9731", "113-J 1", 16.85, 240.8, 1.142], ["24-9732", "114-J 1", 26.88, 219.4, 1.039]])
    df = data.canonical_df()
    assert list(df["Al"]) == [16.85, 26.88] and list(df["S"]) == [1.142, 1.039] and df.attrs["water"]


def test_one_unit_written_for_all(tmp_path):
    data = workbook(tmp_path / "eau.xlsx", Summer=[
        ["Sample number", "As", "Co", "Hg", "Sr", "K (mg/L)"], [None, "mkg/L", None, None, None, None],
        [1, "<0,5", 0.38, "<0,1", 445.2, 1.87], [2, "<0,5", 0.35, 0.2, 440.0, 1.88]])
    df = data.canonical_df()
    assert list(df["Sr"]) == pytest.approx([0.4452, 0.44]) and df["Hg"][1] == pytest.approx(0.0002)
    assert list(df["K"]) == [1.87, 1.88]


def test_blanks_and_drift_checks_are_not_samples(read):
    data = read("Sample ID,Cu (ppb),Zn (ppb)\nBlank,0.01,0.1\nProcedural blank 2,0.02,0.1\nCCV,10,10\nStd 3,50,50\nRinse,0,0\nAB-1,3,8\nBlanche-2,4,9\nBHVO-2,130,100\n")
    assert list(data.canonical_df()["Sample"]) == ["AB-1", "Blanche-2", "BHVO-2"]
    assert any("CCV" in n for n in data.notes)


def test_one_line_per_sample_and_element(read):
    data = read("Sample ID,Analyte,Mass,Conc. Mean,Unit,RSD\nAB-1,Li,7,5.2,ppb,1\nAB-1,Sr,88,445,ppb,1\nAB-1,Ba,137,46,ppb,1\n"
                "AB-2,Li,7,6.3,ppb,1\nAB-2,Sr,88,450,ppb,1\nAB-2,Ba,137,51,ppb,1\n")
    df = data.canonical_df()
    assert list(df["Sample"]) == ["AB-1", "AB-2"] and list(df["Sr"]) == pytest.approx([0.445, 0.45])


# ── XRF: reports, core scanners ─────────────────────────────────────────────────

def test_one_sheet_per_sample(tmp_path):
    head = ["Formula", "Z", "Concentration", "Status", "Line 1", "Net int.", "Calc. concentration", "Stat. error", "LLD"]

    def sheet(si, fe, zn):
        return [head, ["Si", 14, si, "XRF 1", "Si KA1-HR-Tr", 22.08, si, 0.007, "6,8 PPM"],
                ["Fe", 26, fe, "XRF 1", "Fe KA1-HR-Tr", 173.6, fe, 0.002, "5,2 PPM"],
                ["S", 16, 0.8, "XRF 1", "S  KA1-HR-Tr", 9.8, 0.8, 0.01, "7,3 PPM"],
                ["Zn", 30, zn, "XRF 1", "Zn KA1-HR-Tr", 27.5, zn, 0.007, "4,7 PPM"]]
    data = workbook(tmp_path / "moss.xlsx", MOSS1=sheet(4.32, 3.8, 0.0034), MOSS2=sheet(4.1, 3.6, 0.0031))
    df = data.canonical_df()
    assert list(df["Sample"]) == ["MOSS1", "MOSS2"]
    assert list(df["Zn"]) == pytest.approx([34, 31]) and list(df["Si"]) == pytest.approx([43200, 41000])


ITRAX = ("C:\\Data\\core 1     re-evaluated data\npeakarea\n"
         "filename\tposition (mm)\tsample surface\tvalidity\tE-gain\tE-offset\tF-slope\tF-offset\tkcps\tMSE\tAl\tSi\tCa\tTi\tFe\tSr\n"
         + "".join(f"C:\\Data\\L{i:06d}.spe\t{59.56 + 2.5 * i}\t6.12\t1\t0.0208\t-0.0083\t0.008\t0.0915\t16709\t1.59\t{25 + i}\t{162 + i}\t{9000 + 10 * i}\t{300 + i}\t{12000 + i}\t{40 + i}\n" for i in range(6)))


def test_a_core_scanner_counts_and_does_not_weigh(read):
    from geochem.diagrams.profile import profile_columns
    data = read(ITRAX, "Results.txt")
    df = data.canonical_df(keep=data.unknown)
    assert not {"Al", "Si", "Ca", "Ti", "Fe", "Sr"} & set(df)
    assert list(df["Depth"]) == pytest.approx([59.56 + 2.5 * i for i in range(6)]) and data.level_unit == "mm"
    assert {"Ca (counts)", "Ti (counts)"} <= set(profile_columns(df))
    assert any("coups" in n for n in data.notes)


def test_glitter_counters_with_an_analysis_taken_out(read):
    kept = GLITTER.replace("004AB", "005AB")
    assert kept != GLITTER
    names = list(read(kept, "run.csv").canonical_df()["Sample"])
    assert not any(str(n)[:3].isdigit() for n in names)


def test_portable_xrf_in_percent_without_errors_is_said(read):
    data = read("File #,Si,Fe,Al,S,Mg,Ca,K,Ti\n1808,16.97,4.76,1.2,0.45,0.58,0.16,0.12,0.04\n"
                "1809,22.69,0.56,4.86,0.49,0.41,0.07,0.19,0.36\n1810,22.74,0.56,2.87,1.65,0.46,1.12,0.64,0.07\n")
    assert any("ressemblent" in n for n in data.notes)


def test_a_water_is_not_a_rock_in_percent(read):
    data = read("Sample,Si,Ca,K,Mg,Na,Fe\nW1,8.1,42,2.1,9.4,21,0.1\nW2,7.2,38,1.8,8.8,19,0.2\n")
    assert not any("%" in n for n in data.notes)


def test_two_sheets_numbered_alike_are_not_the_same_samples(tmp_path):
    path = tmp_path / "two.xlsx"
    with pd.ExcelWriter(path) as book:
        pd.DataFrame({"ID": [1, 2, 3], "Sample": ["A", "A", "B"], "Ti ppm": [1, 2, 3], "V ppm": [1, 2, 3], "Cr ppm": [1, 2, 3]}
                     ).to_excel(book, sheet_name="LA", index=False)
        pd.DataFrame({"ID": [1, 2, 3], "Sample": ["C", "C", "D"], "SiO2": [50, 51, 52], "MgO": [1, 2, 3]}
                     ).to_excel(book, sheet_name="EPMA", index=False)
    data = geochem.load(path)
    assert "SiO2" not in data.canonical_df() or "Ti" not in data.canonical_df()
    assert list(data.canonical_df()["Sample"]) in (["A", "A", "B"], ["C", "C", "D"])


def test_numbers_as_names_stay_whole(tmp_path):
    path = tmp_path / "n.xlsx"
    pd.DataFrame({"Sample number": [1, 2, None], "Zn ppm": [5, 6, 7], "Pb ppm": [1, 2, 3], "Cu ppm": [1, 2, 3]}).to_excel(path, index=False)
    assert [str(v) for v in geochem.load(path).canonical_df()["Sample"][:2]] == ["1", "2"]


@pytest.mark.parametrize("name, key", [("N610", "NIST610"), ("N612", "NIST612"), ("GOR132", "GOR132-G"), ("ML3B", "ML3B-G")])
def test_short_names_of_the_glasses(name, key):
    from geochem.reference_materials import find_material
    assert find_material(name) == key


def test_replicates_are_named_after_the_object(read):
    data = read("Nr,Object,Type,Units,Zr,Sr,Rb\n" + "".join(
        f"{i},MAR_{i // 3},TestAll Geo,ppm,{200 + i},{300 + i},{60 + i}\n" for i in range(12)))
    assert list(data.canonical_df()["Sample"][:4]) == ["MAR_0", "MAR_0", "MAR_0", "MAR_1"]


def test_a_sheet_per_season_is_not_one_table(tmp_path):
    path = tmp_path / "seasons.xlsx"
    table = {"Sample number": [1, 2, 3], "Zn µg/L": [5, 6, 7], "Pb µg/L": [1, 2, 3], "Cu µg/L": [1, 2, 3]}
    with pd.ExcelWriter(path) as book:
        pd.DataFrame(table | {"Fe µg/L": [1, 2, 3]}).to_excel(book, sheet_name="Summer", index=False)
        pd.DataFrame(table | {"Na mg/L": [8, 9, 9], "St.Dev.": [1, 1, 1]}).to_excel(book, sheet_name="Winter", index=False)
    data = geochem.load(path)
    assert data.sheet == "Summer" and "Na" not in data.canonical_df() and "St.Dev." not in data.df


def test_the_unit_may_come_before_the_oxide(read):
    """The summary of the CAMECA software."""
    data = read("DataSet/Point;Weight% SiO2;Weight% MgO;Mass percent FeO;Atomic% Si;Det.Lim ppm Si;Comment;X\n"
                "1 / 1 . ;40,1;48,2;11,3;14,1;250;ol_1;100\n1 / 2 . ;40,0;48,1;11,2;14,0;260;ol_2;110\n")
    table = data.canonical_df()
    assert list(table["SiO2"]) == [40.1, 40.0] and list(table["FeO"]) == [11.3, 11.2] and "Si" not in table
    assert list(table["Sample"]) == ["ol_1", "ol_2"]                  # what the user typed, not the number of the point


def test_marks_of_what_is_missing_are_not_neodymium_and_sodium(tmp_path):
    """A probe table of a survey: "ND" and "NA" on every line, and detection limits beside the contents."""
    oxides = ("Na2O", "SiO2", "TiO2", "MgO", "Al2O3", "FeO", "CaO", "K2O", "Cr2O3")
    head = ["Sample ID", "Mineral", *(f"{o}_WTpct" for o in oxides), "Total_WTpct", *(f"{o}_CDL99" for o in oxides), "KILOVOLT"]
    line = ["NA", "ND", "0.05", "ND", "NA", "38.3", "bd", "ND", "bd"], ["0.04", "50.1", "ND", "6.2", "0.06", "38.3", "0.7", "NA", "bd"]
    rows = [[f"px {i}", "amphibole", *line[i % 2], "96.8", *(["NA", "0.03"] * 5)[:9], "15"] for i in range(6)]
    path = tmp_path / "probe.csv"
    path.write_text("\n".join(",".join(r) for r in [head, *rows]))
    table = geochem.load(path).canonical_df()
    assert len(table) == 6 and "Nd" not in table and "Na" not in table
    assert table["FeO"].tolist() == [38.3] * 6 and table["SiO2"].dropna().tolist() == [50.1] * 3
    assert table["CaO"].dropna().tolist() == [0.7] * 3                     # not its detection limit


@pytest.mark.parametrize("header", ["As [75]", "Pb [206]", "As [12]", "Wt sample", "wt: total sample", "Sample [12]", "Wt (g)"])
def test_headers_that_only_look_like_them(header):
    assert recognize(header) in (None, "Sample") and split_unit(header)[1] is None


ICPMS = ("sample name,vial,As [75],Cd [111],Cd [114],Pb [208]\nstandard check,1,9.8,9.7,9.9,9.6\npage 1 blank,2,0,0,0,0\n"
         "Lab_Blank_2,3,0,0,0,0\nMont Blanc 3,4,1.5,0.2,0.21,12\nsoil 1,5,2.5,0.3,0.31,14\nsoil 2,6,3.5,0.4,0.41,16\n")


def test_blanks_named_after_a_batch_go_but_not_a_place(read):
    assert list(read(ICPMS).df["sample name"]) == ["Mont Blanc 3", "soil 1", "soil 2"]


def test_the_note_on_units_goes_with_the_columns_corrected(read):
    data = read(ICPMS)
    said = lambda d: [n for n in d.notes if "sans unité" in n]
    assert "As [75], Cd [111], Cd [114], Pb [208]" in said(data)[0]
    assert "As" not in said(data.read_as({"As [75]": ("As", "ppb")}))[0].split(".")[0]
    fixed = data.read_as({raw: (name, "ppb") for raw, name in data.without_unit.items()})
    assert not said(fixed) and list(fixed.canonical_df()["As"]) == [0.0015, 0.0025, 0.0035]
    assert any(n.startswith("3 lignes de blancs") for n in data.notes)
    assert "1 ligne de blanc ou d'étalonnage retirée : page 1 blank" in read(ICPMS.replace("standard check", "s").replace("Lab_Blank_2", "t")).notes
    assert said(data)                                             # the automatic reading is as it was


# ── Grain sizes, by laser diffraction ───────────────────────────────────────────

SIZES = [float(f"{0.02 * 10 ** (k / 10):.3g}") for k in range(51)]                          # 0.02 to 2000 µm, three digits
MIDDLES = {"C1_0-2cm": (20, 60), "C1_0-2cm ": (20.5, 63), "C2_4-6cm": (35, 200)}


def grains(middle):
    """% in each class, around one of them."""
    part = np.exp(-((np.arange(len(SIZES)) - middle) / 4) ** 2 / 2)
    return [f"{v:.2f}" for v in 100 * part / part.sum()]


def malvern(record=(), comma=False, sizes=SIZES):
    """What Mastersizer writes when its export is ordered in columns: a line for each field, a column for each measurement."""
    names = [name.strip() for name in MIDDLES]
    rows = [*record, ["Sample Name", *names], ["Measurement Date Time", *["12.03.2021 10:15:27"] * 3], ["Mode", "61.2", "64.0", "205"],
            ["Dx (10)", "18.1", "19.0", "70.2"], ["Dx (50)", *(str(d) for _, d in MIDDLES.values())], ["Dx (90)", "170", "181", "560"],
            ["Result Below (2) μm", "0.01", "0.02", "0.00"], ["Kurtosis [3]", "6.475", "3.026", "1.653"]]
    rows += [[f"{size:g}", *values] for size, *values in zip(sizes, *(grains(m) for m, _ in MIDDLES.values()))]
    return [[cell.replace(".", ",") if comma and k and "Date" not in row[0] or comma and row[0][0].isdigit() else cell for k, cell in enumerate(row)] for row in rows]


def tabs(rows):
    return "\n".join("\t".join(row) for row in rows) + "\n"


def upright(rows):
    return [list(row) for row in zip(*rows)]


def test_malvern_in_columns_gives_a_row_for_each_measurement(read):
    data = read(tabs(malvern()), "laser.txt")
    df = data.canonical_df(keep=data.unknown)
    assert list(df["Sample"]) == ["C1_0-2cm", "C1_0-2cm", "C2_4-6cm"]             # measured twice: not "C1_0-2cm.1"
    assert data.across and data.lines == [2, 3, 4]
    assert size_columns(data.df) == [f"{s:g}" for s in SIZES]
    assert list(data.df["Dx (50)"].astype(float)) == [60, 63, 200]


@pytest.mark.parametrize("comma", [False, True])
def test_malvern_gives_the_same_sizes_in_columns_as_in_rows(read, comma):
    rows = malvern(comma=comma)
    turned, straight = read(tabs(rows), "columns.txt"), read(tabs(upright(rows)), "rows.txt")
    pd.testing.assert_frame_equal(grain_statistics(turned.df), grain_statistics(straight.df))
    assert not straight.across and straight.lines == [2, 3, 4]


def test_malvern_in_columns_under_the_numbers_of_its_records(read):
    data = read(tabs(malvern(record=[["Record Number", "7", "8", "9"]])), "laser.txt")
    assert list(data.canonical_df()["Sample"]) == ["C1_0-2cm", "C1_0-2cm", "C2_4-6cm"] and data.across


def test_malvern_in_columns_in_a_workbook(tmp_path):
    rows = [[float(cell) if re.fullmatch(r"[\d.]+", cell) else cell for cell in row] for row in malvern()]
    data = workbook(tmp_path / "laser.xlsx", Export=[["Core C"], *rows])
    assert list(data.canonical_df()["Sample"]) == ["C1_0-2cm", "C1_0-2cm", "C2_4-6cm"]
    assert len(size_columns(data.df)) == len(SIZES) and data.lines == [2, 3, 4]


@pytest.mark.parametrize("corner", ["Size (µm)", "Particle Size Bins (µ)", "Size Classes (μm)", "Sample Name"])
def test_sizes_in_rows_with_nothing_above_them(read, corner):
    lines = [[corner, "2014-111", "2012-101"], *([f"{s:g}", a, b] for s, a, b in zip(SIZES, grains(20), grains(35)))]
    data = read(tabs(lines), "laser.txt")
    assert list(data.canonical_df()["Sample"]) == ["2014-111", "2012-101"] and len(size_columns(data.df)) == len(SIZES)


def test_an_empty_column_of_a_transposed_export_is_not_a_sample(read):
    data = read("\n".join("\t".join([*row, "", ""]) for row in malvern()), "laser.txt")
    assert len(data.df) == 3


@pytest.mark.parametrize("header, first", [
    ("Depth (cm),Quartz,Calcite", [k + 1 for k in range(20)]),                     # each column adds up to 100, by chance
    ("Sample,Quartz,Calcite", [k + 1 for k in range(20)]),
    ("Time,Signal A,Signal B", [0.5 * k for k in range(1, 21)]),
])
def test_other_first_columns_of_numbers_stay_where_they_are(read, header, first):
    data = read(header + "\n" + "".join(f"{x},5,{4.5 + 0.05 * k}\n" for k, x in enumerate(first)))
    assert not data.across and len(data.df) == 20


def test_sizes_against_what_passes_are_not_two_samples(read):
    data = read("Size (µm),Retained (g),Passing (%)\n" + "".join(f"{s},{k},{k}\n" for k, s in enumerate(SIZES)))
    assert not data.across and len(data.df) == len(SIZES)
