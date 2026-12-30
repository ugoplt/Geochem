"""From what an ICP-MS measured in a solution to what the rock contains. The values are invented."""
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem import solution
from geochem.solution import Settings

RUN = """Sample Name,Type,Total Dil.,La139 (ppb),La139 RSD,Sr88 (ppb),Pb208 (ppb),Zr90 (ppb)
Cal Blk,CalBlk,1,0,,0,0,0
Cal Std 1,CalStd,1,10,1,10,10,10
Procedural blank 1,Sample,1,0.010,10,0.10,0.20,0.01
Procedural blank 2,Sample,1,0.012,10,0.12,0.24,0.01
Procedural blank 3,Sample,1,0.014,10,0.14,0.22,0.01
BCR-2,Sample,1,5.012,1,68.12,2.02,37.41
GR-1,Sample,1,2.012,2,20.12,0.23,<0.005
GR-2,Sample,1,4.012,1,40.12,4.22,20.01
"""


def load(tmp_path, text=RUN, name="run.csv"):
    (tmp_path / name).write_text(text, encoding="utf-8")
    return geochem.load(tmp_path / name)


def done(tmp_path, text=RUN, **given):
    found = solution.dilute(load(tmp_path, text), Settings(**{"mass": 0.1, "volume": 50, **given}))
    return found, found.table.set_index("Sample")


def test_the_rows_of_the_blanks_are_kept_beside_the_table(tmp_path):
    ds = load(tmp_path)
    assert list(ds.df["Sample Name"]) == ["BCR-2", "GR-1", "GR-2"]
    assert list(ds.apart["Sample Name"]) == ["Cal Blk", "Cal Std 1", "Procedural blank 1", "Procedural blank 2", "Procedural blank 3"]


def test_what_is_offered(tmp_path):
    can = solution.choices(load(tmp_path))
    assert can["offered"] and can["blanks"] == ["Cal Blk", "Procedural blank 1", "Procedural blank 2", "Procedural blank 3"]
    assert can["first"]["blanks"] == ["Procedural blank 1", "Procedural blank 2", "Procedural blank 3"]
    assert can["names"] == ["BCR-2", "GR-1", "GR-2"]


def test_the_concentration_in_the_rock(tmp_path):
    found, table = done(tmp_path)
    # (4.012 - 0.012) µg/L x 50 mL / 0.1 g = 2000 ng/g
    assert table.loc["GR-2", "La139 (ppm)"] == pytest.approx(2.0)
    assert table.loc["BCR-2", "Sr88 (ppm)"] == pytest.approx(34.0)
    assert list(table.index) == ["BCR-2", "GR-1", "GR-2"]


def test_what_is_below_three_sigma_of_the_blanks_is_a_limit(tmp_path):
    _, table = done(tmp_path)
    # the blanks of Pb: 0.20, 0.24, 0.22, so 3σ = 0.06 µg/L, 0.03 ppm in the rock; the sample has 0.01 µg/L more than them
    assert table.loc["GR-1", "Pb208 (ppm)"] == "<0.03"
    assert table.loc["GR-1", "Zr90 (ppm)"] == "<0.0025"                      # already below in the file, by the factor
    assert table.loc["GR-2", "Pb208 (ppm)"] == pytest.approx(2.0)


def test_the_error_holds_that_of_the_blank(tmp_path):
    _, table = done(tmp_path)
    assert table.loc["GR-2", "La139 (ppm) 1s error"] == pytest.approx(0.5 * np.hypot(0.04012, 0.002), rel=1e-3)


def test_each_sample_has_its_own_mass_volume_and_dilution(tmp_path):
    _, table = done(tmp_path, samples={"GR-1": [0.05, None, None], "BCR-2": [None, 100, 2]})
    assert table.loc["GR-1", "La139 (ppm)"] == pytest.approx(2.0)
    assert table.loc["GR-2", "La139 (ppm)"] == pytest.approx(2.0)
    # diluted twice more than the blank before it was measured
    assert table.loc["BCR-2", "La139 (ppm)"] == pytest.approx((5.012 * 2 - 0.012) * 100 / 0.1 / 1000)


def test_a_water_has_no_mass(tmp_path):
    found, table = done(tmp_path, mass=None, volume=None, dilution=10, kind="water")
    # the blanks went through the same dilution
    assert table.loc["GR-2", "La139 (µg/L)"] == pytest.approx(40.0) and not any("ppm" in c for c in table)


def test_two_blanks_give_no_limit(tmp_path):
    found, table = done(tmp_path, blanks=("Procedural blank 1", "Procedural blank 2"))
    assert table.loc["GR-1", "Pb208 (ppm)"] == pytest.approx(0.005)
    assert any("limite de détection" in note for note in found.notes)


def test_less_than_the_blank_without_limit_is_empty(tmp_path):
    _, table = done(tmp_path, blanks=("Procedural blank 2",))
    assert table["Pb208 (ppm)"].isna().tolist() == [False, True, False]


def test_a_sample_can_be_the_blank(tmp_path):
    _, table = done(tmp_path, blanks=("GR-1",))
    assert list(table.index) == ["BCR-2", "GR-2"] and table.loc["GR-2", "La139 (ppm)"] == pytest.approx(1.0)


