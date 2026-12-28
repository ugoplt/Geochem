"""Headers the way the software of the instruments writes them. Values are invented."""
import pytest

from geochem.aliases import oxide_fraction, recognize
from geochem.recognizer import load
from geochem.units import split_unit

READ = {
    # an average, a median, a concentration: said before or after the name
    "Mean Zr (ppm)": ("Zr", "ppm"), "Zr90 ppm mean": ("Zr", "ppm"), "Zr_ppm_avg": ("Zr", "ppm"), "Average SiO2 (wt%)": ("SiO2", "wt%"),
    "Zr median (ppm)": ("Zr", "ppm"), "m_Zr_ppm": ("Zr", "ppm"), "Conc. Zr (ppm)": ("Zr", "ppm"), "Concentration of Zr (ppb)": ("Zr", "ppb"),
    "Teneur en Zr (ppm)": ("Zr", "ppm"), "Teneur moyenne en Fe2O3 (%)": ("Fe2O3", "wt%"), "Moyenne Zr (ppm)": ("Zr", "ppm"),
    # ICP-MS and ICP-OES
    "90  Zr  [ He ]  Conc. [ ppb ]": ("Zr", "ppb"), "90 -> 90 Zr [ No Gas ] Conc. [ ug/l ]": ("Zr", "µg/L"), "75 -> 91 As [ O2 ] Conc. [ ppb ]": ("As", "ppb"),
    "90Zr | KED Concentration average [ppb]": ("Zr", "ppb"), "Zr-90 Conc. Mean (ppb)": ("Zr", "ppb"), "Zr-90 (ppb)": ("Zr", "ppb"),
    "Zr (343.823 nm) mg/L": ("Zr", "mg/L"), "Zr 343.823 nm Conc. (mg/L)": ("Zr", "mg/L"),
    # microprobe, EDS and XRF
    "Ox%(Si)": ("SiO2", "wt%"), "Ox%(Na)": ("Na2O", "wt%"), "Ox%(Fe)": ("FeO", "wt%"), "W%(Zr)": ("Zr", "wt%"), "SiO2 Ox%": ("SiO2", "wt%"),
    "SiO2 Mass%": ("SiO2", "wt%"), "SiO2 Oxide Percents": ("SiO2", "wt%"), "Zr Elemental Percents": ("Zr", "wt%"), "SiO2 Wt% Oxide": ("SiO2", "wt%"),
    "SiO2 (m/m%)": ("SiO2", "wt%"), "SiO2 % masse": ("SiO2", "wt%"), "SiO2 (% pds)": ("SiO2", "wt%"), "SiO2 (% massique)": ("SiO2", "wt%"), "SiO2 % poids": ("SiO2", "wt%"),
}


@pytest.mark.parametrize("header, found", READ.items())
def test_what_the_software_writes_is_read(header, found):
    assert (recognize(header), split_unit(header)[1]) == found


@pytest.mark.parametrize("header", [
    "At%(Si)", "Atomic%(Si)", "K-Ratio(Si)", "SiO2 Mol%", "Si At%", "SD Zr (ppm)", "Zr max (ppm)", "Zr_min_ppm", "Zr MAD (ppm)", "s_Zr_ppm",
    "90 -> 90 Zr [ No Gas ] CPS", "90  Zr  [ He ]  Conc. RSD", "Zr-90 Conc. SD", "Zr (343.823 nm) %RSD", "Mean Zr LOD (ppm)", "Mean_CV",
    "Zr-91 (ppb) RSD", "206Pb | KED Concentration average [ppb]", "Mean Zr/Hf", "m_ppm", "Mean (ppm)", "Average", "Mean age unc",
])
def test_what_is_not_a_content_is_left(header):
    assert recognize(header) is None


@pytest.mark.parametrize("header", ["BaO (wt%)", "BaO concentration (wt%)", "Mean BaO (wt%)", "Ox%(Ba)", "BaO Mass%", "BaO_xrf"])
def test_the_oxide_of_a_trace_is_still_turned_into_the_element(header):
    assert recognize(header) == "Ba" and oxide_fraction(header, "Ba") == pytest.approx(0.8957, abs=1e-3)


@pytest.mark.parametrize("value, error", [
    ("{} (ppm)", "{} SD (ppm)"), ("Mean {} (ppm)", "SD {} (ppm)"), ("{}_ppm_avg", "{}_ppm_std"), ("Conc. {} (ppm)", "Unc. {} (ppm)"), ("Teneur en {} (ppm)", "Incertitude {} (ppm)"),
    ("m_{}_ppm", "m_{}_ppm_2se"), ("{} (mg/kg)", "{} abs. error"), ("{} (ppm)", "{} rel. error (%)"), ("{} Conc. Mean (ppb)", "{} Conc. SD (ppb)"),
])
def test_the_errors_follow_their_values(tmp_path, value, error):
    elements = ("Zr", "Y", "La", "Yb")
    path = tmp_path / "run.csv"
    path.write_text("Sample," + ",".join(h.format(e) for e in elements for h in (value, error)) + "\n"
                    + "\n".join(f"S{i}," + ",".join(f"{100 + 10 * i},{2 + i}" for _ in elements) for i in range(5)))
    data = load(path)
    assert set(elements) <= set(data.canonical_df()) and set(elements) <= {c for c in data.errors() if data.errors()[c].notna().any()}


def test_a_relative_error_is_a_share_of_the_value(tmp_path):
    path = tmp_path / "run.csv"
    path.write_text("Sample,Zr (ppm),Zr rel. error (%),Y (ppm),Y abs. error\n" + "\n".join(f"S{i},200,5,30,2" for i in range(5)))
    errors = load(path).errors()
    assert errors["Zr"][0] == pytest.approx(10) and errors["Y"][0] == pytest.approx(2)


def test_the_note_on_the_unit_names_each_element_once(tmp_path):
    elements = {"Si": 25, "Ca": 4, "Fe": 3, "K": 2, "Ti": 0.4, "Zr": 0.02}
    path = tmp_path / "gun.csv"
    path.write_text("Sample," + ",".join(f"{e},{e}_avg,{e} Err" for e in elements) + "\n"
                    + "\n".join(f"S{i}," + ",".join(f"{v * (1 + i / 20):.4f},{v if i % 3 == 0 else ''},{v / 50:.4f}" for v in elements.values()) for i in range(6)))
    data = load(path)
    note, = [n for n in data.notes if "sans unité" in n]
    assert note.endswith(" % d'après leurs valeurs : Si, Ca, Fe, K, Ti, Zr")
    assert list(data.canonical_df()["Zr"][:2]) == pytest.approx([200, 210])                  # what was measured, not the average


@pytest.mark.parametrize("header, element, share", [("Pr6O11 (ppm)", "Pr", 0.8277), ("Tb4O7 (%)", "Tb", 0.8502), ("U3O8 (ppm)", "U", 0.8480), ("La2O3 (%)", "La", 0.8527)])
def test_the_oxides_of_a_mining_laboratory(header, element, share):
    assert recognize(header) == element and oxide_fraction(header, element) == pytest.approx(share, abs=1e-4)
