"""Isotope dilution: how much spike to weigh, what the errors become, and the contents."""
import numpy as np
import pytest

from geochem import spike

# IUPAC standard atomic weights
WEIGHTS = {"K": 39.0983, "Ca": 40.078, "Rb": 85.4678, "Sr": 87.62, "Ba": 137.327, "Nd": 144.242, "Sm": 150.36, "Gd": 157.25, "Dy": 162.500, "Er": 167.259, "Yb": 173.045, "Lu": 174.9668,
           "Hf": 178.486, "Re": 186.207, "Os": 190.23, "Pb": 207.2, "Th": 232.0377, "U": 238.02891, "Mg": 24.305, "Zr": 91.224, "Cr": 51.9961, "Fe": 55.845, "Ni": 58.6934, "Zn": 65.38}


@pytest.mark.parametrize("element", WEIGHTS)
def test_the_isotopes_give_the_atomic_weight(element):
    made = spike.ELEMENTS[element]
    assert sum(share for _, share in made.values()) == pytest.approx(1, abs=2e-4)
    assert sum(mass * share for mass, share in made.values()) == pytest.approx(WEIGHTS[element], rel=6e-4)


def test_every_element_has_a_usual_pair():
    assert set(spike.USUAL) == set(spike.ELEMENTS)
    for element, (tracer, reference) in spike.USUAL.items():
        assert {tracer, reference} <= set(spike.ELEMENTS[element]) and spike.ELEMENTS[element][reference][1] > 0


SM = spike.Spike("Sm", 149, 147, content=1.0, tracer_share=97.0, reference_share=0.3)


def mixed(ppm, sample, solution, own=SM):
    """The 149Sm/147Sm of a mixture, counted atom by atom."""
    table = spike.ELEMENTS["Sm"]
    atoms = ppm * 1e-6 * sample / sum(m * a for m, a in table.values())
    spiked = own.content * 1e-6 * solution / own.weight
    a, b = table[own.tracer][1], table[own.reference][1]
    return (atoms * a + spiked * own.tracer_share / 100) / (atoms * b + spiked * own.reference_share / 100)


def test_the_content_comes_back_from_the_mixture():
    assert spike.content(SM, mixed(4.2, 0.1, 0.35), 0.1, 0.35) == pytest.approx(4.2, rel=1e-9)


def test_the_blank_is_taken_off():
    # 0.42 µg from the rock and 0.02 µg from the chemistry
    assert spike.content(SM, mixed(4.4, 0.1, 0.35), 0.1, 0.35, blank=20) == pytest.approx(4.2, rel=1e-9)


def test_the_best_mixture_has_the_least_amplification():
    best = spike.best_ratio(SM)
    ratios = np.geomspace(spike.natural_ratio(SM) * 1.01, spike.pure_ratio(SM) * 0.99, 4001)
    assert ratios[np.argmin(spike.amplification(SM, ratios))] == pytest.approx(best, rel=0.005)
    assert spike.amplification(SM, best) == pytest.approx(1.12, abs=0.03)


def test_the_amplification_is_the_one_of_a_small_change():
    ratio = mixed(4.2, 0.1, 0.05)
    moved = spike.content(SM, ratio * 1.0001, 0.1, 0.05) / spike.content(SM, ratio, 0.1, 0.05) - 1
    assert abs(moved) / 1e-4 == pytest.approx(spike.amplification(SM, ratio), rel=1e-3)


def test_the_dose_gives_the_ratio_that_was_asked():
    dose = spike.dose(SM, ppm=4.2, sample=0.1)
    assert mixed(4.2, 0.1, dose) == pytest.approx(spike.best_ratio(SM), rel=1e-6)


def test_the_plan_says_the_range_that_holds():
    plan = spike.plan(SM, ppm=4.2, sample=0.1)
    assert plan["low"] < plan["dose"] < plan["high"]
    least = plan["amplification"]
    for edge in (plan["low"], plan["high"]):
        assert spike.amplification(SM, mixed(4.2, 0.1, edge)) == pytest.approx(1.25 * least, rel=0.01)
    assert [round(times, 2) for times, *_ in plan["table"]] == [0.1, 0.2, 0.5, 1, 2, 5, 10]


