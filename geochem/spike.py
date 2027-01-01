"""
Isotope dilution: a known mass of an element enriched in one isotope, the spike, is mixed with the sample; the ratio of the
mixture gives how much of the element the sample held.

With a and b the atomic shares of the tracer and of the reference isotope, in the sample (s) and in the spike (p), and R the
measured a/b:  N(sample) = N(spike) (a_p − R b_p) / (R b_s − a_s). The error of R is multiplied by
R (R_p − R_s) / ((R_p − R)(R − R_s)), the least where R = √(R_s R_p).
"""
from __future__ import annotations

from typing import NamedTuple

import numpy as np

# {element: {mass number: (atomic mass, share of the atoms in nature)}}: IUPAC, as compiled by Rudge, Reynolds & Bourdon (2009) for the
# elements with four isotopes or more. A share of 0: made in a reactor
ELEMENTS = {
    "Mg": {24: (23.9850417, 0.7899), 25: (24.985837, 0.1), 26: (25.982593, 0.1101)},
    "K": {39: (38.9637065, 0.932581), 40: (39.9639982, 0.000117), 41: (40.9618253, 0.067302)},
    "Ca": {40: (39.9625912, 0.96941), 42: (41.9586183, 0.00647), 43: (42.9587668, 0.00135), 44: (43.9554811, 0.02086), 46: (45.9536827, 0.00004), 48: (47.952533, 0.00187)},
    "Ti": {46: (45.9526295, 0.0825), 47: (46.9517638, 0.0744), 48: (47.9479471, 0.7372), 49: (48.9478708, 0.0541), 50: (49.9447921, 0.0518)},
    "Cr": {50: (49.9460496, 0.04345), 52: (51.9405119, 0.83789), 53: (52.9406538, 0.09501), 54: (53.9388849, 0.02365)},
    "Fe": {54: (53.9396148, 0.05845), 56: (55.9349421, 0.91754), 57: (56.9353987, 0.02119), 58: (57.9332805, 0.00282)},
    "Ni": {58: (57.9353479, 0.680769), 60: (59.9307906, 0.262231), 61: (60.9310604, 0.011399), 62: (61.9283488, 0.036345), 64: (63.9279696, 0.009256)},
    "Zn": {64: (63.9291466, 0.4863), 66: (65.9260368, 0.279), 67: (66.9271309, 0.041), 68: (67.9248476, 0.1875), 70: (69.925325, 0.0062)},
    "Sr": {84: (83.913425, 0.005571), 86: (85.9092624, 0.0986), 87: (86.9088793, 0.070031), 88: (87.9056143, 0.825798)},
    "Rb": {85: (84.9117897, 0.7217), 87: (86.9091805, 0.2783)},
    "Zr": {90: (89.9047037, 0.5145), 91: (90.905645, 0.1122), 92: (91.9050401, 0.1715), 94: (93.9063158, 0.1738), 96: (95.908276, 0.028)},
    "Mo": {92: (91.90681, 0.1484), 94: (93.9050876, 0.0925), 95: (94.9058415, 0.1592), 96: (95.9046789, 0.1668), 97: (96.906021, 0.0955), 98: (97.9054078, 0.2413), 100: (99.907477, 0.0963)},
    "Cd": {106: (105.906458, 0.0125), 108: (107.904183, 0.0089), 110: (109.903006, 0.1249), 111: (110.904182, 0.128), 112: (111.9027572, 0.2413), 113: (112.9044009, 0.1222), 114: (113.9033581, 0.2873), 116: (115.904755, 0.0749)},
    "Ba": {130: (129.90631, 0.00106), 132: (131.905056, 0.00101), 134: (133.904503, 0.02417), 135: (134.905683, 0.06592), 136: (135.90457, 0.07854), 137: (136.905821, 0.11232), 138: (137.905241, 0.71698)},
    "Nd": {142: (141.907719, 0.272), 143: (142.90981, 0.122), 144: (143.910083, 0.238), 145: (144.912569, 0.083), 146: (145.913112, 0.172), 148: (147.916889, 0.057), 150: (149.920887, 0.056)},
    "Sm": {144: (143.911995, 0.0307), 147: (146.914893, 0.1499), 148: (147.914818, 0.1124), 149: (148.91718, 0.1382), 150: (149.917271, 0.0738), 152: (151.919728, 0.2675), 154: (153.922205, 0.2275)},
    "Gd": {152: (151.919788, 0.002), 154: (153.920862, 0.0218), 155: (154.922619, 0.148), 156: (155.92212, 0.2047), 157: (156.923957, 0.1565), 158: (157.924101, 0.2484), 160: (159.927051, 0.2186)},
    "Dy": {156: (155.924278, 0.0006), 158: (157.924405, 0.001), 160: (159.925194, 0.0234), 161: (160.92693, 0.1891), 162: (161.926795, 0.2551), 163: (162.928728, 0.249), 164: (163.929171, 0.2818)},
    "Er": {162: (161.928775, 0.0014), 164: (163.929197, 0.0161), 166: (165.93029, 0.3361), 167: (166.932045, 0.2293), 168: (167.932368, 0.2678), 170: (169.93546, 0.1493)},
    "Yb": {168: (167.933894, 0.0013), 170: (169.934759, 0.0304), 171: (170.936322, 0.1428), 172: (171.9363777, 0.2183), 173: (172.9382068, 0.1613), 174: (173.9388581, 0.3183), 176: (175.942568, 0.1276)},
    "Hf": {174: (173.94004, 0.0016), 176: (175.9414018, 0.0526), 177: (176.94322, 0.186), 178: (177.9436977, 0.2728), 179: (178.9458151, 0.1362), 180: (179.9465488, 0.3508)},
    "Lu": {175: (174.9407752, 0.97401), 176: (175.9426897, 0.02599)},
    "W": {180: (179.946706, 0.0012), 182: (181.948206, 0.265), 183: (182.9502245, 0.1431), 184: (183.9509326, 0.3064), 186: (185.954362, 0.2843)},
    "Os": {184: (183.952491, 0.0002), 186: (185.953838, 0.0159), 187: (186.9557479, 0.0196), 188: (187.955836, 0.1324), 189: (188.9581449, 0.1615), 190: (189.958445, 0.2626), 192: (191.961479, 0.4078)},
    "Re": {185: (184.9529545, 0.374), 187: (186.9557501, 0.626)},
    "Pt": {190: (189.95993, 0.00014), 192: (191.961035, 0.00782), 194: (193.962664, 0.32967), 195: (194.964774, 0.33832), 196: (195.964935, 0.25242), 198: (197.967876, 0.07163)},
    "Pb": {202: (201.972159, 0), 205: (204.974482, 0), 204: (203.97302, 0.014), 206: (205.97444, 0.241), 207: (206.975872, 0.221), 208: (207.976627, 0.524)},
    "Th": {229: (229.0317627, 0), 230: (230.0331341, 0.0002), 232: (232.0380558, 0.9998)},
    "U": {233: (233.0396344, 0), 234: (234.0409504, 0.000054), 235: (235.0439282, 0.007204), 236: (236.0455662, 0), 238: (238.050787, 0.992742)},
}
# The tracer and the reference that laboratories often take
USUAL = {
    "Mg": (25, 24), "K": (40, 39), "Ca": (42, 44), "Ti": (47, 48), "Cr": (53, 52), "Fe": (57, 56), "Ni": (61, 60), "Zn": (67, 66),
    "Sr": (84, 88), "Rb": (87, 85), "Zr": (91, 90), "Mo": (97, 95), "Cd": (111, 114), "Ba": (135, 138), "Nd": (150, 146), "Sm": (149, 147),
    "Gd": (155, 158), "Dy": (161, 163), "Er": (167, 166), "Yb": (171, 174), "Hf": (180, 177), "Lu": (176, 175), "W": (183, 184), "Os": (190, 192),
    "Re": (185, 187), "Pt": (194, 195), "Pb": (205, 206), "Th": (229, 232), "U": (236, 238),
}

