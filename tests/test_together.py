"""Several tables that are one: the sheets of a workbook, the files of an instrument."""
import pandas as pd
import pytest

import geochem
from geochem.recognizer import CORRELATION, ERROR


@pytest.fixture
def book(tmp_path):
    def read(sheet=None, **sheets):
        path = tmp_path / "t.xlsx"
        with pd.ExcelWriter(path) as writer:
            for name, rows in sheets.items():
                pd.DataFrame(rows).to_excel(writer, sheet_name=name.replace("_", "-"), header=False, index=False)
        return geochem.load(path, sheet)
    return read


@pytest.fixture
def files(tmp_path):
    def read(**texts):
        paths = []
        for name, text in texts.items():
            paths.append(tmp_path / f"{name}.csv")
            paths[-1].write_text(text, encoding="utf-8")
        return geochem.load_together(paths)
    return read


HEADER = ["Sample", "SiO2", "MgO", "Zr"]
NORTH, SOUTH = [HEADER, ["N1", 55, 4, 100], ["N2", 56, 5, 110]], [HEADER, ["S1", 60, 2, 200], ["S2", 61, 1, 210], ["S3", 62, 1, 220]]


# ── Sheets ────────────────────────────────────────────────────────────────────

def test_sheets_with_the_same_columns_are_one_table(book):
    data = book(North=NORTH, South=SOUTH)
    df = data.canonical_df(keep=data.unknown)
    assert list(df["Sample"]) == ["N1", "N2", "S1", "S2", "S3"] and list(df["Zr"]) == [100, 110, 200, 210, 220]
    assert list(df["Feuille"]) == ["North"] * 2 + ["South"] * 3
    assert data.origins == ["North"] * 2 + ["South"] * 3 and data.lines == [2, 3, 2, 3, 4]
    assert data.sheet == "*" and data.together == ["North", "South"] and data.sheets == ["North", "South"]
    assert any("North, South" in n for n in data.notes)


def test_one_of_them_can_still_be_read_alone(book):
    data = book("South", North=NORTH, South=SOUTH)
    assert data.sheet == "South" and data.together == ["North", "South"] and len(data.df) == 3 and data.origins == []


@pytest.mark.parametrize("name, rows", [
    ("Standards", [HEADER, ["BCR-2", 54, 3.6, 188]]),                         # not samples
    ("South", [HEADER, ["N1", 60, 2, 200], ["N2", 61, 1, 210]]),             # the same samples again
    ("South", [[*HEADER, "Sr"], ["S1", 60, 2, 200, 4], ["S2", 61, 1, 210, 5]])])
def test_doubtful_sheets_are_put_together_only_when_asked(book, name, rows):
    data = book(North=NORTH, **{name: rows})
    assert data.sheet != "*" and data.together == ["North", name]
    both = book("*", North=NORTH, **{name: rows})
    assert both.sheet == "*" and len(both.df) == len(rows) + 1


def test_the_sheet_of_standards_stays_out(book):
    data = book(North=NORTH, South=SOUTH, Standard_data=[HEADER, ["BCR-2", 54, 3.6, 188]])
    assert data.sheet == "*" and data.together == ["North", "South"] and len(data.df) == 5
    assert any("Standard-data" in n and "côté" in n for n in data.notes)


@pytest.mark.parametrize("name", ["Marked as altered", "Rejected analyses", "Exclus", "Outliers"])
def test_what_the_author_set_apart_stays_apart(book, name):
    data = book(**{"Primary": NORTH, name: SOUTH})
    assert data.sheet != "*" and data.together == ["Primary", name]


def test_a_sheet_that_explains_the_columns_is_not_data(book):
    data = book(Definitions=[["Sample", "SiO2", "MgO", "Zr", "Sr"], ["Unique identifier", "Silica", "Magnesia", "By XRF", "By XRF"], ["Text", *["Number"] * 4]],
                Data=NORTH)
    assert data.sheet == "Data" and data.sheets == ["Data"] and len(data.df) == 2


