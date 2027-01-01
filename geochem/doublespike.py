"""
Double spike: two isotopes of the element are added together, and four isotopes are measured. The mixture then gives three
unknowns at once: how much spike it holds, the mass fractionation of the sample and the one of the instrument.

With P = ln(mass / mass of the isotope below the line), T, n and m the ratios of the spike, of the standard and the measured ones:
    m = (λ T + (1 − λ) n exp(a P)) exp(b P)
λ (from the proportion of spike), a (the sample) and b (the instrument) are found by Newton's method, as in Rudge, Reynolds & Bourdon (2009).
Both fractionations follow the exponential law. a > 0: the sample is heavier than the standard.
"""
from __future__ import annotations

from itertools import combinations
from typing import NamedTuple

import numpy as np

from .spike import ELEMENTS

# Ratio of the usual δ. Elements whose composition also changes with radioactive decay (Sr, Nd, Hf, Os, Pb) ask for a second run, without spike: not here
DELTAS = {
    "Ca": (44, 42), "Ti": (49, 47), "Cr": (53, 52), "Fe": (56, 54), "Ni": (60, 58), "Zn": (66, 64), "Zr": (94, 90), "Mo": (98, 95), "Cd": (114, 110), "Ba": (137, 134),
    "Sm": (152, 149), "Gd": (160, 158), "Dy": (163, 161), "Er": (168, 166), "Yb": (174, 171), "W": (184, 182), "Pt": (198, 194),
}
VOLTS, SECONDS, OHMS, KELVIN = 10.0, 8 * 60.0, 1e11, 300.0                         # all the beams together, and the time they are measured for
CHARGE, BOLTZMANN = 1.602176634e-19, 1.380649e-23
ROOM = 1.25


class DoubleSpike(NamedTuple):
    element: str
    isotopes: tuple                      # mass numbers of the four; the first one is below the line
    shares: tuple                        # of the atoms of the spike, in the same order, in any unit


class Found(NamedTuple):
    natural: float                       # exponent of the sample against the standard
    bias: float                          # exponent of the instrument
    proportion: float                    # moles of the element from the spike, of those of the four isotopes in the mixture
    fraction: float                      # λ


def _check(own: DoubleSpike) -> None:
    if len(set(own.isotopes)) != 4 or len(own.shares) != 4:
        raise ValueError("Four different isotopes are required")
    if any(k not in ELEMENTS[own.element] for k in own.isotopes):
        raise ValueError(f"Stable isotopes of {own.element} are required")
    if not all(np.isfinite(v) and v >= 0 for v in own.shares) or own.shares[0] < 0 or sum(own.shares) <= 0:
        raise ValueError("The composition of the double spike is required")


def _system(own: DoubleSpike):
    """P, shares of the spike and of the standard among the four isotopes."""
    known = ELEMENTS[own.element]
    mass, nature = np.array([known[k] for k in own.isotopes]).T
    spiked = np.asarray(own.shares, float)
    return np.log(mass / mass[0]), spiked / spiked.sum(), nature / nature.sum()


def _mixture(logs, spiked, nature, proportion, a, b):
    """The atoms of the four isotopes as the instrument sees them, and their derivatives on the proportion, a and b."""
    sample = nature * np.exp(a * logs)
    total = sample.sum()
    sample = sample / total
    seen = np.exp(b * logs)
    mixed = (proportion * spiked + (1 - proportion) * sample) * seen
    slopes = np.stack([(spiked - sample) * seen, (1 - proportion) * sample * (logs - (sample * logs).sum()) * seen, mixed * logs])
    return mixed, slopes


def _ratios(mixed, slopes):
    return mixed[1:] / mixed[0], (slopes[:, 1:] / mixed[0] - mixed[1:] * slopes[:, :1] / mixed[0] ** 2).T


def invert(own: DoubleSpike, ratios, nature=None) -> Found | None:
    """The three unknowns from the ratios of the last three isotopes to the first one. None when no mixture has these ratios."""
    _check(own)
    ratios = np.asarray(ratios, float)
    if ratios.shape != (3,) or not (np.isfinite(ratios) & (ratios > 0)).all():
        return None
    logs, spiked, natural = _system(own)
    if nature is not None:
        natural = np.asarray(nature, float) / np.sum(nature)
    for start in (0.5, 0.2, 0.8, 0.05, 0.95):
        x = np.array([start, 0.0, 0.0])
        for _ in range(60):
            seen, slopes = _ratios(*_mixture(logs, spiked, natural, *x))
            gap = np.log(ratios / seen)
            if not np.isfinite(gap).all():
                break
            try:
                step = np.linalg.solve(slopes / seen[:, None], gap)
            except np.linalg.LinAlgError:
                break
            # a step that stays between no spike and nothing but spike
            size = min(1.0, 10 / max(np.abs(step[1:]).max(), 1e-300))
            while size > 1e-6 and not 0 < x[0] + size * step[0] < 1:
                size /= 2
            x = x + size * step
            if np.abs(step).max() < 1e-12:
                break
        gap = np.log(ratios / _ratios(*_mixture(logs, spiked, natural, *x))[0]) if 0 < x[0] < 1 and np.abs(x[1:]).max() < 50 else np.array([np.inf])
        if np.abs(gap).max() < 1e-9 and abs(x[1]) < 10 and abs(x[2]) < 15:
            p, a, b = (float(v) for v in x)
            sample = natural * np.exp(a * logs)
            below = p * spiked[0] + (1 - p) * sample[0] / sample.sum()
            return Found(a, b, p, float(p * spiked[0] / below))
    return None


