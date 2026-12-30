"""
How long a zoned olivine stayed hot: iron and magnesium diffuse between its core and its rim, and the shape of the profile
gives the time.

The rim is held at one composition, the core is wide enough to be untouched, and the profile started as a step: at the edge
of the crystal, or inside it when a new rim had grown first. Fick's second law is solved in one dimension with a
diffusion coefficient that follows the composition along the profile.

Diffusion coefficient: Dohmen & Chakraborty (2007), equation 27 with its erratum, for an oxygen fugacity above 1e-10 Pa;
six times slower along a and b than along c. In between: Costa & Chakraborty (2004). FMQ buffer: Frost (1991).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd

from . import minerals, uncertainty
from .thermometers import ZERO

R = 8.314462
LN10 = np.log(10)
SLOWER = 6                             # along a and b
LEAST_FUGACITY = -10                   # log10 Pa: under it, another mechanism
RANGE = (700, 1200)                    # °C, of the experiments
DAY, YEAR = 86400.0, 365.25 * 86400
LEAST = 6                              # analyses of a profile
SHAPES = ("best", "edge", "step")
ENDS = ("found", "first", "last")
LEAST_ZONING = 3                      # times the scatter of the analyses
_NODES, _STEPS = 180, 200
_WIDE = 3                              # times the length of the profile: the olivine beyond it


def log_fmq(celsius, mpa: float = 0.1):
    """log10 fO2 (Pa) of the fayalite, magnetite and quartz buffer, Frost (1991)."""
    kelvin = np.asarray(celsius, float) + ZERO
    return -25096.3 / kelvin + 8.735 + 0.110 * (10 * mpa - 1) / kelvin + 5


def coefficient(celsius, iron, delta_fmq: float = 0, mpa: float = 0.1, angle: float = 0):
    """
    Diffusion coefficient of Fe and Mg in olivine, m²/s.

    iron : Fe/(Fe + Mg) of the olivine. angle : degrees between the profile and the c axis
    """
    kelvin = np.asarray(celsius, float) + ZERO
    fugacity = log_fmq(celsius, mpa) + delta_fmq
    if np.any(fugacity < LEAST_FUGACITY):
        raise ValueError("An oxygen fugacity above 1e-10 Pa required")
    along_c = 10 ** (-9.21 - (201000 + (mpa * 1e6 - 1e5) * 7e-6) / (LN10 * R * kelvin) + (fugacity + 7) / 6 + 3 * (np.asarray(iron, float) - 0.1))
    slant = np.radians(angle)
    return along_c * (np.cos(slant) ** 2 + np.sin(slant) ** 2 / SLOWER)


@lru_cache(maxsize=400)
def march(edge: float, change: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    (x, t, u[t, x]) on a crystal of length 1: a step from 1 to 0 at `edge` that diffuses, with u = 1 kept at x = 0. The
    diffusion coefficient is 1 in the core, and exp(change) where u = 1.
    """
    from scipy.linalg import solve_banded                                        # 10 MB that a browser only loads for this
    x = np.linspace(0, 1, _NODES) ** 1.5                                         # closer nodes near the rim
    u = np.zeros(_NODES)
    if edge > 0:
        sides = np.concatenate([[0], (x[:-1] + x[1:]) / 2, [1]])                 # each node, the part of it under the step
        u = np.clip((edge - sides[:-1]) / np.diff(sides), 0, 1)
    u[0] = 1
    gap = np.diff(x)
    t = np.concatenate([[0], np.geomspace(2e-6, 1, _STEPS)])
    found = np.empty((len(t), _NODES))
    found[0] = u
    around = np.concatenate([[1], (gap[:-1] + gap[1:]) / 2, [gap[-1] / 2]])
    for i, dt in enumerate(np.diff(t), 1):
        before = u
        for _ in range(2):                                                       # with D of the middle of the step
            d = np.exp(change * (before + u) / 2)
            flow = (d[:-1] + d[1:]) / 2 / gap * dt
            bands = np.zeros((3, _NODES))
            bands[1] = 1
            bands[1, 1:] += flow / around[1:]
            bands[1, 1:-1] += flow[1:] / around[1:-1]
            bands[0, 2:] = -flow[1:] / around[1:-1]
            bands[2, :-1] = -flow / around[1:]
            u = solve_banded((1, 1), bands, before)
        found[i] = u
    return x, t, found


