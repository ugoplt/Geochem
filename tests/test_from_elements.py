"""A table of elements, as a portable XRF, an EDS or an ICP gives it, has the figures of the oxides. Values are invented."""
import numpy as np
import pytest

from geochem.recognizer import load

ROCK = {"Si": 25e4, "Ti": 5e3, "Al": 8e4, "Fe": 4e4, "Mn": 900, "Mg": 2e4, "Ca": 3e4, "Na": 2e4, "K": 2e4, "P": 900, "Zr": 150, "Rb": 80}


def table(tmp_path, columns, more="", rows=6):
    path = tmp_path / "run.csv"
    path.write_text("Sample," + ",".join(columns) + "\n" + "\n".join(f"S{i}," + ",".join(str(v * (1 + i / 50)) for v in columns.values()) for i in range(rows)) + more)
    return load(path)


def ppm(**changes):
    return {f"{e} (ppm)": v for e, v in {**ROCK, **changes}.items() if v is not None}


def test_the_oxides_come_from_the_elements(tmp_path):
    data = table(tmp_path, ppm())
    df = data.canonical_df()
    assert df["SiO2"][0] == pytest.approx(25 / 0.46743, rel=1e-3) and df["K2O"][0] == pytest.approx(2 / 0.83013, rel=1e-3)
    assert df["FeOT"][0] == pytest.approx(4 / 0.77731, rel=1e-3)                 # these instruments do not tell Fe2+ from Fe3+
    assert df["Si"][0] == 25e4 and df["K"][0] == 2e4                             # what was measured is still there
    note, = [n for n in data.notes if "Oxydes calculés" in n]
    assert "SiO2" in note and "FeOT" in note and "Zr" not in note


def test_only_what_is_missing_is_calculated(tmp_path):
    """A Bruker gives some as oxides and others as elements."""
    columns = {"MgO (%)": 2, "Al2O3 (%)": 14, "SiO2 (%)": 55, "K2O (%)": 2.5, "K (ppm)": 1000, "Ca (%)": 3, "Ti (%)": 0.4, "Fe (%)": 4}
    df = table(tmp_path, columns).canonical_df()
    assert df["K2O"][0] == 2.5 and df["CaO"][0] == pytest.approx(3 / 0.71469, rel=1e-3) and {"TiO2", "FeOT"} <= set(df)


@pytest.mark.parametrize("columns", [
    ppm(Si=None),                                                                          # an ICP after an acid attack, that loses the silica
    {"Si (ppm)": 153000, "Zr (ppm)": 480000, "Ti (ppm)": 12, "Hf (ppm)": 9000, "P (ppm)": 300, "Ca (ppm)": 30},       # a zircon
    {"Ca (ppm)": 390000, "P (ppm)": 180000, "Si (ppm)": 400, "Mn (ppm)": 900, "Sr (ppm)": 500},                       # an apatite
    {"Ca (mg/L)": 60, "Mg (mg/L)": 12, "Na (mg/L)": 20, "K (mg/L)": 3, "Si (mg/L)": 8, "HCO3 (mg/L)": 180},           # a water
])
def test_not_when_it_is_no_analysis_of_a_silicate(tmp_path, columns):
    data = table(tmp_path, columns)
    assert not {"SiO2", "TiO2", "CaO", "K2O"} & set(data.canonical_df()) and not any("Oxydes calculés" in n for n in data.notes)


def test_an_oxide_already_there_is_never_replaced(tmp_path):
    columns = {"SiO2 (%)": 55, "Al2O3 (%)": 15, "Fe2O3 (%)": 8, "CaO (%)": 6, "Fe (ppm)": 1000, "Ca (ppm)": 1000, "TiO2 (%)": 1}
    data = table(tmp_path, columns)
    assert "FeOT" not in data.canonical_df() and data.canonical_df()["CaO"][0] == 6 and not any("Oxydes calculés" in n for n in data.notes)


def test_the_errors_follow(tmp_path):
    columns = {k: v for e, x in ROCK.items() for k, v in ((f"{e} (ppm)", x), (f"{e} SD (ppm)", x / 10))}
    data = table(tmp_path, columns)
    df, errors = data.canonical_df(), data.errors()
    assert np.allclose(errors["SiO2"] / df["SiO2"], 0.1) and np.allclose(errors["FeOT"] / df["FeOT"], 0.1)


def test_a_sample_without_silica_has_no_oxide_of_silicon(tmp_path):
    data = table(tmp_path, ppm(), more="\nS9,," + ",".join(str(v) for v in list(ROCK.values())[1:]))
    df = data.canonical_df()
    assert np.isnan(df["SiO2"].iloc[-1]) and df["K2O"].iloc[-1] > 0


def test_an_element_read_otherwise_changes_what_is_calculated(tmp_path):
    data = table(tmp_path, ppm()).read_as({"Si (ppm)": None})
    assert "SiO2" not in data.canonical_df() and not any("Oxydes calculés" in n for n in data.notes)


def test_a_table_with_dates_and_elements_and_all_their_errors(tmp_path):
    columns = {k: v for e, x in ROCK.items() for k, v in ((f"{e} (ppm)", x), (f"{e} SD (ppm)", x / 10))}
    columns |= {"207Pb/235U": 0.75, "207Pb/235U 2SE": 0.02, "206Pb/238U": 0.092, "206Pb/238U 2SE": 0.002}
    data = table(tmp_path, columns)
    assert data.errors()["206Pb/238U"][0] == pytest.approx(0.001) and np.allclose(data.errors()["SiO2"] / data.canonical_df()["SiO2"], 0.1)