def error(own: DoubleSpike, ratios, covariance) -> float:
    """1σ of the exponent of the sample, from the covariance of the three ratios."""
    found = invert(own, ratios)
    if found is None:
        return np.nan
    logs, spiked, nature = _system(own)
    _, slopes = _ratios(*_mixture(logs, spiked, nature, found.proportion, found.natural, found.bias))
    back = np.linalg.inv(slopes)
    return float(np.sqrt((back @ np.asarray(covariance, float) @ back.T)[1, 1]))


def delta(exponent, element: str, pair=None):
    """‰, for the isotopes of this δ, the usual one by default."""
    above, below = pair or DELTAS[element]
    return 1000 * np.expm1(exponent * np.log(ELEMENTS[element][above][0] / ELEMENTS[element][below][0]))


def _expected(element: str, isotopes, spiked, proportion, volts=VOLTS, seconds=SECONDS):
    """
    2σ (‰) expected on the usual δ, from the counting statistics and the noise of the amplifiers. spiked: (…, 4) shares of the spike among the four isotopes; proportion: (…).
    All the isotopes of the element share the beam.
    """
    known = ELEMENTS[element]
    logs, _, nature = _system(DoubleSpike(element, tuple(isotopes), (1, 1, 1, 1)))
    held = sum(known[k][1] for k in isotopes) / sum(s for _, s in known.values())
    spiked, p = np.asarray(spiked, float), np.asarray(proportion, float)[..., None]
    mixed = p * spiked + (1 - p) * nature
    # the isotopes that are not among the four take their part of the beam
    beams = volts * mixed / (1 + (1 - p) * (1 / held - 1))
    variance = (4 * BOLTZMANN * KELVIN * OHMS + CHARGE * OHMS * beams) / seconds
    slopes = np.stack([(spiked - nature) / mixed, (1 - p) * nature * (logs - (nature * logs).sum()) / mixed, np.broadcast_to(logs, mixed.shape)], -1)
    slopes = np.concatenate([slopes, np.ones_like(slopes[..., :1])], -1)             # logs of the four beams: the last unknown is their size
    with np.errstate(all="ignore"):
        good = np.abs(np.linalg.det(slopes)) > 1e-13
        back = np.linalg.inv(np.where(good[..., None, None], slopes, np.eye(4)))
        sigma = np.sqrt((back[..., 1, :] ** 2 * variance / beams ** 2).sum(-1))
    above, below = DELTAS[element]
    return np.where(good, 2000 * sigma * abs(np.log(known[above][0] / known[below][0])), np.inf)


def plan(own: DoubleSpike, volts: float = VOLTS, seconds: float = SECONDS) -> dict:
    """
    The proportion of spike (moles of the element, of the whole mixture) that gives the least error, the error (2σ, ‰, on the usual δ), the proportions between
    which it stays within a quarter of it, and a table [[proportion, error]].
    """
    _check(own)
    _, spiked, _ = _system(own)
    def errors(p):
        return _expected(own.element, own.isotopes, np.broadcast_to(spiked, (len(p), 4)), p, volts, seconds)
    grid = np.linspace(0.001, 0.999, 999)
    found = errors(grid)
    if not np.isfinite(found).any():
        raise ValueError("A spike that differs from the sample by two isotopes is required")
    at = int(np.argmin(found))
    good = grid[found <= ROOM * found[at]]
    steps = np.arange(0.1, 0.91, 0.1)
    return {"proportion": float(grid[at]), "error": float(found[at]), "low": float(good[0]), "high": float(good[-1]), "table": [[float(p), float(e)] for p, e in zip(steps, errors(steps))]}


def best_pairs(element: str, many: int = 5) -> list[dict]:
    """
    Which two isotopes to spike, were they pure: [{"pair", "isotopes", "share" (of the first one in the spike), "proportion", "error"}], the best first;
    each pair with the four isotopes that suit it best.
    """
    best = {}
    for isotopes in combinations(sorted(k for k, (_, s) in ELEMENTS[element].items() if s), 4):
        for pair in combinations(isotopes, 2):
            one, two = (np.eye(4)[isotopes.index(k)] for k in pair)
            (q0, q1), (p0, p1) = (0.02, 0.98), (0.02, 0.98)
            for _ in range(4):
                q, p = (v.ravel() for v in np.meshgrid(np.linspace(q0, q1, 15), np.linspace(p0, p1, 15)))
                found = _expected(element, isotopes, q[:, None] * one + (1 - q[:, None]) * two, p)
                at = int(np.argmin(found))
                wide, tall = (q1 - q0) / 7, (p1 - p0) / 7
                q0, q1, p0, p1 = max(q[at] - wide, 0.005), min(q[at] + wide, 0.995), max(p[at] - tall, 0.005), min(p[at] + tall, 0.995)
            if np.isfinite(found[at]) and (pair not in best or found[at] < best[pair]["error"]):
                best[pair] = {"pair": pair, "isotopes": isotopes, "share": float(q[at]), "proportion": float(p[at]), "error": float(found[at])}
    return sorted(best.values(), key=lambda v: v["error"])[:many]


def content(own: DoubleSpike, proportion, sample: float, solution: float, spike_content: float) -> float:
    """ppm of the element in the sample. sample, solution: g; spike_content: µg of the element per g of solution."""
    known = ELEMENTS[own.element]
    _, spiked, _ = _system(own)
    weight = float(sum(s * known[k][0] for k, s in zip(own.isotopes, spiked)))
    held = sum(known[k][1] for k in own.isotopes)
    grams = sum(m * s for m, s in known.values()) / held                                 # of the whole element, per mole of the four isotopes
    return spike_content * solution / weight * (1 - proportion) / proportion * grams / sample