@dataclass
class Fit:
    """The best profile of one crystal. Lengths in µm from the rim, times in seconds."""
    x: np.ndarray                      # of the analyses, the rim at 0
    fo: np.ndarray                     # measured, mol%
    core: float                        # Fo, mol%
    rim: float
    edge: float                        # µm, where the step was at the start, 0 at the edge of the crystal
    seconds: float
    parts: dict                        # {"profile", "temperature", "fugacity": its 1σ of ln(time)}
    misfit: float                      # mol%, rms
    curve: tuple                       # (µm, Fo) of the model
    rows: np.ndarray                   # of the profile, those that are used
    both: bool = False                 # it went from rim to rim: the half with the wider zoning is used
    short: bool = False                # it stops before the untouched core
    other: float = None                # seconds with the other start, when the profile does not tell which one is right

    @property
    def error(self) -> float:
        """1σ of ln(time): the time is known within a factor exp(error)."""
        return float(np.sqrt(sum(part ** 2 for part in self.parts.values())))

    @property
    def ends(self) -> tuple[float, float]:
        return self.seconds * np.exp(-self.error), self.seconds * np.exp(self.error)


def _squares(x, y, edge, change):
    """(D × time in µm², sum of squares, core, rim) of the best model for each time of the grid."""
    wide = _WIDE * x.max()
    grid, t, u = march(round(edge / wide, 4), change)
    at = x / wide
    left = np.clip(np.searchsorted(grid, at) - 1, 0, len(grid) - 2)
    part = (at - grid[left]) / (grid[left + 1] - grid[left])
    u = u[1:, left] * (1 - part) + u[1:, left + 1] * part
    mean_u, mean_y = u.mean(axis=1, keepdims=True), y.mean()
    spread = ((u - mean_u) ** 2).sum(axis=1)
    slope = ((u - mean_u) * (y - mean_y)).sum(axis=1) / np.where(spread > 1e-9, spread, np.inf)
    core = mean_y - slope * mean_u[:, 0]
    return t[1:] * wide ** 2, ((core[:, None] + slope[:, None] * u - y) ** 2).sum(axis=1), core, core + slope


def _valley(log_t, squares):
    """(ln of the time with the least squares, these squares), between two steps of the grid."""
    i = int(np.argmin(squares))
    if not 0 < i < len(squares) - 1:
        return log_t[i], squares[i]
    a, b, c = np.polyfit(log_t[i - 1:i + 2] - log_t[i], squares[i - 1:i + 2], 2)
    if a <= 0:
        return log_t[i], squares[i]
    move = float(np.clip(-b / (2 * a), log_t[i - 1] - log_t[i], log_t[i + 1] - log_t[i]))
    return log_t[i] + move, max(c + b * move + a * move ** 2, 0)


def _envelope(x, y, edges, change):
    """(ln of the times, for each the least squares and which edge gives them, all the results)."""
    tried = [_squares(x, y, edge, change) for edge in edges]
    every = np.array([squares for _, squares, _, _ in tried])
    return np.log(tried[0][0]), every.min(axis=0), every.argmin(axis=0), tried


def _solve(x, y, stepped, change, edge=None):
    """(ln of D × time, core, rim, edge, sum of squares, 1σ of the logarithm)."""
    edges = [0.0]
    if stepped and edge is not None:
        edges = [edge]
    elif stepped:
        places = x.max() * np.linspace(0.03, 0.7, 14)
        best = _envelope(x, y, places, change)
        edges = [*places, *(places[best[2][int(np.argmin(best[1]))]] + (places[1] - places[0]) * np.linspace(-0.8, 0.8, 9))]
    log_t, squares, which, tried = _envelope(x, y, [max(e, 0) for e in edges], change)
    at, least = _valley(log_t, squares)
    of = tried[which[int(np.argmin(squares))]]
    noise = least / max(len(x) - 3 - stepped, 1)
    near = np.flatnonzero(squares <= least + 4 * noise)
    middle = int(np.argmin(squares))
    near = slice(max(min(near.min() if len(near) else middle, middle - 2), 0), max(near.max() if len(near) else middle, middle + 2) + 1)
    bend = np.polyfit(log_t[near] - at, squares[near], 2)[0] if len(log_t[near]) > 3 else 0
    error = np.sqrt(noise / bend) if bend > 0 else np.inf
    return at, float(np.interp(at, log_t, of[2])), float(np.interp(at, log_t, of[3])), max(edges[which[middle]], 0), least, float(error)