ROOM = 1.25                              # times the least amplification: a dose that is still good
POOR = 3                                 # amplification from which a mixture is poor
TIMES = (0.1, 0.2, 0.5, 1, 2, 5, 10)
UNITS = ("element", "isotope", "nmol")


class Spike(NamedTuple):
    element: str
    tracer: int                          # mass number of the isotope that the spike brings
    reference: int                       # of the one it is measured against
    content: float                       # of the spike solution, see unit
    tracer_share: float                  # % of the atoms of the element in the spike
    reference_share: float
    unit: str = "element"                # µg of the element per g, "isotope": µg of the tracer per g, "nmol": nmol of the tracer per g
    ratio: float | None = None           # tracer/reference of the sample, when it is not the one of nature

    @property
    def isotopes(self) -> dict:
        return ELEMENTS[self.element]

    @property
    def weight(self) -> float:
        """Atomic weight of the element in the spike; what is not one of the two isotopes counts as in nature."""
        a, b = self.tracer_share / 100, self.reference_share / 100
        others = [(m, s) for k, (m, s) in self.isotopes.items() if k not in (self.tracer, self.reference) and s]
        rest = sum(m * s for m, s in others) / sum(s for _, s in others) if others else self.isotopes[self.reference][0]
        return a * self.isotopes[self.tracer][0] + b * self.isotopes[self.reference][0] + max(1 - a - b, 0) * rest

    @property
    def moles(self) -> float:
        """Moles of the tracer per g of solution."""
        if self.unit == "nmol":
            return self.content * 1e-9
        if self.unit == "isotope":
            return self.content * 1e-6 / self.isotopes[self.tracer][0]
        return self.content * 1e-6 / self.weight * self.tracer_share / 100