def test_a_sheet_without_chemistry_beside_them(book):
    data = book(Places=[["Sample", "Latitude", "Longitude"], ["N1", 45.1, 3.2], ["S1", 44.1, 3.9]], North=NORTH, South=SOUTH)
    assert data.sheet == "*" and len(data.df) == 5
    assert data.canonical_df().set_index("Sample").loc["S1", "Latitude"] == 44.1


def test_analyses_only_numbered_are_not_the_same(book):
    data = book(DYZ_1=[["Spot", "Best age (Ma)", "±"], *[[i, 300 + i, 3] for i in range(4)]],
                DYZ_2=[["Spot", "Best age (Ma)", "±"], *[[i, 900 + i, 9] for i in range(4)]])
    assert data.sheet == "*" and len(data.canonical_df()) == 8


def test_sheets_without_common_columns_stay_apart(book):
    data = book(Rocks=NORTH, Olivine=[["Sample", "NiO", "CaO"], ["ol-1", 0.3, 0.2], ["ol-2", 0.4, 0.2]])
    assert data.together == [] and len(data.df) == 2
    with pytest.raises(ValueError, match="mêmes colonnes"):
        book("*", Rocks=NORTH, Olivine=[["Sample", "NiO", "CaO"], ["ol-1", 0.3, 0.2]])


def test_majors_and_traces_of_two_regions(book):
    data = book("*", Maj_N=[["Sample", "SiO2", "MgO"], ["N1", 55, 4], ["N2", 56, 5]], Maj_S=[["Sample", "SiO2", "MgO"], ["S1", 60, 2]],
                Tr_N=[["Sample", "Zr", "La"], ["N1", 100, 10], ["N2", 110, 11]], Tr_S=[["Sample", "Zr", "La"], ["S1", 200, 20]])
    df = data.canonical_df().set_index("Sample")
    assert len(df) == 3 and df.loc["S1", ["SiO2", "Zr", "La"]].tolist() == [60, 200, 20]


# ── Files ─────────────────────────────────────────────────────────────────────

def test_files_of_an_instrument(files):
    data = files(run1="Sample,Zr ppm,La ppm\nA,100,<2\nB,110,12\n", run2="Sample,La ppm,Zr ppm\nC,20,200\n")
    df = data.canonical_df(keep=data.unknown)
    assert list(df["Zr"]) == [100, 110, 200] and list(df["La"]) == [1, 12, 20]
    assert list(df["Fichier"]) == ["run1"] * 2 + ["run2"] and data.origins[0] == "run1.csv" and data.lines == [2, 3, 2] and data.sheets == []


def test_files_of_the_same_name_but_the_extension(tmp_path):
    for name, row in (("a.csv", "A,100,10"), ("a.txt", "B,200,20")):
        (tmp_path / name).write_text(f"Sample,Zr,La\n{row}\n")
    data = geochem.load_together([tmp_path / "a.csv", tmp_path / "a.txt"])
    assert list(data.df["Fichier"]) == ["a.csv", "a.txt"]


def test_units_of_each_file(files):
    df = files(a="Sample,Zr ppm,Ni ppm\nA,100,30\n", b="Sample,Zr (wt%),Ni (ppb)\nB,0.02,40000\n").canonical_df()
    assert list(df["Zr"]) == pytest.approx([100, 200]) and list(df["Ni"]) == pytest.approx([30, 40])


def test_an_oxide_and_its_element(files):
    df = files(a="Sample,TiO2 (wt%),MgO (wt%)\nA,1,3\n", b="Sample,TiO2 (ppm),MgO (ppm)\nB,20000,40000\n").canonical_df()
    assert list(df["TiO2"]) == pytest.approx([1, 2]) and list(df["MgO"]) == pytest.approx([3, 4])