@pytest.mark.parametrize("unit, content", [("element", 1.0), ("isotope", 0.97 * 148.91718 / SM.weight), ("nmol", 1e3 * 0.97 / SM.weight)])
def test_the_ways_to_give_the_spike(unit, content):
    own = SM._replace(content=content, unit=unit)
    assert spike.content(own, mixed(4.2, 0.1, 0.35), 0.1, 0.35) == pytest.approx(4.2, rel=1e-6)


def test_the_contents_of_a_series_and_what_is_wrong():
    rows = [["A", 0.1, 0.35, mixed(4.2, 0.1, 0.35), 0.05], ["B", 0.1, 0.35, mixed(4.2, 0.1, 0.35), None], ["poor", 0.1, 0.005, mixed(4.2, 0.1, 0.005), 0.05],
            ["natural", 0.1, 0.35, spike.natural_ratio(SM), 0.05], ["empty", None, 0.35, 5.0, 0.05]]
    found = spike.contents(SM, rows, spike_error=0.2)
    assert found[0]["ppm"] == pytest.approx(4.2) and found[0]["error"] == pytest.approx(4.2 * np.hypot(0.05 * found[0]["amplification"], 0.2) / 100, rel=1e-3)
    assert found[0]["why"] is None and found[1]["error"] is not None
    assert found[2]["why"] == "under" and found[3]["ppm"] is None and found[3]["why"] == "outside" and found[4]["why"] == "missing"


def test_an_artificial_isotope_is_a_tracer_too():
    own = spike.Spike("U", 236, 238, content=0.01, tracer_share=99.9, reference_share=0.05, unit="isotope")
    assert spike.natural_ratio(own) == 0
    dose = spike.dose(own, ppm=2.0, sample=0.05)
    assert 0 < dose < 1000 and spike.amplification(own, spike.best_ratio(own)) == pytest.approx(1, abs=0.1)


def test_a_spike_poorer_than_nature_is_refused():
    with pytest.raises(ValueError, match="required"):
        spike.plan(spike.Spike("Sm", 149, 147, 1.0, 10.0, 60.0), 4.2, 0.1)


def test_the_spike_is_calibrated_with_a_known_solution():
    own = spike.Spike("Sm", 149, 147, 1.3, 97.0, 0.3)
    rows = [["a", 0.5, 0.4, float(spike.ratio_of(own, 2.0, 0.5, 0.4)), 0.05], ["b", 0.5, 0.9, float(spike.ratio_of(own, 2.0, 0.5, 0.9)), 0.05], ["c", 0.5, 0.9, 1e-3, 0.05], ["d", None, 0.9, 3, None]]
    found = spike.calibrate(own._replace(content=None), 2.0, rows)
    assert [f["why"] for f in found["rows"]] == [None, None, "outside", "missing"]
    assert found["content"] == pytest.approx(1.3) and found["rows"][0]["content"] == pytest.approx(1.3) and found["count"] == 2
    moles = spike.calibrate(own._replace(unit="nmol", content=None), 2.0, rows)["content"]
    assert own._replace(unit="nmol", content=moles).moles == pytest.approx(own.moles)


def test_the_scatter_of_the_calibrations_is_its_error():
    own = spike.Spike("Sm", 149, 147, 1.0, 97.0, 0.3)
    rows = [[str(c), 0.5, 0.4, float(spike.ratio_of(own._replace(content=c), 2.0, 0.5, 0.4)), None] for c in (0.99, 1.0, 1.01)]
    found = spike.calibrate(own, 2.0, rows)
    assert found["content"] == pytest.approx(1.0) and found["error"] == pytest.approx(4.303 * 0.01 / 3 ** 0.5, rel=1e-3)        # Student, 95 %
    assert spike.calibrate(own, 2.0, rows[:1])["error"] is None


def test_the_standard_corrects_the_mass_bias():
    own = spike.Spike("Sm", 149, 147, 1.0, 97.0, 0.3)
    true = float(spike.ratio_of(own, 4.2, 0.1, 0.35))
    factor = spike.bias(own, measured=spike.natural_ratio(own) * 1.02)
    assert factor == pytest.approx(1 / 1.02) and true * 1.02 * factor == pytest.approx(true)
    assert spike.bias(own._replace(ratio=5.0), measured=0.94, true=0.92) == pytest.approx(0.92 / 0.94)
    with pytest.raises(ValueError, match="true ratio"):
        spike.bias(spike.Spike("Pb", 205, 206, 1, 99, 0.01), measured=1.0)