def natural_ratio(spike: Spike) -> float:
    return spike.isotopes[spike.tracer][1] / spike.isotopes[spike.reference][1] if spike.ratio is None else spike.ratio


def pure_ratio(spike: Spike) -> float:
    return spike.tracer_share / spike.reference_share if spike.reference_share > 0 else np.inf


def _shares(spike: Spike) -> tuple[float, float]:
    """Of the tracer and of the reference, in the sample."""
    b = spike.isotopes[spike.reference][1]
    return natural_ratio(spike) * b, b


def _check(spike: Spike) -> None:
    if not (spike.content > 0 and 0 < spike.tracer_share <= 100 and 0 <= spike.reference_share < 100):
        raise ValueError("The content and the composition of the spike are required")
    if pure_ratio(spike) <= natural_ratio(spike):
        raise ValueError("A spike richer in the tracer than the sample is required")


def best_ratio(spike: Spike) -> float:
    """
    Tracer/reference of the mixture with the least amplification. An artificial tracer without any reference has no such
    ratio: 1 is then easy to measure.
    """
    low, high = natural_ratio(spike), pure_ratio(spike)
    if low == 0:
        return float(min(1, high / 10))
    return float(np.sqrt(low * high)) if np.isfinite(high) else float(max(10 * low, 1))


def amplification(spike: Spike, ratio):
    """What multiplies the relative error of the measured ratio in the one of the content."""
    ratio, low, high = np.asarray(ratio, float), natural_ratio(spike), pure_ratio(spike)
    with np.errstate(divide="ignore", invalid="ignore"):
        value = ratio / (ratio - low) * ((high - low) / (high - ratio) if np.isfinite(high) else 1)
    value = np.where((ratio > low) & (ratio < high), value, np.nan)
    return value if value.ndim else float(value)


# Student's t, 95 % on both sides, for 1 to 10 degrees of freedom
_STUDENT = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228)


def bias(spike: Spike, measured: float, true: float = None) -> float:
    """What multiplies the measured ratios to correct the mass bias, from the same ratio of an unspiked standard. true: of this standard, the one of nature by default."""
    held = spike.isotopes
    true = held[spike.tracer][1] / held[spike.reference][1] if true is None else true
    if not (true > 0 and measured > 0):
        raise ValueError("The measured and the true ratio of the standard are required")
    return true / measured


def calibrate(spike: Spike, ppm: float, rows) -> dict:
    """
    The content of the spike solution, in its unit, from mixtures with a solution of known content (µg/g) and natural composition: reverse isotope dilution.
    rows: [name, g of the known solution, g of spike, ratio, its 2σ in %]. {"content", "error" (95 %, from the scatter, None for a single mixture), "count", "rows": [{"name", "ratio",
    "content", "error" (2σ, of the measurement), "amplification", "why"}]}
    """
    one = spike._replace(content=1.0)
    _check(one)
    if not ppm > 0:
        raise ValueError("The content of the known solution is required")
    found = []
    for name, sample, solution, ratio, error in rows:
        out = {"name": name, "ratio": ratio, "content": None, "error": None, "amplification": None, "why": "missing"}
        found.append(out)
        if not all(v is not None and v > 0 for v in (sample, solution, ratio)):
            continue
        grown = amplification(one, ratio)
        if not np.isfinite(grown):
            out["why"] = "outside"
            continue
        value = float(ppm / content(one, ratio, sample, solution))
        out |= {"content": value, "error": value * grown * (error or 0) / 100, "amplification": grown, "why": None if grown < POOR else "over" if ratio > best_ratio(one) else "under"}
    values = np.array([f["content"] for f in found if f["content"] is not None])
    n = len(values)
    scatter = float((_STUDENT[n - 2] if n <= 11 else 2.2 - 0.24 * (1 - 11 / n)) * values.std(ddof=1) / np.sqrt(n)) if n > 1 else None
    return {"content": float(values.mean()) if n else None, "error": scatter, "count": n, "rows": found}


