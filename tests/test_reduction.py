"""Concentrations from the raw signal of a session: the counts are drawn from concentrations that are known, and invented."""
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.laser import CPS, RUN, STARTED, channels
from geochem.reduction import CONTENTS, Settings, default_settings, from_table, internal_choices, reduced, runs_of
from geochem.reference_materials import MATERIALS
from geochem.together import load_together

# counts per second per ppm of the isotope as measured, all different
GAIN = {"Si29": 8.0, "Ca43": 0.9, "Sr88": 900.0, "La139": 1100.0, "Pb208": 700.0, "Tm169": 1300.0}
NIST = {"Si29": 72.1 * .46743 * 1e4, "Ca43": 11.9 * .71469 * 1e4, "Sr88": 78.4, "La139": 36.0, "Pb208": 38.57, "Tm169": 36.8}
ROCK = {"Si29": 50.0 * .46743 * 1e4, "Ca43": 10.0 * .71469 * 1e4, "Sr88": 350.0, "La139": 12.0, "Pb208": 4.0, "Tm169": 0.0}


def _run(content, ablated=1.0, drift=0.0, minute=0, seed=0, step=0.5, spike=None):
    """drift : of the elements against Si, per minute of the session."""
    draw = np.random.default_rng(seed)
    time = np.arange(step, 80, step)
    on = (time >= 30) & (time < 70)
    df = pd.DataFrame({"Time [Sec]": time})
    for isotope, gain in GAIN.items():
        change = 1 + drift * minute * (isotope not in ("Si29",))
        level = 40 + np.where(on, content[isotope] * gain * ablated * change, 0)
        df[isotope] = draw.poisson(level * step) / step
    if spike:
        df.loc[100, spike] *= 60
    return df


def _agilent(folder, name, df, minute=0):
    at = pd.Timestamp("2024-02-01 09:58:00") + pd.Timedelta(minutes=minute)
    (folder / f"{name}.csv").write_text(f"D:\\Data\\run.b\\{name}.d\nIntensity Vs Time,CPS\nAcquired      : {at:%d/%m/%Y %I:%M:%S %p} using Batch run.b\n"
                                        + df.to_csv(index=False, float_format="%.2f"), encoding="utf-8")
    return folder / f"{name}.csv"


def _session(folder, drift=0.0, **how):
    """Glass before, in the middle and after. The names do not sort in the order of the analyses."""
    order = ["NIST612-1", "NIST612-2", "zz-1", "NIST612-3", "aa-1", "NIST612-4", "mm-1", "NIST612-5", "NIST612-6"]
    yields = [1, .9, .5, 1.1, 1.6, 1, .7, .95, 1.05]
    paths = [_agilent(folder, n, _run(NIST if "NIST" in n else ROCK, y, drift, 3 * i, i, **(how if n == "zz-1" else {})), 3 * i)
             for i, (n, y) in enumerate(zip(order, yields))]
    return load_together(sorted(paths))


SI = dict(internal="Si29", oxide="SiO2", content=50.0)


def _of(table, name):
    return table.set_index("Sample").loc[name]


def test_the_file_says_the_name_of_the_analysis_and_when(tmp_path):
    data = geochem.load(_agilent(tmp_path, "GRT-1", _run(ROCK), 5))
    assert set(data.df[RUN]) == {"GRT-1"} and set(data.df[STARTED]) == {"01/02/2024 10:03:00 AM"}


def test_the_concentrations_are_found_back_whatever_was_ablated(tmp_path):
    data = _session(tmp_path)
    found = reduced(data.df, Settings(glass="NIST612", **SI))
    assert list(found.table["Sample"]) == ["NIST612-1", "NIST612-2", "zz-1", "NIST612-3", "aa-1", "NIST612-4", "mm-1", "NIST612-5", "NIST612-6"]
    for name in ("zz-1", "aa-1", "mm-1"):
        row = _of(found.table, name)
        for element, isotope in (("Sr", "Sr88"), ("La", "La139"), ("Pb", "Pb208")):
            assert float(row[f"{element} (ppm)"]) == pytest.approx(ROCK[isotope], rel=0.03)
        assert float(row["Si (ppm)"]) == pytest.approx(ROCK["Si29"], rel=1e-3)
    # the glass comes back on its own values, with its own silica
    assert float(_of(found.table, "NIST612-3")["Sr (ppm)"]) == pytest.approx(78.4, rel=0.03)


def test_what_is_not_above_the_blank_is_below_the_detection_limit(tmp_path):
    row = _of(reduced(_session(tmp_path).df, Settings(glass="NIST612", **SI)).table, "zz-1")
    assert row["Tm (ppm)"].startswith("<") and 0 < float(row["Tm (ppm)"][1:]) < 0.1
    assert pd.isna(row["Tm 1σ (ppm)"])


