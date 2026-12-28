"""The raw signal of a laser: one file per analysis, counts per second against time."""
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.diagrams.laser import laser_signal
from geochem.laser import channels, isotope, named, parts, time_of

HEADERS = ["Al27 -> 27", "Ca43 -> 62", "Rb85 -> 85", "Sr87 -> 106", "Lu175 -> 175"]


def _sweeps(start=30, end=60, last=70, step=0.5, seed=1):
    """Blank, then ablation: Al and Rb rise a lot, Lu never does. Values are invented."""
    draw = np.random.default_rng(seed)
    time = np.arange(step, last, step)
    on = (time >= start) & (time < end)
    levels = [(50, 1e7), (20, 3e4), (10, 2e6), (0.5, 900), (0.5, 0.5)]
    return time, np.column_stack([draw.poisson(np.where(on, high, low)) for low, high in levels]).astype(float)


def _agilent(path, headers=HEADERS, **how):
    time, counts = _sweeps(**how)
    rows = "\n".join(",".join(f"{v:.2f}" for v in (t, *row)) for t, row in zip(time, counts))
    path.write_text(f"D:\\Data\\run.b\\{path.stem}.d\nIntensity Vs Time,CPS\nAcquired      : 01/02/24 10:00:00 using Batch run.b\n"
                    "Time [Sec]," + ",".join(headers) + f"\n{rows}\n                 Printed:01/02/24 12:00:00\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("header, found", [
    ("Al27", ("Al", 27, None)), ("27Al", ("Al", 27, None)), ("Al27 -> 27", ("Al", 27, None)), ("Lu175 -> 257", ("Lu", 175, 257)),
    ("29Si | 45", ("Si", 29, 45)), ("7Li (KED)", ("Li", 7, None)), ("U238 (cps)", ("U", 238, None)),
    ("Al27 (ppm)", None), ("Time [Sec]", None), ("Sample 12", None), ("T1", None), ("206Pb/238U", None)])
def test_an_isotope_and_the_mass_it_is_measured_at(header, found):
    assert isotope(header) == found


def test_it_is_written_as_in_a_paper():
    assert named("Lu175 -> 257 (cps)") == "$^{175}$Lu → 257" and named("27Al (cps)") == "$^{27}$Al"


def test_the_file_of_one_analysis_is_read(tmp_path):
    data = geochem.load(_agilent(tmp_path / "GRT-1.csv"))
    assert channels(data.df) == [f"{h} (cps)" for h in HEADERS] and time_of(data.df) == "Time [Sec]"
    assert len(data.df) == 139 and data.df["Rb85 -> 85 (cps)"].max() > 1e6
    assert data.lines[0] == 5                                     # as a spreadsheet numbers it
    assert "signal brut" in data.notes[0]
    assert not any(c.canonical for c in data.columns)             # counts are no concentrations


@pytest.mark.parametrize("start, end, last", [(30, 60, 70), (15, 40, 55), (30, 70, 70)])
def test_the_blank_and_the_ablation_are_found(start, end, last):
    time, counts = _sweeps(start, end, last)
    blank, ablation = parts(time, counts)
    assert blank[0] == time[0] and start - 4 < blank[1] < start
    assert start < ablation[0] < start + 4 and min(end, time[-1]) - 4 < ablation[1] <= end


def test_no_ablation_is_made_up():
    time, counts = _sweeps()
    assert parts(time[:50], counts[:50]) is None                  # the blank alone
    assert parts(time, np.zeros_like(counts)) is None
    assert parts(time[:3], counts[:3]) is None


def test_the_figure_shows_the_isotopes_that_rise_most_or_those_chosen(tmp_path):
    many = [f"{e}{m}" for e, m in zip(("Mg", "Si", "Ca", "Ti", "Fe", "Rb", "Sr", "Y", "Zr", "La", "Ce", "Nd", "Lu"), (24, 29, 43, 47, 57, 85, 88, 89, 90, 139, 140, 146, 175))]
    time, _ = _sweeps()
    on = time > 30
    df = pd.DataFrame({"Time": time, **{f"{c} (cps)": np.where(on, 10.0 ** (1 + i / 3), 10.0) for i, c in enumerate(many)}})
    fig = laser_signal(df)
    assert [line.get_label() for line in fig.axes[0].lines] == [named(c) for c in many[3:]]
    fig = laser_signal(df, isotopes=["Mg24 (cps)", "Rb85 (cps)"])
    assert len(fig.axes[0].lines) == 2 and {t.get_text() for t in fig.axes[0].texts} == {"Gas blank", "Ablation"}
    assert not laser_signal(df, limits=False).axes[0].texts


def test_a_panel_for_each_file(tmp_path):
    from geochem.together import load_together
    paths = [_agilent(tmp_path / f"GRT-{i}.csv", seed=i, start=20 + 5 * i) for i in range(3)]
    data = load_together(paths, [p.name for p in paths])
    df = data.canonical_df(keep=data.unknown)
    fig = laser_signal(df, group_col=data.origin_column)
    assert [ax.get_title() for ax in fig.axes if ax.get_visible()] == ["GRT-0", "GRT-1", "GRT-2"]


def test_a_table_of_results_is_no_signal():
    df = pd.DataFrame({"Sample": ["a", "b"], "Al27": [1.0, 2.0], "Si29": [3.0, 4.0], "Ca43": [5.0, 6.0]})
    assert channels(df) == []
    with pytest.raises(ValueError, match="required"):
        laser_signal(df)