def _atoms(spike: Spike, ratio):
    """Moles of the element in the sample per mole of tracer added."""
    a, b = _shares(spike)
    return (1 - ratio / pure_ratio(spike)) / (ratio * b - a)


def _weight(spike: Spike) -> float:
    return sum(mass * share for mass, share in spike.isotopes.values()) / sum(share for _, share in spike.isotopes.values())


def content(spike: Spike, ratio, sample, solution, blank: float = 0):
    """ppm in the sample. sample, solution: g; blank: ng of the element, with the composition of the sample."""
    return (_atoms(spike, ratio) * spike.moles * solution * _weight(spike) - blank * 1e-9) / sample * 1e6


def dose(spike: Spike, ppm: float, sample: float, ratio: float = None):
    """g of the spike solution that bring the mixture to this ratio, the best one by default."""
    ratio = best_ratio(spike) if ratio is None else ratio
    return ppm * 1e-6 * sample / _weight(spike) / _atoms(spike, ratio) / spike.moles


def ratio_of(spike: Spike, ppm: float, sample: float, solution):
    """Tracer/reference of the mixture."""
    a, b = _shares(spike)
    atoms, added = ppm * 1e-6 * sample / _weight(spike), spike.moles * np.asarray(solution, float)
    return (atoms * a + added) / (atoms * b + added / pure_ratio(spike))


def plan(spike: Spike, ppm: float, sample: float) -> dict:
    """
    The dose of spike for a sample of about this content: g of solution, ratio and amplification, the doses between which the amplification stays within a
    quarter of the least one, and what other doses give.
    """
    _check(spike)
    if not (ppm > 0 and sample > 0):
        raise ValueError("The expected content and the mass of the sample are required")
    best = best_ratio(spike)
    least, at = amplification(spike, best), float(dose(spike, ppm, sample))
    grid = at * np.geomspace(1e-4, 1e4, 16001)
    good = grid[amplification(spike, ratio_of(spike, ppm, sample, grid)) <= ROOM * least]
    table = []
    for times in TIMES:
        ratio = float(ratio_of(spike, ppm, sample, times * at))
        table.append((times, times * at, ratio, amplification(spike, ratio)))
    low, high = float(good[0]), float(good[-1])
    return {"dose": at, "ratio": best, "amplification": least, "low": low if low > grid[0] else None, "high": high if high < grid[-1] else None,
            "natural": natural_ratio(spike), "pure": pure_ratio(spike), "table": table}


def contents(spike: Spike, rows, spike_error: float = 0, blank: float = 0) -> list[dict]:
    """
    Of each [name, g of sample, g of spike, ratio, its 2σ in %]: ppm, error (2σ, ppm), amplification, and why the result is poor or absent:
    "missing", "outside" (not between nature and the spike), "blank" (under it), "under", "over" or None.

    spike_error : 2σ in % of the content of the spike
    """
    _check(spike)
    found, best = [], best_ratio(spike)
    for name, sample, solution, ratio, error in rows:
        out = {"name": name, "ratio": ratio, "ppm": None, "error": None, "amplification": None, "why": "missing"}
        found.append(out)
        if not all(v is not None and v > 0 for v in (sample, solution, ratio)):
            continue
        grown = amplification(spike, ratio)
        if not np.isfinite(grown):
            out["why"] = "outside"
            continue
        ppm = float(content(spike, ratio, sample, solution, blank))
        if ppm <= 0:
            out["why"] = "blank"
            continue
        whole = float(content(spike, ratio, sample, solution))                      # the errors are those of what was measured, blank included
        out |= {"ppm": ppm, "error": whole * float(np.hypot(grown * (error or 0), spike_error)) / 100, "amplification": grown,
                "why": None if grown < POOR else "under" if ratio < best else "over"}
    return found