def test_headers_of_each_file(files):
    df = files(a="Sample,Zr90_ppm_mean,La139_ppm_mean\nA,100,10\n", b="Name,Zr (ppm),La (ppm)\nB,200,20\n").canonical_df()
    assert list(df["Sample"]) == ["A", "B"] and list(df["Zr"]) == [100, 200] and list(df["La"]) == [10, 20]


def test_two_columns_of_the_same_thing_are_not_mixed(files):
    header = "Sample,U ppm,204corr 206Pb/238U Age,1s err,207corr 206Pb/238U Age,1s err\n"
    data = files(a=header + "A,1,300,3,,\nB,1,310,3,311,4\nC,1,320,3,321,4\n", b=header + "D,1,,,401,4\nE,1,410,3,411,4\nF,1,,,421,4\n")
    df = data.canonical_df()
    assert [c.raw_name for c in data.columns if c.canonical == "206Pb/238U age"] == ["204corr 206Pb/238U Age", "207corr 206Pb/238U Age"]
    assert df["206Pb/238U age"].fillna(0).tolist() == [0, 311, 321, 401, 411, 421]
    assert df["206Pb/238U age" + ERROR].fillna(0).tolist() == [0] + [8] * 5


def test_a_column_goes_under_the_one_that_is_drawn(files):
    df = files(a="Sample,La,La139_ppm_mean,Zr\nA,,10,1\nB,11,11,1\n", b="Sample,La,Zr\nC,20,2\n").canonical_df()
    assert list(df["La"]) == [10, 11, 20]


def test_decimal_commas_in_one_of_them(files):
    df = files(a="Sample;Zr ppm;La ppm\nA;100,5;1,234\nB;90,25;2,5\n", b="Sample,Zr ppm,La ppm\nC,200.5,1.234\n").canonical_df()
    assert list(df["Zr"]) == [100.5, 90.25, 200.5] and list(df["La"]) == [1.234, 2.5, 1.234]


def test_decimal_commas_of_ratios_and_their_errors(files):
    df = files(a="Sample;207Pb/235U;1σ (%);206Pb/238U;1σ (%);rho\nA;0,5;1,250;0,07;1,125;0,4\n",
               b="Sample,207Pb/235U,1σ (%),206Pb/238U,1σ (%),rho\nB,0.5,1.25,0.07,1.125,0.4\n").canonical_df()
    assert df.iloc[0, 1:-1].tolist() == pytest.approx(df.iloc[1, 1:-1].tolist())
    assert list(df["206Pb/238U" + ERROR]) == pytest.approx([.07 * .0225] * 2)


def test_errors_follow_their_element_whatever_the_order(files):
    data = files(a="Sample,Zr,1σ,La,1σ\nA,100,1,10,2\nB,100,1,10,2\n", b="Sample,La,1σ,Zr,1σ\nC,20,4,200,3\n")
    errors = data.errors()
    assert list(errors["Zr"]) == [1, 1, 3] and list(errors["La"]) == [2, 2, 4]


def test_errors_of_ratios_in_percent_or_not(files):
    """And their correlation, that is not an error."""
    a = "Sample,207Pb/235U,1σ,206Pb/238U,1σ,rho\nA,0.5,0.01,0.07,0.0007,0.4\nB,0.6,0.01,0.08,0.0008,0.5\n"
    b = "Sample,207Pb/235U,1σ (%),206Pb/238U,1σ (%),rho\nC,0.5,2,0.07,1,0.7\n"
    df = files(a=a, b=b).canonical_df()
    assert list(df["206Pb/238U" + ERROR]) == pytest.approx([.0014, .0016, .0014]) and list(df["207Pb/235U" + ERROR]) == pytest.approx([.02] * 3)
    assert [list(df[c]) for c in df if c.endswith(CORRELATION)] == [[.4, .5, .7]]


