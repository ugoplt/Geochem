"""Ce qui entoure le code : langue des figures, paquet, numéro de version."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from matplotlib.text import Text

import geochem
from stress_test import ALL_DIAGRAMS, _load, gen_datasets

FRENCH = re.compile(r"[éèêàçùôî]|\b(par|fertiles|roches?|matrice|densité|nombre|histogrammes|acp|dendrogramme)\b", re.I)


ISOTOPES = {"argon_spectrum": "74_step_heating", "argon_isochron": "74_step_heating", "cooling_path": "75_cooling", "age_profile": "76_age_profile", "al_mg_isochron": "77_meteorites",
            "oxygen_three": "77_meteorites", "oxygen_excess": "77_meteorites", "water_hydrogen": "77_meteorites"}


@pytest.mark.parametrize("name", ALL_DIAGRAMS)
def test_figures_are_written_in_english(name):
    fn, kw = ALL_DIAGRAMS[name]
    if "zircon" in name and name != "zircon_saturation":
        df = next(d for n, d, _ in gen_datasets() if n == "45_zircon")
    elif name in ("feldspar", "pyroxene", "olivine", "spinel_trivalent", "spinel_cr_mg", "garnet", "amphibole", "dark_mica", "white_mica"):
        df = _load(next(d for n, d, _ in gen_datasets() if n == "52_microprobe"), {"group": "Rock_type"})
    elif name == "sulfides":
        df = _load(next(d for n, d, _ in gen_datasets() if n == "54_sulfides"), {"group": "Rock_type"})
    elif "apatite" in name and name != "apatite_saturation":
        df = _load(next(d for n, d, _ in gen_datasets() if n == "48_apatite"), {"group": "Rock_type"})
    else:
        df = geochem.load("examples/sample_data.csv").canonical_df()
    if name == "pb_pb":               # pas de Pb dans l'exemple
        df = df.assign(**{"206Pb/204Pb": 18.5, "207Pb/204Pb": 15.6, "208Pb/204Pb": 38.5})
    if name in ("concordia", "tera_wasserburg"):
        df = df.assign(**{"206Pb/238U": 0.0912, "207Pb/206Pb": 0.0589})
    if name == "ti_v":                # pas de V non plus
        df = df.assign(SiO2=50.0, V=300.0)
    if name == "age_spectrum":
        df = df.assign(**{"206Pb/238U": 0.0912, "207Pb/206Pb": 0.0589})
    if name == "hf_age":
        df = df.assign(**{"176Hf/177Hf": 0.2827, "176Lu/177Hf": 0.001, "Age": 100.0})
    if name in ("stable_water", "carbon_oxygen", "sulfur", "mercury"):
        df = df.assign(**{"d18O": 7.0, "dD": -60.0, "d13C": -5.0, "d34S": 1.0, "d202Hg": -1.0, "D199Hg": 0.2, "D201Hg": 0.19})
    if name in ("source_rock", "hydrogen_tmax", "hydrogen_oxygen", "carbon_nitrogen", "carbon_sulfur"):
        df = df.assign(**{"TOC": 2.0, "S": 8000.0, "TN (%)": 0.1, "S2 (mg/g)": 6.0, "S3 (mg/g)": 0.4, "Tmax": 440.0, "d13Corg": -27.0})
    if name in ("amphibole_pt", "clinopyroxene_t", "garnet_biotite"):
        df = _load(next(d for n, d, _ in gen_datasets() if n == "67_minerals_pt"), {"group": "Unit"}).rename(columns={"Unit": "Rock_type"})
    if name in ('clinopyroxene_liquid_pt', 'two_pyroxene_pt', 'olivine_liquid_t', 'plagioclase_liquid_t', 'plagioclase_water', 'rhodes'):
        df = _load(next(d for n, d, _ in gen_datasets() if n == "72_crystals_liquid"), {"group": "Unit"}).rename(columns={"Unit": "Rock_type"})
    if name == "olivine_diffusion":
        df = _load(next(d for n, d, _ in gen_datasets() if n == "73_zoned_olivines"), {"group": "Unit"}).rename(columns={"Unit": "Rock_type"})
    if name in ISOTOPES:
        df = _load(next(d for n, d, _ in gen_datasets() if n == ISOTOPES[name]), {"group": "Rock_type"})
    if name == "mantle_melting":
        df = df.assign(MgO=10.0)
    if name in ("folk_texture", "usda_texture"):
        df = df.assign(Sand=60.0, Silt=30.0, Clay=10.0)
    if name == "weighted_mean_age":
        df = df.assign(**{"206Pb/238U age": 560.0, "206Pb/238U age 2σ": 8.0})
    if name == "laser_signal":
        df = df.assign(Time=[float(i) for i in range(len(df))], **{f"{c} (cps)": [10.0] * (len(df) // 2) + [1e5] * (len(df) - len(df) // 2) for c in ("Al27", "Si29", "Ca43")})
    if name == "sample_map":
        df = df.assign(Latitude=[44 + i / 10 for i in range(len(df))], Longitude=3.0)
    if name.startswith("grain_"):
        df = df.assign(**{f"{size} µm": share for size, share in zip((1000, 500, 250, 125, 63, 31, 16), (3, 12, 30, 30, 15, 8, 2))})
    if name == "lu_hf_isochron":
        df = df.assign(**{"176Lu/177Hf": [0.1 * i for i in range(len(df))], "176Hf/177Hf": [0.2827 + 0.001 * i for i in range(len(df))]})
    if name == "molybdenite_isochron":
        df = df.assign(**{"187Re (ppm)": [10 * i + 5 for i in range(len(df))], "187Os (ppb)": [10.1 * i + 5 for i in range(len(df))]})
    if name == "re_os_isochron":
        df = df.assign(**{"187Re/188Os": [100 * i for i in range(len(df))], "187Os/188Os": [0.6 + 0.3 * i for i in range(len(df))]})
    if name in ("granite_rb_ybta", "granite_ta_yb"):         # nor Ta
        df = df.assign(Ta=df["Nb"] / 14)
    if name in ("depth_profile", "strat_log"):
        df = df.assign(Depth=range(len(df)))
    if name in ("piper", "schoeller", "gibbs", "ionic_balance", "drinking_water"):
        df = geochem.load("examples/published/yucatan_groundwater.csv").canonical_df(keep=["Zone"]).rename(columns={"Zone": "Rock_type"})
    if name in ("reference_materials", "session_drift"):
        df = df.assign(Sample="NIST612")
    fig = fn(df, group_col="Rock_type", **kw)
    texts = {t.get_text() for t in fig.findobj(Text)}
    assert not [t for t in texts if FRENCH.search(t)]


def test_one_version_number():
    cff = re.search(r"^version: (\S+)$", open("CITATION.cff", encoding="utf-8").read(), re.M)[1]
    toml = re.search(r'^version = "(.+)"$', open("pyproject.toml", encoding="utf-8").read(), re.M)[1]
    assert cff == toml


def test_command_line_runs_as_a_module():
    run = subprocess.run([sys.executable, "-m", "geochem", "examples/sample_data.csv", "--summary"],
                         capture_output=True, text=True, encoding="utf-8",
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert run.returncode == 0, run.stderr
    assert "SiO2" in run.stdout


def test_no_author_name_on_the_page():
    page = Path("web/index.html").read_text(encoding="utf-8")
    author = re.search(r"family-names: (\S+)", Path("CITATION.cff").read_text(encoding="utf-8")).group(1)
    assert author not in page


def test_the_home_page_says_how_many_figures_there_are():
    from geochem.catalog import DIAGRAMS
    assert f"{len(DIAGRAMS)} figures" in Path("web/index.html").read_text(encoding="utf-8")
