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
