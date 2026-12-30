"""Files as an instrument leaves them, before anyone cleans them. The values are invented."""
import io

import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize


def read(tmp_path, text, name="run.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


# MassHunter: the group "Sample" over seven columns, the messages of the software in the first, the internal
# standards at the end, two modes of the cell, blanks without a name
MASSHUNTER = (
    "Sample,,,,,,,55  Mn  [ He ] ,,56  Fe  [ He ] ,,208  Pb  [ No Gas ] ,,208  Pb  [ He ] ,,206  [Pb]  [ He ] ,,45  Sc ( ISTD )  [ He ] ,,103  Rh ( ISTD )  [ He ] ,\n"
    ",Rjct,Data File,Acq. Date-Time,Type,Level,Sample Name,Conc. [ ppb ],Conc. RSD,Conc. [ ppb ],Conc. RSD,Conc. [ ppb ],Conc. RSD,Conc. [ ppb ],Conc. RSD,Conc. [ ppb ],Conc. RSD,Conc.,Conc. RSD,Conc.,Conc. RSD\n"
    ",False,001SMPL.d,16/11/2023 11:31:28,Sample,,,,,,,,,,,,,,,,\n"
    "56  Fe  [ He ] :  CPS RSD value = 5.02 is over the allowed maximum = 5.00,False,002CALB.d,16/11/2023 11:33:07,CalBlk,1,0 ppb,0,N/A,0,N/A,0,N/A,0,N/A,0,N/A,,,,\n"
    ",False,003CALS.d,16/11/2023 11:34:49,CalStd,2,5 ppb,5,1,5,1,5,1,5,1,5,1,,,,\n"
    ",False,004SMPL.d,16/11/2023 11:38:07,Sample,,W1,12.5,1.2,250,0.8,<0.02,N/A,0.4,3,0.41,3,,,,\n"
    ",True,005SMPL.d,16/11/2023 11:40:07,Sample,,W2,99,80,250,0.8,1,N/A,1,3,1,3,,,,\n"
    "45  Sc ( ISTD )  [ He ] :  low,False,006SMPL.d,16/11/2023 11:42:07,Sample,,W3,14,1.2,300,0.8,0.5,2,0.6,3,0.61,3,,,,\n")


def test_masshunter_as_it_exports(tmp_path):
    ds = read(tmp_path, MASSHUNTER)
    df = ds.canonical_df()
    assert list(df["Sample"]) == ["W1", "W3"]
    assert df["Mn"].tolist() == pytest.approx([0.0125, 0.014])                    # ppb → ppm
    assert df["Pb"].tolist() == pytest.approx([0.0004, 0.0006], rel=0.05)
    assert "Sc" not in df and "Rh" not in df                                     # added to each solution, not measured in it
    assert any("rejetée" in note for note in ds.notes)
    assert not any("ISTD" in note for note in ds.notes)


def test_total_iron_stays_the_first_choice_in_water(tmp_path):
    """Only the modes of an ICP-MS are compared by what they do not see."""
    ds = read(tmp_path, "Sample,Fe_T_mgL,Fe_mgL,Ca_mgL\nA,<0.002,0.001,4\nB,0.53,0.4,5\nC,0.2,0.1,5\n")
    assert ds.canonical_df()["Fe"].tolist() == pytest.approx([.001, .53, .2])


def test_the_counts_of_masshunter_are_counts(tmp_path):
    ds = read(tmp_path, MASSHUNTER.replace("Conc. [ ppb ]", "CPS").replace("Conc.", "CPS"))
    assert "Fe" not in ds.canonical_df()
    assert any("coups" in note for note in ds.notes)


def test_a_line_that_gives_the_separator(tmp_path):
    """What Excel understands, and some software writes on top of its file."""
    df = read(tmp_path, 'sep = ","\nTest Label,Units,Zr Concentration,Zr Error1s,Rb Concentration,Rb Error1s\nA1,PPM,120,2,80,1\nA2,PPM,150,2,95,1\n').canonical_df()
    assert df["Zr"].tolist() == [120, 150]
    df = read(tmp_path, "sep=;\nSample;Zr (ppm);Rb (ppm)\nA1;120,5;80\nA2;150,5;95\n").canonical_df()
    assert df["Zr"].tolist() == [120.5, 150.5]


def test_sulfur_and_mercury_of_a_portable_xrf(tmp_path):
    ds = read(tmp_path, "Sample,S Concentration,S Error1s,Hg Concentration,Hg Error1s,Zn Concentration,Zn Error1s\nA,1200,30,12,2,300,5\nB,900,30,10,2,280,5\n")
    assert ds.canonical_df()["S"].tolist() == [1200, 900] and ds.canonical_df()["Hg"].tolist() == [12, 10]


def test_blanks_without_a_name_do_not_stop_the_reading(tmp_path):
    ds = read(tmp_path, "Type,Sample Name,Zn (ppb),Cu (ppb)\nBlank,,1,2\nUnknown,A,300,20\nUnknown,B,280,25\n")
    assert list(ds.canonical_df()["Sample"]) == ["A", "B"]


def peaks(ion, unit=None):
    head = [["Sample", "Sample Name", "Ret.Time", "Area", "Height", "Amount", "Type", "Plates"],
            ["No.", None, "min", "µS*min", "µS", unit, None, "(EP)"], [None, None, *[ion] * 6], [None, None, *["ECD_1"] * 6]]
    values = {"Chloride": (12.5, 80), "Sulphate": (30, "n.a."), "Nitrate": (4, 6)}[ion]
    return pd.DataFrame([*head, [1, "Calibration 1", 3.6, .02, .1, 1, "BMB", 5896], [2, "Spring", 3.6, 1, 9, values[0], "M", 7000],
                         [3, "River", 3.6, 2, 18, values[1], "M", 7000], [None, None, None, None, None, None, None, None], ["Average:", None, 3.6, 1, 9, 20, None, 7000]])


def test_chromeleon_one_sheet_per_ion(tmp_path):
    path = tmp_path / "ic.xlsx"
    with pd.ExcelWriter(path) as book:
        pd.DataFrame([["Sample No.", "Loaded"], ["1", "y"]]).to_excel(book, sheet_name="Sheet1", header=False, index=False)
        for ion in ("Chloride", "Nitrate", "Sulphate"):
            peaks(ion, "mg/L").to_excel(book, sheet_name=ion, header=False, index=False)
    ds = geochem.load(path)
    df = ds.canonical_df()
    assert list(df["Sample"]) == ["Spring", "River"]
    assert df["Cl"].tolist() == [12.5, 80] and df["SO4"].iloc[0] == 30 and pd.isna(df["SO4"].iloc[1]) and df["NO3"].tolist() == [4, 6]
    assert "Height" not in df
    assert any("Une feuille par ion" in note for note in ds.notes)


def test_the_height_of_a_peak_is_not_a_level(tmp_path):
    df = read(tmp_path, "Sample Name,Ret.Time,Area,Height,Cl (mg/L)\nA,3.6,1,9,12\nB,3.6,2,18,25\n").canonical_df()
    assert "Height" not in df and df["Cl"].tolist() == [12, 25]


def test_a_formula_filled_down_to_the_last_row(tmp_path):
    path = tmp_path / "long.xlsx"
    rows = [["Sample", "Zr (ppm)", "Rb (ppm)", "check"], ["A", 120, 80, 0], ["B", 150, 95, 0], *[[None, None, None, 0]] * 3000]
    pd.DataFrame(rows).to_excel(path, header=False, index=False)
    assert len(geochem.load(path).df) == 2


def test_masshunter_with_the_counts_beside_the_concentrations(tmp_path):
    """Four columns for each mode, "208  [Pb]" between brackets, one name the page does not know."""
    text = ("Sample,,,,52  Cr  [ No Gas ] ,,,,52  Cr  [ He ] ,,,,208  [Pb]  [ He ] ,,,,Total  Xq  [ He ] ,,,,45  Sc ( ISTD )  [ He ] ,\n"
            ",Rjct,Type,Sample Name" + ",CPS,CPS RSD,Conc. [ ppm ],Conc. RSD" * 4 + ",CPS,CPS RSD\n"
            ",FALSE,BlkVrfy,first" + ",32352,0.9,," * 4 + ",2402969,1.2\n"
            ",FALSE,DriftChk,check" + ",9,0.9,1,1" * 4 + ",2402969,1.2\n"
            ",FALSE,Sample,W1,948,0.5,1.5,0.7,317,0.2,1.4,0.4,456,2,0.03,1,9,9,9,9,2347451,1.2\n"
            ",FALSE,Sample,W2,248,0.5,2.5,0.7,117,0.2,2.4,0.4,256,2,0.02,1,9,9,9,9,2347451,1.2\n")
    ds = read(tmp_path, text)
    df = ds.canonical_df()
    assert list(df["Sample"]) == ["W1", "W2"]
    assert df["Cr"].tolist() == [1.5, 2.5] and df["Pb"].tolist() == [0.03, 0.02]


def test_an_icp_oes_with_a_row_for_each_line(tmp_path):
    """Syngistix: "Analyte Name" and "Reported Conc (Samp)", then the replicates."""
    rows = "".join(f"{name},ppm,{line},{value},1,{value},2,{value}\n" for name, values in {"W1": (5, 9, .4), "W2": (6, 8, .3)}.items()
                   for line, value in zip(("Al 396.153", "Fe 259.939", "Sr 421.552"), values))
    df = read(tmp_path, "Sample ID,Sample Units,Analyte Name,Reported Conc (Samp),Repl No1,Conc (Samp)1,Repl No2,Conc (Samp)2\n" + rows)
    assert [c.canonical for c in df.columns] == ["Sample", "Al", "Fe", "Sr"] or {"Sr"} <= set(df.canonical_df())
    assert len(df.df) == 2 and df.canonical_df()["Sr"].tolist() == [.4, .3]


def jeol(*analyses):
    """The report of a JEOL microprobe: three tables for each analysis. (comment, {element: (S.D. %, D.L. ppm, element %, oxide %)})"""
    text = "\nIntensity & Mass%      Group : Olivine         Sample : Fr         Page 1 \n\n\n"
    for i, (comment, elements) in enumerate(analyses, 1):
        text += (f"Unknown Specimen No. {i} \n Group        : Olivine         Sample  : Fr       \n UNK No.      :    {i}            Comment : {comment}      \n"
                 f" Stage        :    X=   17.1570  Y=   25.6005  Z=   11.6455 \n Dated on Mar  2 02:12 2017 \n WDS only       No. of accumulation : 1 \n\n"
                 "Curr.(A) : 9.833E-08 \nElement Peak(mm) Net(cps)   Bg-   Bg+  S.D.(%)   D.L.(ppm)  \n")
        text += "".join(f" {n} {e:<4}107.540  65873.2  299.4  243.4 {v[0]:8} {'?' if v[0] > 15 else ' '} {v[1]:6} \n" for n, (e, v) in enumerate(elements.items(), 1))
        text += "\n\nElement  f(chi)    If/Ip     abs-el    1/s-el      r-el      c/k-el    c/k-std\n"
        text += "".join(f" {e:<7} 0.6099    0.0036    0.6991    0.9841     1.0040     1.4425     1.0040\n" for e in elements)
        text += "\nElement  El. mass% Ox mass% Norm El%  Norm ox%  At prop  c/k-std   k-value   k-(std) \n"
        text += "".join(f" {e:<7} {v[2]:<9} {v[3]:<9} 30.10     49.91    10.975   1.0040   0.29893   1.00345  ?\n" for e, v in elements.items())
        text += " O       43.21       -       43.32       -      24.000      -         -        \n" + " " + "-" * 70 + "\nTotal:   99.75     99.75    100.00    100.00    18.120\n\n"
    return text


def test_the_full_report_of_a_jeol_microprobe(tmp_path):
    text = jeol(("ol core", {"Mg": (.09, 39, 30.02, 49.78), "Fe": (.61, 99, 7.43, 9.56), "Si": (.14, 59, 18.57, 39.72), "Cr": (17.4, 480, .0213, .0311), "Cl": (3.0, 30, .0237, .0237)}),
                ("ol rim", {"Mg": (.09, 39, 29.02, 48.12), "Fe": (.61, 99, 8.43, 10.85), "Si": (.14, 59, 18.50, 39.58), "Cr": (2.0, 48, .0684, .1), "Cl": (3.0, 30, .02, .02)}))
    ds = read(tmp_path, text, "all.txt")
    df = ds.canonical_df()
    assert list(df["Sample"]) == ["ol core", "ol rim"]
    assert df["MgO"].tolist() == [49.78, 48.12] and df["SiO2"].tolist() == [39.72, 39.58] and df["Total"].tolist() == [99.75, 99.75]
    assert df["FeO"].tolist() == [9.56, 10.85]                                     # not Fe2O3: 9.56 / 7.43
    assert df["Cr2O3"].tolist() == pytest.approx([480 / 1e4 * 1.4615 / 2, .1], rel=1e-3)      # half the detection limit
    assert df["Cl"].tolist() == [237, 200]
    assert ds.errors()["MgO"].tolist() == pytest.approx([49.78 * .0009, 48.12 * .0009], rel=1e-2)
    assert any("rapport complet" in note for note in ds.notes)


def test_the_full_report_when_iron_is_given_as_fe2o3(tmp_path):
    ds = read(tmp_path, jeol(*[(f"m{i}", {"Fe": (.61, 99, 60., 85.78), "Ti": (.14, 59, 6., 10.01)}) for i in range(3)]), "all.txt")
    assert "Fe2O3 (wt%)" in ds.df and "TiO2 (wt%)" in ds.df


def test_the_full_report_of_sulfides_has_no_oxides(tmp_path):
    ds = read(tmp_path, jeol(*[(f"py{i}", {"Fe": (.61, 99, 46.5, "-"), "S": (.14, 59, 53.3, "-"), "As": (4, 59, .3, "-")}) for i in range(3)]), "all.txt")
    assert {"Fe (wt%)", "S (wt%)", "As (wt%)"} <= set(ds.df) and "Fe2O3 (wt%)" not in ds.df
    assert ds.df["O (wt%)"].tolist() == [43.21] * 3


def test_ages_under_a_title_with_an_empty_line_between(tmp_path):
    rows = [["Standards"], [None, "Element content", None, "Ratios", None, None, None, "Ages (Ma)"], [],
            ["Spot", "U (ppm)", "Th (ppm)", "207Pb/235U", "± 2SD", "206Pb/238U", "± 2SD", "206Pb/238U", "± 2SD", "207Pb/206Pb", "± 2SD"],
            ["A - 1", 80, 30, 1.88, .1, .18, .007, 1072, 40, 1067, 68], ["A - 2", 82, 31, 1.86, .1, .181, .007, 1070, 41, 1050, 60]]
    pd.DataFrame(rows).to_excel(tmp_path / "a.xlsx", header=False, index=False)
    df = geochem.load(tmp_path / "a.xlsx").canonical_df()
    assert df["206Pb/238U age"].tolist() == [1072, 1070] and df["207Pb/206Pb age"].tolist() == [1067, 1050]
    assert df["206Pb/238U"].tolist() == [.18, .181]


# Shimadzu TOC-L and TOC-V, the short table: a column for each kind of carbon, another line for each vial
SHIMADZU = ("[Header]\t\nSystem\tTOC ASI\t\nUser\tX\t\n\n[System]\t\nInstrument Options\tTOC/ASI/IC Unit/\t\n\n[Data]\t\n"
            "Type\tAnal.\tSample Name\tSample ID\tResult(TOC)\tResult(TC)\tResult(IC)\tResult(POC)\tResult(NPOC)\tResult(TN)\tUnit\tVial\tDate / Time\t\n"
            "Unknown\tTOC\tRinse\tRinse\t8.3\t0.14\t-8.1\t\t\t\tmg/L\t0\t10/22/2021 11:07:23 AM\t\n"
            "Standard\tIC\tIC-Lab Chem\tcal\t\t\t100.0\t\t\t\tmg/L\t1, 1, 2\t10/22/2021 12:09:07 PM\t\n"
            "Unknown\tTOC\tRiver\tP1\t2.5\t12.5\t10.0\t\t\t0.4\tmg/L\t3\t10/22/2021 1:57:36 PM\t\n"
            "Unknown\tTOC\tRiver\tP2\t3.5\t14.5\t11.0\t\t\t0.6\tmg/L\t4\t10/22/2021 2:11:31 PM\t\n")

# the detailed one: a line for each injection, some of them excluded, the mean written in "Result"
INJECTIONS = ("[Header]\t\nSystem\tTOC-VCPH\t\n\n[Data]\t\n"
              "Type\tAnal.\tSample Name\tSample ID\tOrigin\tCal. Curve\tManual Dilution\tNotes\tDate / Time\tSpl. No.\tInj. No.\tAnalysis(Inj.)\tArea\tConc.\tResult\tExcluded\tInj. Vol.\t\n"
              "Standard\tNPOC\tstandard\t50 mg/L\tC:\\a.cal\t\t1.00\t\t3/2/2022 1:53:54 PM\t1\t1\tNPOC\t183.2\t50.00\t \t0\t50\t\n"
              "Unknown\tNPOC\t1\tupper\tC:\\a.cal\tC:\\b.cal\t1.00\t\t3/2/2022 2:12:42 PM\t1\t1\tNPOC\t9.8\t2.525\tNPOC:2.530mg/L\t0\t50\t\n"
              "Unknown\tNPOC\t1\tupper\tC:\\a.cal\tC:\\b.cal\t1.00\t\t3/2/2022 2:14:43 PM\t1\t2\tNPOC\t9.9\t2.535\tNPOC:2.530mg/L\t0\t50\t\n"
              "Unknown\tNPOC\t1\tupper\tC:\\a.cal\tC:\\b.cal\t1.00\t\t3/2/2022 2:16:43 PM\t1\t3\tNPOC\t99\t25.35\tNPOC:2.530mg/L\t1\t50\t\n"
              "Unknown\tNPOC\t1\tmid\tC:\\a.cal\tC:\\b.cal\t1.00\t\t3/2/2022 2:22:45 PM\t1\t1\tNPOC\t8.5\t2.177\tNPOC:2.184mg/L\t0\t50\t\n"
              "Unknown\tNPOC\t1\tmid\tC:\\a.cal\tC:\\b.cal\t1.00\t\t3/2/2022 2:24:47 PM\t1\t2\tNPOC\t8.5\t2.191\tNPOC:2.184mg/L\t0\t50\t\n")


def test_the_table_of_a_carbon_analyzer(tmp_path):
    ds = read(tmp_path, SHIMADZU, "toc.txt")
    assert list(ds.df["Sample"]) == ["River P1", "River P2"]
    assert ds.df["TOC (mg/L)"].tolist() == [2.5, 3.5] and ds.df["TN (mg/L)"].tolist() == [.4, .6] and ds.df["TIC (mg/L)"].tolist() == [10, 11]
    assert not any("POC" in str(c) for c in ds.df.columns)                         # nothing was measured there
    assert any("Shimadzu" in note for note in ds.notes)


def test_the_injections_of_a_carbon_analyzer_make_one_line(tmp_path):
    ds = read(tmp_path, INJECTIONS, "npoc.txt")
    assert list(ds.df["Sample"]) == ["1 upper", "1 mid"]
    assert ds.df["NPOC (mg/L)"].tolist() == pytest.approx([2.530, 2.184])
    assert any("1 injection" in note for note in ds.notes)


def test_the_name_of_a_vial_is_that_of_its_first_injection(tmp_path):
    """The software gives another identifier to each injection, and the checks are samples like the others for it."""
    def line(name, code, injection, value, mean, out=0):
        return f"Unknown\tIC\t{name}\t{code}\tC:\\a.cal\tC:\\b.cal\t1\t\t12/29/2021 14:55\t1\t{injection}\tIC\t9\t{value}\tIC:{mean}mg/L\t{out}\t50\n"
    text = INJECTIONS[:INJECTIONS.index("Standard\t")] + "".join([
        line("std 50mg/l", "", 1, 50.1, 50.3), line("std 50mg/l", "AB-1 ICV 1", 2, 50.6, 50.3), line("DIW", "", 1, .2, .2), line("DIW", "AB-1 ICB 1", 2, .2, .2),
        line("1 Wick", "WO-1", 1, 15.4, 15.6), line("1 Wick", "AB-1 DUP-mean 1", 2, 15.8, 15.6),
        line("2 Wick", "", 1, 16.6, 19.5, 1), line("2 Wick", "WO-2", 2, 20.4, 19.5), line("2 Wick", "AB-1 DUP-mean 2", 3, 18.7, 19.5),
        line("Pond", "P1", 1, 8, 8.1), line("Pond", "P1", 2, 8.2, 8.1), line("Pond", "P2", 1, 9, 9.1), line("Pond", "P2", 2, 9.2, 9.1)])
    ds = read(tmp_path, text, "ic.txt")
    assert list(ds.df["Sample"]) == ["1 Wick WO-1", "2 Wick WO-2", "Pond P1", "Pond P2"] and ds.df["TIC (mg/L)"].tolist() == [15.6, 19.5, 8.1, 9.1]


def test_qtegra_with_the_isotope_above_the_column_of_values(tmp_path):
    rows = [["LabBook", None, None, "Sample List", None, "88Sr", "137Ba"],
            ["Filename", "Instrument", "Evaluation", "Run", "Label", "Value（ppb）", "Value（ppb）"],
            ["a.imexp", "iCAP RQ", "eQuant", 1, "200-1", 16138.6, 20], ["a.imexp", "iCAP RQ", "eQuant", 1, "200-4", 18718.3, 30]]
    for width in (6, 7):
        pd.DataFrame([row[:width] for row in rows]).to_excel(tmp_path / "q.xlsx", header=False, index=False)
        df = geochem.load(tmp_path / "q.xlsx").canonical_df()
        assert df["Sr"].tolist() == pytest.approx([16.1386, 18.7183]) and list(df["Sample"]) == ["200-1", "200-4"]
        assert ("Ba" in df) == (width == 7)


def test_the_samples_come_before_the_calibration(tmp_path):
    with pd.ExcelWriter(tmp_path / "b.xlsx") as book:
        pd.DataFrame({"Sample": ["s1", "s2"], "Mn (ppb)": [1, 2], "As (ppb)": [3, 4], "Al (ppb)": [3, 4], "Fe (ppb)": [3, 4]}).to_excel(book, sheet_name="Calibration Std", index=False)
        pd.DataFrame({"Sample": ["w1", "w2"], "Mn (ppb)": [10, 20], "As (ppb)": [30, 40]}).to_excel(book, sheet_name="Data", index=False)
    ds = geochem.load(tmp_path / "b.xlsx")
    assert ds.sheet == "Data" and "Calibration Std" in ds.sheets


def test_the_plate_of_a_spectrophotometer_is_refused(tmp_path):
    plate = [["254", *range(1, 13)], *([letter, *(k / 10 for k in range(12))] for letter in "ABCDEFGH")]
    with pd.ExcelWriter(tmp_path / "p.xlsx") as book:
        for name in ("254", "275"):
            pd.DataFrame(plate).to_excel(book, sheet_name=name, header=False, index=False)
    with pytest.raises(ValueError, match="microplaque"):
        geochem.load(tmp_path / "p.xlsx")


def test_detection_limits_beside_the_oxides(tmp_path):
    """A microprobe gives after the total the detection limit of each element, in ppm, under its symbol alone."""
    data = read(tmp_path, "Sample,Na2O,MgO,SiO2,Al2O3,CaO,Cr2O3,FeO,NiO,Cl,Total,Na,Mg,Si,Al,Cl,Ca,Cr,Fe,Ni\n"
                 "A,0.48,14.07,51.92,1.81,18.05,0.01,12.33,0.14,0.02,98.81,263,160,606,184,122,336,,805,1112\n"
                 "B,0.44,14.60,52.10,1.60,19.00,0.02,11.20,0.05,0.01,99.01,259,166,612,181,120,340,165,811,1097\n"
                 "C,0.41,14.90,52.30,1.55,19.60,0.03,10.40,0.02,0.03,99.21,261,163,609,186,121,331,170,799,1120\n")
    assert not {"Na", "Mg", "Si", "Al", "Ca", "Cr", "Fe", "Ni"} & set(data.canonical_df())
    assert any("limites de détection" in note and "Cr" in note and "Ni" in note for note in data.notes)


def test_a_shrimp_table_with_its_names_cut_and_footnotes(tmp_path):
    """The table that goes with an Isoplot sheet: "238U/a" above "206Pb", the footnote a, and the dates under their own title."""
    path = tmp_path / "shrimp.csv"
    path.write_text("""Table S4. SIMS dates,,,,,,,,,
Zircon spot,Composition,,,Isotopic Ratios,,,,Dates,
,,,,Uncorrected,,,,Corrected,
,206Pbc %,U,Th/,238U/a,1\u03c3,207Pb/a,1\u03c3,206Pb/c,\u00b1\u03c3
,,(ppm),U,206Pb,(% err),206Pb,(% err),238U,(abs)
s-05,15.5,75.5,0.948,1428.46,6.48,0.0556,16.87,4.457,0.294
s-07,8.6,26.3,1.039,1460.17,4.95,0.0616,6.73,4.388,0.187
s-08,9.6,25.2,0.651,1366.71,9.81,0.0569,9.03,4.350,0.446
""", encoding="utf-8")
    dataset = geochem.load(path)
    df = dataset.canonical_df()
    assert df["238U/206Pb"].tolist() == [1428.46, 1460.17, 1366.71] and df["207Pb/206Pb"].iloc[0] == 0.0556
    assert df["206Pb/238U age"].tolist() == [4.457, 4.388, 4.35] and df["U"].iloc[0] == 75.5 and len(df) == 3
    errors = dataset.errors()
    assert abs(errors["238U/206Pb"].iloc[0] - 1428.46 * 0.0648) < 0.1 and errors["206Pb/238U age"].iloc[0] == 0.294


# ── Element 2 and Element XR, iCAP 6000, Chromeleon: the reports as their software writes them ──

def element_report(**conc):
    """The report of an Element: five rows for each solution, the unit at the right of each value."""
    rows = [[None, None, None, "Isotope", None, None, "Li7(LR)", None, "Fe56(MR)", None, "As75(HR)", None, "In115(LR)", None]]
    for name, values in conc.items():
        spread = [x for v in values for x in (v, "ng/mL" if v is not None else None)]
        rows += [[name.replace("_", " "), None, None, "Intensity AVG", "[cps]", None, 5000, None, 6000, None, 70, None, 90000, None],
                 [None, None, None, "Intensity STD", "[cps]", None, 50, None, 60, None, 7, None, 900, None],
                 [None, None, None, "Concentration AVG", None, None, *spread, None, None],
                 [None, None, None, "Concentration STD", None, None, *[x if isinstance(x, str) or x is None else 0.01 for x in spread], None, None],
                 [None, None, None, "Flags", None, None, "-", None, "-", None, "-", None, "-", None]]
    return [*rows, [None] * 14, ["Flags:   S=Amplifier Skipped    D=Intensity Defocussed   O=Overflow", *[None] * 13]]


@pytest.mark.parametrize("kind", ["xlsx", "txt"])
def test_the_report_of_an_element_xr(tmp_path, kind):
    rows = element_report(Cal_Std_1=(None, None, None), Post_cal_rinse=(0, 0, 0), GR_1=(1.5, 2000, 0.4), GR_2=(2.5, 3000, -0.01))
    path = tmp_path / f"run.{kind}"
    if kind == "xlsx":
        pd.DataFrame(rows).to_excel(path, header=False, index=False)
    else:
        path.write_text("\n".join("\t".join("" if c is None else str(c) for c in row) for row in rows))
    ds = geochem.load(path)
    df = ds.canonical_df()
    assert list(df["Sample"]) == ["GR 1", "GR 2"]
    assert df["Li"].tolist() == pytest.approx([0.0015, 0.0025])                          # ng/mL, in mg/L
    assert df["As"].iloc[0] == pytest.approx(0.0004) and "In" not in df
    assert df[[c for c in ("Fe", "FeOT") if c in df][0]].iloc[1] / df[[c for c in ("Fe", "FeOT") if c in df][0]].iloc[0] == pytest.approx(1.5)
    assert "Element" in ds.notes[0]


def test_an_element_xr_without_concentrations_is_said_so(tmp_path):
    rows = element_report(A=(None, None, None), B=(None, None, None))
    pd.DataFrame(rows).to_excel(tmp_path / "a.xlsx", header=False, index=False)
    with pytest.raises(ValueError, match="étalonnage"):
        geochem.load(tmp_path / "a.xlsx")


@pytest.mark.parametrize("header,name", [
    ("Li7(LR) (ng/mL)", "Li"), ("Fe56(MR) (µg/L)", "Fe"), ("As75_HR_ppb", "As"), ("La139(LR) ppb", "La"), ("Rb85_LR_conc (ppb)", "Rb"), ("Li7_LR_sd (ppb)", None), ("Li7_LR_flag", None),
    ("SO4= (mg/L)", "SO4"), ("NO3- (N) (mg/L)", "NO3")])
def test_the_names_that_the_instruments_write(header, name):
    assert recognize(header) == name


def test_the_table_report_of_an_icap(tmp_path):
    head = ["", "", "", "", "Al3961", "Al3961-2", "Ba4554", "Ca3179", "Sr4077"]
    rows = [["Horizontal Table Report"], ["Author:", "", "Published:", "2022-10-06 12:02:54"], ["Notes:"], [], head,
            ["10/5/2022  12:15:27PM", "Blank", "admin", "Method 24", " -48.3", " -172.9", " 27.7", " 4.01", " 1.2"],
            ["10/5/2022  12:19:39PM", "Std-1", "admin", "Method 24", " 285.0", " 22290.", " 19910.", " 760.3", " 88."],
            ["10/5/2022  12:44:55PM", "QC_1", "admin", "Method 24", " 1.95", " 1.65", " 1.95", " 19.6", " 1.9"],
            ["10/5/2022  12:49:03PM", "BAS-1", "admin", "Method 24", " 8.20", "F 8.40", " .110", " 7.10", " .400"],
            ["10/5/2022  12:53:03PM", "BAS-2", "admin", "Method 24", " 8.60", " 8.70", " .150", " 7.50", " .500"]]
    pd.DataFrame(rows).to_excel(tmp_path / "icap.xlsx", header=False, index=False)
    ds = geochem.load(tmp_path / "icap.xlsx")
    assert ds.without_unit and set(ds.without_unit.values()) >= {"Al", "Ba", "Ca", "Sr"}         # the unit is that of the method: it is asked
    df = ds.read_as({raw: (name, "ppm") for raw, name in ds.without_unit.items()}).canonical_df()
    assert list(df["Sample"]) == ["BAS-1", "BAS-2"] and df["Ba"].tolist() == [0.11, 0.15] and df["Sr"].tolist() == [0.4, 0.5]


@pytest.mark.parametrize("units_first", [True, False])
def test_the_summary_of_chromeleon(tmp_path, units_first):
    amounts = ["Amount "] * 3
    ions, detector, units = ["", "", "Flouride", "Chloride", "Sulfate"], ["", "", *["CD_1_Total"] * 3], ["", "", *["mg/L"] * 3]
    rows = [["", "Anion Summary Report"], [], ["No. ", "Sample Name ", *amounts], *([units, ions, detector] if units_first else [[], detector, ions, units]),
            [1, "RINSE", "n.a.", "n.a.", "n.a."], [2, "Standard 5 ppm", 5, 5, 5], [3, "Spring", 0.2, 12, 30], [4, "River", "n.a.", 9, 22]]
    pd.DataFrame(rows).to_excel(tmp_path / "ic.xlsx", header=False, index=False)
    df = geochem.load(tmp_path / "ic.xlsx").canonical_df()
    assert list(df["Sample"]) == ["Spring", "River"]
    assert df["Cl"].tolist() == [12, 9] and df["SO4"].tolist() == [30, 22] and df["F"].iloc[0] == 0.2


def test_the_peaks_of_one_injection_are_not_a_profile(tmp_path):
    rows = [["No.", "Time", "Peak Name", "Peak Type", "Area", "Height", "Amount"], [1, 3.2, "Fluoride", "BMB", 11.7, 67.8, 24.9], [2, 4.5, "Chloride", "BMB", 7.5, 55, 25]]
    ds = read(tmp_path, "\n".join(",".join(map(str, row)) for row in rows))
    assert "Height" not in [c.canonical for c in ds.columns]


def test_the_checks_of_a_laboratory_with_the_name_of_their_batch(tmp_path):
    names = ["AB-220630-02 ICV 1", "AB-220630-02 ICB 1", "AB-220630-02 ICSA 1", "AB-220630-02 ICSAB 1", "AB-220630-02 CCV-L 1", "CCB_r02", "5% HNO3 Rinse", "5% HNO3 QC Blk", "100 ppb Hg QC Std",
             "Diluent Blank 2", "AB-250410-01 Cal Std 1 1", "1p_post cal rinse", "WO-22253-03-A-1", "ICSU-12", "MB-1", "Blanco 3", "CCV-Pluton basalt"]
    df = read(tmp_path, "Sample,Zr (ppm),Rb (ppm)\n" + "".join(f"{n},{i + 1},{i + 2}\n" for i, n in enumerate(names))).canonical_df()
    assert list(df["Sample"]) == names[12:]


def test_the_isotopes_of_an_elemental_analyzer(tmp_path):
    ds = read(tmp_path, "ID,Name,Sample Type,Reference δ¹³C (‰),%N,δ¹⁵NAir (‰),%C,δ¹³CVPDB (‰)\n1,MT,Blank,,0.01,,0.01,\n2,USGS 40,IRMS SRM,-26.39,9.5,-4.5,40.8,-26.4\n3,S1,Sample,,0.2,4,2.1,-27.1\n4,S2,Sample,,0.3,5,3.1,-25.9\n")
    from geochem.organic import organic
    found = organic(ds.canonical_df(keep=ds.unknown))
    assert found["d13C"].dropna().tolist()[-2:] == [-27.1, -25.9] and found["TOC"].tolist()[-2:] == [2.1, 3.1] and found["TN"].tolist()[-2:] == [0.2, 0.3]


def test_an_element_writes_no_unit_beside_a_rinse(tmp_path):
    rows = element_report(Rinse=(0, 0, 0), GR_1=(1.5, 2000, 0.4))
    rows[3] = [None if c == "ng/mL" else c for c in rows[3]]
    pd.DataFrame(rows).to_excel(tmp_path / "a.xlsx", header=False, index=False)
    ds = geochem.load(tmp_path / "a.xlsx")
    assert [c for c in ds.df.columns if c.startswith("Li7") and "error" not in c] == ["Li7(LR) (µg/L)"] and not ds.without_unit


def test_the_sheet_of_the_ions_rather_than_the_form_of_one_injection(tmp_path):
    with pd.ExcelWriter(tmp_path / "ic.xlsx") as book:
        pd.DataFrame([["Sample Name:", "Spring"], ["Injection Type:", "Unknown"], ["Run Time:", 17], ["Operator:", "x"]]).to_excel(book, sheet_name="Peak Analysis", header=False, index=False)
        pd.DataFrame([["No. ", "Name ", "Amount ", "Amount "], ["", "", "Chloride", "Sulfate"], [1, "Spring", 12, 30], [2, "River", 9, 22]]).to_excel(book, sheet_name="Summary", header=False, index=False)
    ds = geochem.load(tmp_path / "ic.xlsx")
    assert ds.without_unit == {"Chloride": "Cl", "Sulfate": "SO4"}


def test_a_shimadzu_table_saved_as_a_workbook(tmp_path):
    rows = [["[Header]"], ["System", "TOC-L"], [], ["[Data]"], ["Type", "Anal.", "Sample Name", "Sample ID", "Origin", "Result(TOC)", "Result(TN)", "Unit"],
            ["Standard", "TOC", "std 5", "", "a", "", "", "mg/L"], ["Unknown", "TOC", "Lake", "L1", "a", 4.2, 0.3, "mg/L"], ["Unknown", "TOC", "River", "R1", "a", 5.5, 0.6, "mg/L"]]
    pd.DataFrame(rows).to_excel(tmp_path / "toc.xlsx", header=False, index=False)
    ds = geochem.load(tmp_path / "toc.xlsx")
    assert list(ds.df["Sample"]) == ["Lake L1", "River R1"] and "TOC (mg/L)" in ds.df


def traverse(names, x, y, header):
    """Olivines measured point after point: the name, MgO, FeO, SiO2, then the stage."""
    rows = [f"{name},{45 + i % 3 / 10},{13 - i % 3 / 10},39.5,97.6,{a:.4f},{b:.4f}" for i, (name, a, b) in enumerate(zip(names, x, y))]
    return "\n".join([header, *rows]) + "\n"


def test_the_stage_of_a_microprobe_gives_the_distance_along_a_traverse(tmp_path):
    """A JEOL gives the stage in mm, a CAMECA in µm: neither says how far each point is from the first one."""
    names = [f"OL1_{i}" for i in range(1, 11)] + [f"OL2_{i}" for i in range(1, 9)]
    x = [12 + .003 * i for i in range(10)] + [40 + .005 * i for i in range(8)]
    y = [55 + .004 * i for i in range(10)] + [21.0] * 8
    for header, k in (("Comment,MgO,FeO,SiO2,Total,X,Y", 1), ("Comment,MgO,FeO,SiO2,Total,X (mm),Y (mm)", 1), ("Comment,MgO,FeO,SiO2,Total,Stage X,Stage Y", 1),
                      ("Comment,MgO,FeO,SiO2,Total,X (µm),Y (µm)", 1000)):
        ds = read(tmp_path, traverse(names, [k * v for v in x], [k * v for v in y], header), "t.csv")
        df = ds.canonical_df()
        assert df["Distance"].tolist() == pytest.approx([5 * i for i in range(10)] + [5 * i for i in range(8)], abs=.01), header
        assert "Y" not in df and any("platine" in note for note in ds.notes)
    ds = read(tmp_path, traverse(names, [round(1000 * v) for v in x], [round(1000 * v) for v in y], "Comment,MgO,FeO,SiO2,Total,X,Y").replace(".0000", ""), "cameca.csv")
    assert ds.canonical_df()["Distance"].iloc[9] == pytest.approx(45, abs=.01)


def test_spots_here_and_there_are_no_traverse(tmp_path):
    names = [f"OL{i}" for i in range(1, 13)]
    ds = read(tmp_path, traverse(names, [12 + (i * 7 % 5) for i in range(12)], [50 + (i * 3 % 7) for i in range(12)], "Comment,MgO,FeO,SiO2,Total,X,Y"), "t.csv")
    assert "Distance" not in ds.canonical_df()


def test_spots_beside_a_traverse_have_no_distance(tmp_path):
    names = ["San Carlos", "San Carlos", *[f"OL1 line {i}" for i in range(1, 9)], "San Carlos"]
    x = [70, 70.02, *[12 + .01 * i for i in range(8)], 70.1]
    ds = read(tmp_path, traverse(names, x, [50.0] * 11, "Comment,MgO,FeO,SiO2,Total,X,Y"), "t.csv")
    distance = ds.canonical_df()["Distance"]
    assert distance.dropna().tolist() == pytest.approx([10 * i for i in range(8)], abs=.01)


def counted(tmp_path, calibration="Calibration Std", samples="Run_count_data"):
    """A workbook of counts: the run, the solutions of the calibration in ppb, the internal standards, a sheet of calculations."""
    head = ["Number", None, "Rjct", "Data File", "Acq. Date-Time", "Type", "Level", "Sample Name"]
    rows = [("CalBlk", "0 ppb"), ("CalStd", "5 ppb"), *[("Sample", name) for name in ("W1", "W2", "W3", "W4")]]
    first = [[i, None, False, f"{i:03}SMPL.d", "16/11/2023 11:31", kind, None, name] for i, (kind, name) in enumerate(rows, 1)]
    elements, istd = ["55  Mn  [ He ] ", "75  As  [ He ] ", "56  Fe  [ He ] "], ["45  Sc ( ISTD )  [ He ] ", "103  Rh ( ISTD )  [ He ] "]

    def run(names):
        return [[None, "Sample", *[None] * 6, *[cell for name in names for cell in (name, None)]], head + ["CPS", "CPS RSD"] * len(names),
                *[row + [cell for k in range(len(names)) for cell in (1000. * i + 10 * k, 1.5)] for i, row in enumerate(first, 1)]]

    drift = run(istd)
    drift = [row + extra for row, extra in zip(drift, [[None, "Sc", "Y", "Tb", "Bi"], [None] * 5, *[[None, *[98. + i] * 4] for i in range(len(first))]])]
    one = run(elements[:1])                                                     # corrected by hand: the same names three times
    one = [[*row, None, *row, None, *row] for row in one]
    solutions = [["Calibration Standards"], ["Name", "Mass", "Unit", 1, 2, 3], [None, None, None, "HNO3", "Mix x100", "Mix x10"],
                 *[[name, mass, "ppb", 0, 5, 50] for name, mass in (("Mn", 55), ("As", 75), ("Al", 27), ("Fe", 56))]]
    path = tmp_path / "counts.xlsx"
    with pd.ExcelWriter(path) as book:
        for name, cells in {samples: run(elements + istd), calibration: solutions, "Internal_Drift": drift, "Mn_Drift": one}.items():
            pd.DataFrame(cells).to_excel(book, sheet_name=name, header=False, index=False)
    return path


@pytest.mark.parametrize("calibration", ["Calibration Std", "Standards", "Calibration", "Étalonnage"])
def test_a_workbook_of_counts_opens_on_the_samples(tmp_path, calibration):
    """The solutions of the calibration have more elements in ppb than the run, which has none."""
    ds = geochem.load(counted(tmp_path, calibration))
    assert ds.sheet == "Run_count_data"
    assert list(ds.canonical_df()["Sample"]) == ["W1", "W2", "W3", "W4"]
    assert any("coups" in note for note in ds.notes)
    assert calibration in ds.sheets                                              # still there to be chosen


def test_the_sheet_of_the_calibration_is_read_when_asked_for(tmp_path):
    ds = geochem.load(counted(tmp_path), "Calibration Std")
    assert ds.sheet == "Calibration Std" and "Mn" in ds.canonical_df()


def test_a_workbook_with_only_standards_is_still_read(tmp_path):
    path = tmp_path / "standards.xlsx"
    with pd.ExcelWriter(path) as book:
        pd.DataFrame({"Sample": ["R1", "R2"], "Zr (ppm)": [120, 80], "Rb (ppm)": [50, 60]}).to_excel(book, sheet_name="Standards", index=False)
        pd.DataFrame({"Site": ["here", "there"], "Remark": ["dry", "wet"]}).to_excel(book, sheet_name="Notes", index=False)
    assert geochem.load(path).sheet == "Standards"