def test_the_error_is_about_the_scatter_of_repeated_analyses(tmp_path):
    paths = [_agilent(tmp_path, f"NIST612-{i}", _run(NIST, seed=i), i) for i in range(4)]
    paths += [_agilent(tmp_path, f"r-{i}", _run(ROCK, seed=20 + i), 5 + i) for i in range(12)]
    table = reduced(load_together(paths).df, Settings(glass="NIST612", **SI)).table
    rocks = table[table["Sample"].str.startswith("r-")]
    seen = rocks["Pb (ppm)"].astype(float).std()
    assert rocks["Pb 1σ (ppm)"].astype(float).median() == pytest.approx(seen, rel=0.6)


def test_a_drift_is_followed_when_asked(tmp_path):
    data = _session(tmp_path, drift=0.01)
    flat = reduced(data.df, Settings(glass="NIST612", drift="mean", **SI)).table
    assert abs(float(_of(flat, "zz-1")["Sr (ppm)"]) / 350 - 1) > 0.04
    for how in ("line", "between"):
        table = reduced(data.df, Settings(glass="NIST612", drift=how, **SI)).table
        for name in ("zz-1", "aa-1", "mm-1"):
            assert float(_of(table, name)["Sr (ppm)"]) == pytest.approx(350, rel=0.025)


def test_american_dates_are_told_by_the_length_of_the_session(tmp_path):
    data = _session(tmp_path, drift=0.01)
    data.df[STARTED] = [pd.to_datetime(t, dayfirst=True).strftime("%m/%d/%Y %I:%M:%S %p") for t in data.df[STARTED]]
    assert _of(reduced(data.df, Settings(glass="NIST612", **SI)).table, "zz-1") is not None
    assert list(reduced(data.df, Settings(glass="NIST612", **SI)).table["Sample"])[2] == "zz-1"


def test_an_inclusion_is_left_out_when_asked(tmp_path):
    data = _session(tmp_path, spike="La139")
    kept = float(_of(reduced(data.df, Settings(glass="NIST612", **SI)).table, "zz-1")["La (ppm)"])
    out = float(_of(reduced(data.df, Settings(glass="NIST612", spikes=True, **SI)).table, "zz-1")["La (ppm)"])
    assert kept > 20 and out == pytest.approx(12, rel=0.04)


def test_the_seconds_to_integrate_can_be_chosen(tmp_path):
    data = _session(tmp_path, spike="La139")                       # at 50 s, 20 s after the laser
    found = reduced(data.df, Settings(glass="NIST612", windows={"zz-1": (32, 48)}, **SI))
    assert float(_of(found.table, "zz-1")["La (ppm)"]) == pytest.approx(12, rel=0.04)
    found = reduced(data.df, Settings(glass="NIST612", skip=2, keep=14, **SI))
    assert float(_of(found.table, "zz-1")["La (ppm)"]) == pytest.approx(12, rel=0.04)


def test_the_silica_of_each_sample(tmp_path):
    data = _session(tmp_path)
    row = lambda **k: float(_of(reduced(data.df, Settings(glass="NIST612", **{**SI, **k})).table, "aa-1")["Sr (ppm)"])
    assert row(contents={"aa-1": 25.0}) == pytest.approx(row() / 2, rel=1e-6)
    assert row(contents={"aa": 25.0}) == pytest.approx(row() / 2, rel=1e-6)          # the sample, for all its analyses


def test_without_internal_standard_the_oxides_make_100(tmp_path):
    whole = {**NIST, "Si29": 60 * .46743 * 1e4, "Ca43": 40 * .71469 * 1e4}
    paths = [_agilent(tmp_path, f"NIST612-{i}", _run(NIST, seed=i), i) for i in range(3)] + [_agilent(tmp_path, "s-1", _run(whole, .6, seed=9), 4)]
    row = _of(reduced(load_together(paths).df, Settings(glass="NIST612", internal="100")).table, "s-1")
    assert float(row["Ca (ppm)"]) == pytest.approx(whole["Ca43"], rel=0.03) and float(row["Sr (ppm)"]) == pytest.approx(78.4, rel=0.04)


def test_a_glass_named_otherwise_is_shown(tmp_path):
    paths = [_agilent(tmp_path, f"STD-{i}", _run(NIST, seed=i), i) for i in range(3)] + [_agilent(tmp_path, "x-1", _run(ROCK, seed=9), 4)]
    data = load_together(paths)
    with pytest.raises(ValueError, match="NIST"):
        reduced(data.df, Settings(**SI))
    table = reduced(data.df, Settings(glass="NIST612", glass_runs=("STD-0", "STD-1", "STD-2"), **SI)).table
    assert float(_of(table, "x-1")["Sr (ppm)"]) == pytest.approx(350, rel=0.03)


