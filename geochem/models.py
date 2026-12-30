"""
What a process would give, to draw next to the samples: xy(df, x="Rb", y="Sr", model=Model("mix", a, b)).

A process changes a whole composition, and the axes are read on it as on the samples: an index, a sum or
a ratio needs nothing more. a and b are compositions: a row of the table, the mean of a group, the crust.

mix       C = (1 - f) Ca + f Cb, and an isotope ratio weighted by the content of its element
crystals  C = C0 F^(D - 1), fractional crystallization (Rayleigh), F the melt that is left
afc       C = C0 F^-z + r/(r - 1) Ca/z (1 - F^-z), z = (r + D - 1)/(r - 1), assimilation with fractional crystallization
          (DePaolo 1981, EPSL 53, 189-202), r the mass assimilated over the mass crystallized, F the magma that is left; an
          isotope ratio is weighted by what comes from the magma and from the wall rock
melt      C = C0 / (D + F (1 - D)), partial melting in equilibrium (batch), F the melt
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .aliases import ALIASES
from .formula import INDICES, _METALS, _OXIDES, NORM, Formula, FormulaError, read
from .recognizer import _canonical_unit

KINDS = ("mix", "crystals", "afc", "melt")
_IRON = ("FeO", "Fe2O3", "FeOT", "Fe2O3T")
_STEPS = 200
# {ratio: the element whose content weights it}. Not the ages nor the ratios of a parent to its daughter
CARRIERS = {"87Sr/86Sr": "Sr", "eSr": "Sr", "143Nd/144Nd": "Nd", "eNd": "Nd", "176Hf/177Hf": "Hf", "eHf": "Hf", "187Os/188Os": "Os",
            "206Pb/204Pb": "Pb", "207Pb/204Pb": "Pb", "208Pb/204Pb": "Pb"}


def _element(name: str) -> str:
    return "Fe" if name in (*_IRON, "iron") else _OXIDES[name][0] if name in _OXIDES else name


def _parts(name: str) -> list[str]:
    """What a name of a formula is found from."""
    if name in NORM:
        raise FormulaError("unmixed", f"No model for {name}", name)
    if name in INDICES:
        return [part for part in INDICES[name][0]]
    if name in CARRIERS or name in _METALS or name in _OXIDES or name in _IRON or name in ALIASES and _canonical_unit(name) in ("wt%", "ppm"):
        return [name]
    raise FormulaError("unmixed", f"No model for {name}", name)


def _used(df, *axes) -> list[str]:
    return list(dict.fromkeys(part for axis in axes for name in Formula(axis, df).names for part in _parts(name)))


def needed_elements(df: pd.DataFrame, *axes: str, kind: str = "crystals") -> list[str]:
    """The elements whose partition coefficient decides of the curve on these axes: that of an isotope ratio too when a wall rock is assimilated."""
    parts = [CARRIERS.get(part, part) if kind == "afc" else part for part in _used(df, *axes)]
    return list(dict.fromkeys(_element(part) for part in parts if part not in CARRIERS))


def composition_of(values: dict) -> pd.Series:
    """A published composition, in ppm, with its oxides too."""
    oxides = {oxide: values[metal] / ppm for oxide, (metal, ppm, _) in _OXIDES.items() if metal in values and metal != "Fe"}
    return pd.Series({**values, **oxides}, dtype=float)


@dataclass
class Model:
    kind: str
    start: pd.Series
    end: pd.Series | None = None              # for a mixture, or the wall rock that is assimilated
    d: dict = field(default_factory=dict)     # {element: partition coefficient, solid over melt}
    until: float = 0.5                        # the largest share crystallized or melted
    names: tuple = ("", "")
    r: float = 0.3                            # mass assimilated over mass crystallized, from 0 to under 1

    def _contents(self, of: pd.Series, part: str) -> dict[str, float]:
        """The columns of a composition that give a part of a formula: itself, or the other way to write the element."""
        element = _element(part)
        same = [c for c in of.index if c not in CARRIERS and c in ALIASES and _element(c) == element and _canonical_unit(c) in ("wt%", "ppm")]
        found = {c: float(of[c]) for c in same if isinstance(of[c], (int, float, np.number)) and np.isfinite(of[c])}
        if not found:
            raise FormulaError("pole", f"A composition has no {element}", element)
        return found

    def _coefficient(self, element: str) -> float:
        if element not in self.d:
            raise FormulaError("coefficient", f"No partition coefficient for {element}", element)
        return self.d[element]

    def _assimilated(self, element: str, share):
        """What is left of the content of the magma, and what a content of the wall rock has brought: C = first C0 + second Ca."""
        r, d = self.r, self._coefficient(element)
        z, left = (r + d - 1) / (r - 1), np.log(1 - share)
        brought = left if abs(z) < 1e-9 else -np.expm1(-z * left) / z
        return np.exp(-z * left), r / (r - 1) * brought

    def _composition(self, parts, share, attrs) -> pd.DataFrame:
        out = {}
        for part in parts:
            carrier = CARRIERS.get(part)
            if self.kind == "afc":
                element = carrier or _element(part)
                first, second = (self._contents(pole, element) for pole in (self.start, self.end))
                name = self._common(first, second, element)
                own, brought = self._assimilated(element, share)
                if carrier:
                    ratios = self._ratios(part)
                    a, b = own * first[name], brought * second[name]
                    out[part] = (a * ratios[0] + b * ratios[1]) / (a + b)
                else:
                    out |= {c: own * first[c] + brought * second[c] for c in first if c in second}
                continue
            if carrier and self.kind != "mix":
                if not np.isfinite(self.start.get(part, np.nan)):
                    raise FormulaError("pole", f"A composition has no {part}", part)
                out[part] = np.full(len(share), float(self.start[part]))
            elif carrier:
                ratios = self._ratios(part)
                first, second = (self._contents(pole, carrier) for pole in (self.start, self.end))
                name = self._common(first, second, carrier)
                a, b = (1 - share) * first[name], share * second[name]
                out[part] = (a * ratios[0] + b * ratios[1]) / (a + b)
            elif self.kind == "mix":
                first, second = (self._contents(pole, part) for pole in (self.start, self.end))
                self._common(first, second, _element(part))
                out |= {c: (1 - share) * first[c] + share * second[c] for c in first if c in second}
            else:
                element = _element(part)
                contents = self._contents(self.start, part)
                d, melt = self._coefficient(element), 1 - share if self.kind == "crystals" else share
                factor = melt ** (d - 1) if self.kind == "crystals" else 1 / (d + melt * (1 - d))
                out |= {c: value * factor for c, value in contents.items()}
        found = pd.DataFrame(out)
        found.attrs |= attrs
        return found

    def _ratios(self, part: str) -> list[float]:
        ratios = [float(pole.get(part, np.nan)) for pole in (self.start, self.end)]
        if not np.isfinite(ratios).all():
            raise FormulaError("pole", f"A composition has no {part}", part)
        return ratios

    @staticmethod
    def _common(first, second, element) -> str:
        name = next((c for c in first if c in second), None)
        if name is None:
            raise FormulaError("pole", f"The compositions do not give {element} in the same way", element)
        return name

    def places(self, x: str, y: str, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The curve on two axes, and the share of the second composition, crystallized or melted at each of its points."""
        last = 1.0 if self.kind == "mix" else self.until
        # a melt of nothing has no composition when D is 0
        first = 1e-3 if self.kind == "melt" else 0.0
        share = np.unique(np.round(np.concatenate([np.linspace(first, last, _STEPS), self.marks()]), 12))
        found = self._composition(_used(df, x, y), share, {k: v for k, v in df.attrs.items() if k == "water"})
        return read(x, found).values.to_numpy(), read(y, found).values.to_numpy(), share

    def marks(self) -> np.ndarray:
        """The shares worth a mark: every 10 %, closer when the curve stops early."""
        last = 1.0 if self.kind == "mix" else self.until
        step = 0.1 if last > 0.45 else 0.05 if last > 0.2 else 0.01 if last <= 0.05 else 0.02
        marks = np.arange(0 if self.kind != "melt" else 1, round(last / step, 6) + 1e-9) * step
        return np.round(marks, 12)

    def said(self) -> str:
        if self.kind == "mix":
            return f"Mixing, {self.names[0]} to {self.names[1]}"
        if self.kind == "afc":
            return f"Assimilation of {self.names[1]} with crystallization, {self.names[0]}, r = {self.r:g}" + "".join(f", D({e}) = {d:g}" for e, d in self.d.items())
        what = "Fractional crystallization" if self.kind == "crystals" else "Batch melting"
        return f"{what} of {self.names[0]}".removesuffix(" of ") + "".join(f", D({e}) = {d:g}" for e, d in self.d.items())