def test_without_any_blank(tmp_path):
    _, table = done(tmp_path, blanks=())
    assert table.loc["GR-2", "La139 (ppm)"] == pytest.approx(2.006)


def test_the_blank_that_weighs_is_said(tmp_path):
    found, _ = done(tmp_path)
    assert any("Pb208" in note and "blanc" in note and "La139" not in note for note in found.notes)


def test_every_unit_of_a_solution(tmp_path):
    text = "Sample Name,La (ng/L),Sr (µg/L),Zr (mg/L),Ba (ppt)\nMethod blank,0,0,0,0\nA,2000,2,0.002,2000\nB,4000,4,0.004,4000\n"
    _, table = done(tmp_path, text)
    assert [table.loc["A", f"{e} (ppm)"] for e in ("La", "Sr", "Zr", "Ba")] == pytest.approx([1.0] * 4)


def test_the_total_dilution_of_masshunter_is_already_in_its_results(tmp_path):
    text = RUN.replace("GR-1,Sample,1,", "GR-1,Sample,40,")
    can = solution.choices(load(tmp_path, text))
    assert can["dilution"] == {"column": "Total Dil.", "applied": True}
    _, table = done(tmp_path, text)
    assert table.loc["GR-1", "La139 (ppm)"] == pytest.approx(1.0)


def test_a_column_of_dilutions_asks_whether_it_is_already_counted(tmp_path):
    text = RUN.replace("Total Dil.", "Dilution factor").replace("GR-1,Sample,1,", "GR-1,Sample,40,")
    ds = load(tmp_path, text)
    assert solution.choices(ds)["dilution"] == {"column": "Dilution factor", "applied": None}
    with pytest.raises(ValueError, match="Dilution factor"):
        solution.dilute(ds, Settings(mass=0.1, volume=50))
    table = solution.dilute(ds, Settings(mass=0.1, volume=50, applied=False)).table.set_index("Sample")
    assert table.loc["GR-1", "La139 (ppm)"] == pytest.approx((2.012 * 40 - 0.012) / 2)
    assert solution.dilute(ds, Settings(mass=0.1, volume=50, applied=True)).table.set_index("Sample").loc["GR-1", "La139 (ppm)"] == pytest.approx(1.0)


def test_the_masses_and_volumes_of_the_file(tmp_path):
    text = "Sample Name,Weight (mg),Final volume (mL),La (ppb),Sr (ppb),Zr (ppb)\nMethod blank,,50,0,0,0\nA,100,50,2,2,2\nB,50,50,2,2,2\n"
    ds = load(tmp_path, text)
    can = solution.choices(ds)
    assert can["offered"] and can["first"]["samples"] == {"A": [0.1, 50, None], "B": [0.05, 50, None]}
    table = solution.dilute(ds, Settings(samples=can["first"]["samples"])).table.set_index("Sample")
    assert table["La (ppm)"].tolist() == pytest.approx([1.0, 2.0])


@pytest.mark.parametrize("given,said", [({"mass": None}, "masse"), ({"volume": None}, "volume")])
def test_what_is_missing_is_asked(tmp_path, given, said):
    with pytest.raises(ValueError, match=said):
        done(tmp_path, **given)


def test_a_sample_without_mass_is_left_out_and_said(tmp_path):
    found, table = done(tmp_path, mass=None, samples={"GR-1": [0.1, None, None], "GR-2": [0.1, None, None]})
    assert list(table.index) == ["GR-1", "GR-2"] and any("BCR-2" in note for note in found.notes)


def test_a_table_of_rocks_is_not_a_solution(tmp_path):
    ds = load(tmp_path, "Sample,SiO2 (wt%),Zr (ppm),Rb (ppm),Sr (ppm)\nA,50,100,10,200\nB,55,120,20,250\n")
    assert not solution.choices(ds)["offered"]
    with pytest.raises(ValueError):
        solution.dilute(load(tmp_path, "Sample,SiO2 (wt%)\nA,50\nB,55\n"), Settings(mass=0.1, volume=50))


def test_the_table_opens_as_a_file_with_its_lines(tmp_path):
    ds = load(tmp_path)
    again = solution.opened(ds, solution.dilute(ds, Settings(mass=0.1, volume=50)))
    df = again.canonical_df()
    assert df["La"].tolist() == pytest.approx([2.5, 1.0, 2.0]) and again.lines == ds.lines
    assert again.errors()["La"].notna().all()


@pytest.mark.parametrize("wrong", [{}, {"mass": "x", "volume": -1}, {"samples": 3}, {"samples": {"GR-1": 5}}, {"blanks": "a", "mass": .1, "volume": 50}, {"mass": 1e12, "volume": 5},
                                   {"kind": "?", "mass": 0.1, "volume": 50, "dilution": "z"}])
def test_wrong_settings_are_ignored_or_refused(tmp_path, wrong):
    ds = load(tmp_path)
    try:
        assert len(solution.dilute(ds, solution.settings_from(wrong)).table)
    except ValueError as e:
        assert str(e)