def toward_core(x, y, end: str = "found") -> tuple[np.ndarray, np.ndarray, bool]:
    """
    (distance from the rim, which analyses, whether both ends are rims). The rim is the end that is the farthest from the
    middle; of two rims, the one with the wider zoning, and half of the profile.
    """
    order = np.argsort(x, kind="stable")
    x, y = x[order], y[order]
    few, third = max(2, len(x) // 12), len(x) // 3
    middle = np.median(y[third: len(x) - third])
    first, last = y[:few].mean() - middle, y[-few:].mean() - middle
    from_last = abs(last) > abs(first) if end == "found" else end == "last"
    away = x[-1] - x if from_last else x - x[0]
    noise = np.median(np.abs(np.diff(y)))
    both = bool(end == "found" and first * last > 0 and min(abs(first), abs(last)) > max(0.4 * max(abs(first), abs(last)), 3 * noise))
    kept = away <= np.ptp(x) / 2 if both else np.ones(len(x), bool)
    kept = np.flatnonzero(kept)
    kept = kept[np.argsort(away[kept], kind="stable")]
    return away[kept], order[kept], both


def hopeless(x, y, celsius: float, delta_fmq: float = 0, mpa: float = 100) -> str | None:
    """Why fit() would give nothing, seen without any model: it takes no time."""
    known = np.isfinite(x) & np.isfinite(y)
    if known.sum() < LEAST or np.ptp(x[known]) == 0:
        return f"At least {LEAST} analyses at different distances required"
    if log_fmq(celsius, mpa) + delta_fmq < LEAST_FUGACITY:
        return "An oxygen fugacity above 1e-10 Pa required"
    y = y[known][np.argsort(x[known], kind="stable")]
    few, third = max(2, len(y) // 12), len(y) // 3
    zoning = max(abs(end.mean() - np.median(y[third: len(y) - third])) for end in (y[:few], y[-few:]))
    noise = np.median(np.abs(np.diff(y, 2))) / 1.65                      # 1σ, whatever the slope
    return None if zoning > max(2 * noise, 0.2) else "A zoning wider than the scatter of the analyses required"


def fit(distance, forsterite, celsius: float, delta_fmq: float = 0, mpa: float = 100, angle: float = 0, shape: str = "best", end: str = "found", edge: float = None,
        sigma_celsius: float = 10, sigma_fmq: float = 0.3) -> Fit:
    """
    The time that gives the profile its shape.

    distance : µm. forsterite : mol%
    angle : degrees between the profile and the c axis of the crystal
    shape : how it started: "edge", an even crystal in a new liquid; "step", a new rim around it; "best", the
        first unless the second is much closer to the analyses (F test, 99 %)
    edge : µm from the rim, where the step was, when something else tells it (calcium, phosphorus)
    end : where the rim is, "first" or "last" for the least or the greatest distance
    """
    from scipy.special import fdtrc
    x, y = np.asarray(distance, float), np.asarray(forsterite, float)
    known = np.flatnonzero(np.isfinite(x) & np.isfinite(y))
    if why := hopeless(x, y, celsius, delta_fmq, mpa):
        raise ValueError(why)
    away, rows, both = toward_core(x[known], y[known], end)
    rows = known[rows]
    y = y[rows]
    if len(rows) < LEAST:
        raise ValueError(f"At least {LEAST} analyses between the rim and the core required")
    change, answers = 0.0, {}
    for _ in range(2):                                   # D depends on the compositions, that the fit gives
        for stepped in {"edge": (False,), "step": (True,), "best": (False, True)}[shape]:
            answers[stepped] = _solve(away, y, stepped, change, edge)
        kept, other = answers[min(answers)], None
        if len(answers) == 2:
            free = len(y) - 4
            closer = free > 0 and fdtrc(1, free, (kept[4] - answers[True][4]) / max(answers[True][4] / free, 1e-12)) < 0.01
            kept, other = (answers[True], None) if closer else (kept, answers[True][0] if np.isfinite(answers[True][5]) else None)
        change = round(float(np.clip(-3 * LN10 * (kept[2] - kept[1]) / 100, -4, 4)), 2)
    log_dt, core, rim, start, squares, error = kept
    misfit = float(np.sqrt(squares / len(y)))
    if abs(rim - core) < max(LEAST_ZONING * misfit, 0.2) or not np.isfinite(error):
        raise ValueError("A zoning wider than the scatter of the analyses required")
    if not 0 < min(core, rim) <= max(core, rim) < 100:
        raise ValueError("A profile that reaches the core of the crystal required")
    iron = 1 - core / 100
    seconds = float(np.exp(log_dt) * 1e-12 / coefficient(celsius, iron, delta_fmq, mpa, angle))
    warmer, colder = (float(coefficient(celsius + side * sigma_celsius, iron, delta_fmq, mpa, angle)) for side in (1, -1))
    parts = {"profile": error, "temperature": abs(float(np.log(warmer / colder))) / 2, "fugacity": sigma_fmq * LN10 / 6}
    across = np.linspace(0, away.max(), 200)
    wide = _WIDE * away.max()
    grid, t, u = march(round(start / wide, 4), change)
    at = int(np.argmin(np.abs(np.log(t[1:] * wide ** 2) - log_dt))) + 1
    curve = core + (rim - core) * np.interp(across / wide, grid, u[at])
    return Fit(away, y, core, rim, float(start), seconds, parts, misfit, (across, curve), rows, both, bool(abs(curve[-1] - core) > 0.1 * abs(rim - core)),
               None if other is None else seconds * float(np.exp(other - log_dt)))


def said(seconds: float) -> str:
    """'7 days', '1.4 years'."""
    for size, name in ((YEAR, "years"), (DAY, "days"), (3600.0, "hours")):
        if seconds >= (2 if name != "hours" else 0) * size:
            return f"{float(f'{seconds / size:.2g}'):,.6g} {name}"


def between(low: float, high: float) -> str:
    """'4.2 to 6.5 days', '20 days to 2.1 years'."""
    first, last = said(low), said(high)
    return f"{first.split()[0]} to {last}" if first.split()[1] == last.split()[1] else f"{first} to {last}"


def forsterite(df: pd.DataFrame) -> pd.Series:
    """Fo (mol%) of the olivines: the column that says it, else from Mg and Fe. NaN for the other minerals."""
    if "Fo" in df:
        written = pd.to_numeric(df["Fo"], errors="coerce")
        return (written * (100 if written.max() <= 1 else 1)).where(lambda fo: fo.between(1, 100))
    if not {"SiO2", "MgO"} <= set(df):
        return pd.Series(np.nan, df.index)
    return minerals.forsterite(df)


def profiles(df: pd.DataFrame, by: str = None) -> dict[str, np.ndarray]:
    """
    {crystal: its rows}. The crystals are those of the column `by`, else the names in "Sample" without the number of the
    analysis, else a new one starts each time the distance starts again.
    """
    if "Distance" not in df:
        return {}
    fo, x = forsterite(df), pd.to_numeric(df["Distance"], errors="coerce")
    known = fo.notna() & x.notna()
    ways = [df[by].astype(str)] if by in df else []
    if not ways and "Sample" in df:
        names = df["Sample"].astype(str)
        ways = [names, names.map(uncertainty.stem)]
    turned = np.sign(x[known].diff()).replace(0, np.nan)
    again = (turned * turned.shift() < 0).reindex(df.index, fill_value=False)
    ways.append((again & ~again.shift(fill_value=False)).cumsum().add(1).astype(str).radd("Profile "))
    for way in ways:
        found = {str(name): np.flatnonzero((way == name) & known) for name in pd.unique(way[known])}
        found = {name: rows for name, rows in found.items() if len(rows) >= LEAST}
        if found:
            return found
    return {}