def test_errors_at_another_level(files):
    data = files(a="Sample,Zr,Zr 1σ,La\nA,100,1,10\n", b="Sample,Zr (wt%),Zr 2SE (%),La\nB,0.02,6,20\n")
    assert list(data.errors()["Zr"]) == pytest.approx([1, 6])


def test_errors_given_otherwise_are_told_and_left_out(files):
    data = files(a="Sample,Zr,Zr 1σ,La\nA,100,1,10\n", b="Sample,Zr,Zr error,La\nB,200,6,20\n")
    assert data.errors()["Zr"].iloc[0] == 1 and pd.isna(data.errors()["Zr"].iloc[1])
    assert any("Zr error" in n and "b.csv" in n for n in data.notes)


def test_an_element_that_only_one_has_keeps_its_error(files):
    data = files(a="Sample,Zr,1σ,La\nA,100,1,10\n", b="Sample,Zr,1σ,La,1σ,Sr,1σ\nB,200,6,20,5,300,7\n")
    errors = data.errors()
    assert errors["Zr"].tolist() == [1, 6] and errors["La"].iloc[1] == 5 and errors["Sr"].iloc[1] == 7


def test_ages_of_two_sessions(files):
    header = "Sample,206Pb/238U age (Ma),2σ,207Pb/206Pb age (Ma),2σ\n"
    df = files(a=header + "g1,300,4,310,8\n", b=header + "g2,500,6,510,9\n").canonical_df()
    assert list(df["206Pb/238U age"]) == [300, 500] and list(df["207Pb/206Pb age" + ERROR]) == [8, 9]


def test_majors_in_a_file_and_traces_in_another(files):
    data = files(majors="Sample,SiO2,MgO\nA,55,4\nB,60,2\n", traces="Sample,Zr,La\nB,200,20\nA,100,10\n")
    df = data.canonical_df().set_index("Sample")
    assert df.loc["A", "Zr"] == 100 and df.loc["B", "SiO2"] == 60 and "Fichier" not in data.df
    assert any("traces.csv" in n for n in data.notes)


def test_files_that_do_not_go_together(files, tmp_path):
    data = files(a="Sample,Zr,La\nA,100,10\nB,1,2\n", b="Sample,SiO2,MgO\nZ,50,3\n", c="nothing here\n")
    assert len(data.df) == 2 and any("b.csv" in n for n in data.notes) and any("c.csv" in n for n in data.notes)
    (tmp_path / "x.csv").write_text("")
    with pytest.raises(ValueError, match="x.csv"):
        geochem.load_together([tmp_path / "x.csv", tmp_path / "x.csv"])


def test_the_same_file_twice_counts_once(files):
    text = "Sample,Zr,La\nA,100,10\nB,1,2\n"
    data = files(a=text, a_copy=text)
    assert len(data.df) == 2 and any("a_copy.csv" in n for n in data.notes)


def test_a_single_file(tmp_path):
    (tmp_path / "a.csv").write_text("Sample,Zr,La\nA,100,10\n")
    data = geochem.load_together([tmp_path / "a.csv"])
    assert len(data.df) == 1 and data.origins == [] and "Fichier" not in data.df


def test_columns_read_otherwise_in_all_the_files(files):
    data = files(a="Sample,Zr,La,Zirconio\nA,100,10,7\n", b="Sample,Zr,La,Zirconio\nB,200,20,8\n")
    assert list(data.read_as({"Zirconio": "Hf"}).canonical_df()["Hf"]) == [7, 8]


def test_the_command_line_takes_several_files(tmp_path, monkeypatch, capsys):
    from geochem import cli
    for name, row in (("a", "A,100,10"), ("b", "B,200,20")):
        (tmp_path / f"{name}.csv").write_text(f"Sample,Zr,La\n{row}\n")
    monkeypatch.setattr("sys.argv", ["geochem-autoplotter", str(tmp_path / "a.csv"), str(tmp_path / "b.csv"), "--summary"])
    cli.main()
    assert "a.csv, b.csv" in capsys.readouterr().out
