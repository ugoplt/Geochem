"""What is worked out once for a table that is asked about many times, and when it is worked out again."""
from unittest.mock import patch

import pandas as pd

import geochem
from geochem import minerals, recognizer
from geochem.diagrams.fertility import is_mineral


def _table(tmp_path, rows=30):
    path = tmp_path / "table.csv"
    names = ["SiO2 (wt%)", "MgO (wt%)", "La (ppm)", "La ICP (ppb)", "Zr (ppm)"]
    path.write_text("Sample," + ",".join(names) + "\n" + "\n".join(f"S{i},{50 + i / 10},{i / 7:.2f},<0.{i + 1},{i + 1} ppb,{'n.d.' if i % 3 else i}" for i in range(rows)))
    return path


def test_a_column_is_converted_once(tmp_path):
    usual, seen = recognizer._coerce_numeric, []

    def counted(cells, *args, **kwargs):
        if not pd.api.types.is_numeric_dtype(cells):
            seen.append((cells.name, *kwargs.values()))
        return usual(cells, *args, **kwargs)
    data = geochem.load(_table(tmp_path))
    with patch.object(recognizer, "_coerce_numeric", counted):
        first = data.canonical_df()
        seen.clear()
        assert data.canonical_df().equals(first)
        assert not [s for s in seen if s[0] != "Sample"]


def test_a_changed_cell_is_read_again(tmp_path):
    data = geochem.load(_table(tmp_path))
    assert data.canonical_df()["Zr"][3] == 3
    data.df.loc[3, "Zr (ppm)"] = "77"
    assert data.canonical_df()["Zr"][3] == 77


def test_changing_what_is_returned_changes_nothing_else(tmp_path):
    data = geochem.load(_table(tmp_path))
    values = data._numbers("Zr (ppm)")
    values[:] = -1
    assert data._numbers("Zr (ppm)")[3] == 3


def test_the_minerals_of_a_table_are_found_once_while_it_does_not_change():
    olivine = pd.DataFrame({"SiO2": [40.8] * 4, "MgO": [49.4] * 4, "FeO": [9.7] * 4})
    with patch.object(minerals, "_names", wraps=minerals._names) as found:
        with minerals.unchanged():
            assert is_mineral(olivine) and minerals.mostly_minerals(olivine) and set(minerals.mineral_of(olivine)) == {"Olivine"}
            assert is_mineral(olivine) and minerals.of(olivine, "Olivine").all()
        assert found.call_count == 1
        olivine["SiO2"], olivine["MgO"] = 75.0, 0.1                # in place, by a script
        assert not is_mineral(olivine)
        assert found.call_count == 2
        with minerals.unchanged():
            assert not is_mineral(olivine)
