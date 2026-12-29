"""Files as an instrument leaves them, before anyone cleans them. The values are invented."""
import io

import pandas as pd
import pytest

import geochem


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
