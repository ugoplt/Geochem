"""Double spike: the fractionation of the sample and the bias of the instrument, told apart with four isotopes."""
import numpy as np
import pytest

from geochem import doublespike as ds, spike

FE = ds.DoubleSpike("Fe", (54, 56, 57, 58), (0.5, 2.5, 52.0, 45.0))


def measured(own, proportion, per_amu, bias):
    """Ratios of a mixture made by hand, isotope by isotope."""
    mass = {k: spike.ELEMENTS[own.element][k][0] for k in own.isotopes}
    nature = np.array([spike.ELEMENTS[own.element][k][1] for k in own.isotopes])
    log = np.array([np.log(mass[k] / mass[own.isotopes[0]]) for k in own.isotopes])
    sample = nature * np.exp(per_amu * log)
    mixed = proportion * np.array(own.shares) / sum(own.shares) + (1 - proportion) * sample / sample.sum()
    seen = mixed * np.exp(bias * log)
    return seen[1:] / seen[0]


@pytest.mark.parametrize("per_amu, bias", [(0, 0), (0.05, 1.8), (-0.03, 2.1), (0.01, -0.4)])
@pytest.mark.parametrize("proportion", [0.2, 0.45, 0.8])
def test_both_fractionations_are_found_again(per_amu, bias, proportion):
    found = ds.invert(FE, measured(FE, proportion, per_amu, bias))
    assert found.natural == pytest.approx(per_amu, abs=1e-9) and found.bias == pytest.approx(bias, abs=1e-8)
    assert found.proportion == pytest.approx(proportion, abs=1e-9)
    mass = spike.ELEMENTS["Fe"]
    assert ds.delta(found.natural, "Fe", (56, 54)) == pytest.approx(1000 * ((mass[56][0] / mass[54][0]) ** per_amu - 1), abs=1e-6)


@pytest.mark.parametrize("element, isotopes, shares", [("Zn", (64, 66, 67, 68), (2, 3, 45, 50)), ("Mo", (95, 97, 98, 100), (1, 48, 2, 49)), ("Cd", (110, 111, 112, 113), (1, 50, 2, 47))])
def test_other_elements(element, isotopes, shares):
    own = ds.DoubleSpike(element, isotopes, shares)
    found = ds.invert(own, measured(own, 0.5, 0.02, 1.7))
    assert found.natural == pytest.approx(0.02, abs=1e-8) and found.proportion == pytest.approx(0.5, abs=1e-8)


def test_ratios_of_something_else_give_nothing():
    assert ds.invert(FE, [1e6, 1e-6, 50]) is None and ds.invert(FE, [np.nan, 1, 1]) is None


def test_the_error_is_the_one_of_repeated_measurements():
    true, rng = measured(FE, 0.45, 0.02, 1.8), np.random.default_rng(1)
    error = np.array([1e-4, 1e-4, 1e-4]) * true
    runs = [ds.invert(FE, true + rng.normal(0, error)).natural for _ in range(1500)]
    assert ds.error(FE, true, np.diag(error ** 2)) == pytest.approx(np.std(runs), rel=0.08)


def test_the_best_proportion_has_the_least_error():
    plan = ds.plan(FE)
    assert 0.2 < plan["proportion"] < 0.8 and plan["low"] < plan["proportion"] < plan["high"]
    errors = [line[1] for line in plan["table"]]
    assert plan["error"] <= min(errors) * 1.0001
    assert plan["error"] < 0.1                                                     # ‰ on δ56Fe, 2σ


def test_the_best_pairs():
    found = ds.best_pairs("Fe")
    # Rudge et al. (2009): 56Fe-58Fe has the lowest error, closely followed by 57Fe-58Fe
    assert [f["pair"] for f in found[:2]] == [(56, 58), (57, 58)] and found[1]["error"] < 1.15 * found[0]["error"]
    assert [f["error"] for f in found] == sorted(f["error"] for f in found)


def test_the_published_mixture_of_two_real_spikes():
    # 46.80 % of a 57Fe spike and 53.20 % of a 58Fe one, 4 % worse than pure ones (Rudge et al. 2009), with the spikes of Oak Ridge
    one, two = np.array([0.001, 0.0697, 0.9288, 0.0005]), np.array([0.0039, 0.1378, 0.0125, 0.8458])
    found = {q: ds.plan(ds.DoubleSpike("Fe", (54, 56, 57, 58), tuple(q * one + (1 - q) * two)))["error"] for q in np.arange(0.40, 0.56, 0.004)}
    best = min(found, key=found.get)
    pure = next(f for f in ds.best_pairs("Fe") if f["pair"] == (57, 58))
    assert best == pytest.approx(0.468, abs=0.006) and found[best] / pure["error"] == pytest.approx(1.04, abs=0.01)


def test_the_content_comes_with_it():
    # 1 µg of Fe of the spike for 1.5 µg of the sample
    per_g = ds.content(FE, 0.4, sample=1.0, solution=1.0, spike_content=1.0)
    weight = sum(s * spike.ELEMENTS["Fe"][k][0] for k, s in zip(FE.isotopes, FE.shares)) / sum(FE.shares)
    nature = sum(m * s for m, s in spike.ELEMENTS["Fe"].values())
    # the shares are of the four isotopes of iron: all of it
    assert per_g == pytest.approx(0.6 / 0.4 * nature / weight, rel=1e-3)


@pytest.mark.parametrize("isotopes, shares, said", [((54, 56, 57), (1, 2, 3), "Four"), ((54, 56, 57, 58), (0, 0, 0, 0), "composition"), ((54, 56, 57, 59), (1, 1, 1, 1), "isotopes")])
def test_what_is_missing_is_said(isotopes, shares, said):
    with pytest.raises(ValueError, match=said):
        ds.plan(ds.DoubleSpike("Fe", isotopes, shares))