def test_what_is_missing_is_said(tmp_path):
    df = _session(tmp_path).df
    for wrong, said in ((Settings(glass="NIST612", internal="Si29"), "teneur"), (Settings(glass="NIST612", internal="Lu175", content=3), "étalon interne"),
                        (Settings(glass="NIST610", **SI), "NIST SRM 610")):
        with pytest.raises(ValueError, match=said):
            reduced(df, wrong)
    with pytest.raises(ValueError, match="signal"):
        reduced(pd.DataFrame({"Sample": ["a"], "La": [1.0]}), Settings(**SI))


def test_an_analysis_without_ablation_is_left_out_and_said(tmp_path):
    flat = _run({k: 0 for k in ROCK}, seed=5)
    paths = [_agilent(tmp_path, f"NIST612-{i}", _run(NIST, seed=i), i) for i in range(3)] + [_agilent(tmp_path, "vide", flat, 4), _agilent(tmp_path, "x-1", _run(ROCK), 5)]
    found = reduced(load_together(paths).df, Settings(glass="NIST612", **SI))
    assert "vide" not in set(found.table["Sample"]) and any("vide" in note for note in found.notes)


def test_the_table_opens_as_any_other(tmp_path):
    data = _session(tmp_path)
    found = reduced(data.df, Settings(glass="NIST612", **SI))
    read = from_table(found.table)
    df = read.canonical_df()
    assert {"Sr", "La", "Pb", "Si"} <= set(df) and df["Sr"].notna().all()
    assert {"Sr", "La"} <= {name for name, _ in read.uncertainties.values()}


def test_what_can_be_chosen(tmp_path):
    df = _session(tmp_path).df
    assert [r.name for r in runs_of(df)][:3] == ["NIST612-1", "NIST612-2", "zz-1"]
    assert {r.material for r in runs_of(df)} == {"NIST612", None}
    assert internal_choices(df, "NIST612")["Si29"] == "SiO2" and internal_choices(df, "NIST612")["Sr88"] == "Sr"
    first = default_settings(df)
    assert first.glass == "NIST612" and first.internal == "Si29"
    assert CONTENTS["zircon"]["SiO2"] == pytest.approx(32.8, abs=0.05) and CONTENTS["apatite"]["CaO"] == pytest.approx(55.6, abs=0.1)
    assert CONTENTS["pyrite"]["Fe"] == pytest.approx(46.55, abs=0.05)


def test_two_isotopes_of_an_element_give_one_column(tmp_path):
    data = _session(tmp_path)
    data.df["Sr86" + CPS] = data.df["Sr88" + CPS] / 8.4
    found = reduced(data.df, Settings(glass="NIST612", **SI))
    assert [c for c in found.table if c.startswith("Sr")] == ["Sr (ppm)", "Sr 1σ (ppm)"]
    assert any("Sr86" in n for n in found.notes)


def test_a_session_in_one_table(tmp_path):
    """As LaserTRAM asks for it: the name on each line, the time in ms, an empty line between two analyses."""
    rows = []
    for i, (name, content) in enumerate([("NIST-612_1", NIST), ("NIST-612_2", NIST), ("g_1", ROCK), ("NIST-612_3", NIST)]):
        own = _run(content, seed=i).rename(columns={"Time [Sec]": "Time"})
        own["Time"] *= 1000
        own = own.rename(columns={c: f"{c[-2:] if c[-3:].isalpha() or not c[-3].isdigit() else c[-3:]}{c.rstrip('0123456789')}" for c in GAIN})
        rows += [own.assign(timestamp=f"2024-02-01 10:0{i}:00", SampleLabel=name)[["timestamp", "SampleLabel", *own.columns]], pd.DataFrame([{}])]
    path = tmp_path / "session.csv"
    pd.concat(rows).to_csv(path, index=False)
    data = geochem.load(path)
    assert len(channels(data.df)) == 6 and data.df[RUN].nunique() == 4 and data.df["Time"].max() < 81
    row = _of(reduced(data.df, Settings(glass="NIST612", **{**SI, "internal": "29Si"})).table, "g_1")
    assert float(row["Sr (ppm)"]) == pytest.approx(350, rel=0.03)


def test_every_glass_says_what_it_needs():
    assert all(m.values for m in MATERIALS.values())


def test_the_shots_that_clean_the_surface_are_not_in_the_blank(tmp_path):
    paths = [_agilent(tmp_path, f"NIST612-{i}", _run(NIST, seed=i), i) for i in range(3)]
    dirty = _run(ROCK, seed=9)
    dirty.loc[20:23, list(GAIN)] = _run(ROCK, seed=8).loc[80:83, list(GAIN)].to_numpy()
    row = _of(reduced(load_together([*paths, _agilent(tmp_path, "x-1", dirty, 4)]).df, Settings(glass="NIST612", **SI)).table, "x-1")
    assert float(row["Sr (ppm)"]) == pytest.approx(350, rel=0.03) and float(row["Pb (ppm)"]) == pytest.approx(4, rel=0.05)
