"""
What the page offers under "Analyser", for the whole table: the names of every rock, the review of the values against published
rocks, the balance between two magmas, the formulas of the minerals. A part of Studio, see studio.py.
"""

import numpy as np
import pandas as pd

from geochem import diffusion, equilibrium, published
from geochem.balance import MINERALS, SETS, balance, best_balances, bulk_coefficients, default_minerals, measured
from geochem.classified import IGNEOUS, SEDIMENTARY, agreement, certainty, classified
from geochem.diagrams.diffusion import fits
from geochem.diagrams.fertility import is_mineral
from geochem.iron import total_feo
from geochem.quality import _oxide_total
from geochem.structural import formulas

KINDS = {"volcanic": "Volcaniques", "plutonic": "Plutoniques", "sedimentary": "Sédimentaires"}
QUESTIONS = {"Tholeiitic or calc-alkaline": "Tholéiitique ou calco-alcalin", "Alkaline or sub-alkaline": "Alcalin ou subalcalin", "Setting of a granite": "Contexte d’un granite"}
MINERAL_NAMES = {"olivine": "Olivine", "clinopyroxene": "Clinopyroxène", "orthopyroxene": "Orthopyroxène", "plagioclase": "Plagioclase", "hornblende": "Hornblende",
                 "biotite": "Biotite", "K-feldspar": "Feldspath potassique", "magnetite": "Magnétite", "ilmenite": "Ilménite", "apatite": "Apatite", "quartz": "Quartz"}
TOTALS = (95, 102)                     # wt%, with the loss on ignition
_MAJORS = ("SiO2", "TiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O")
NEAR = 6


class Analyses:
    def _analyses(self, df) -> list[str]:
        """Which ones this table allows."""
        if df.attrs.get("water") or self.dataset.water:
            return []
        zoned = ["durations"] * bool("Distance" in df and diffusion.profiles(df))
        if is_mineral(df) or zoned:
            crystals = zoned + ["formulas"] * bool(not formulas(df.head(50)).empty or not formulas(df).empty)
            return crystals + ["balance"] * bool(crystals and set(_MAJORS) <= set(df) and df.loc[equilibrium.is_liquid(df), list(_MAJORS)].notna().all(axis=1).sum() > 1) + ["spike"]
        found = []
        if not classified(df).empty or not classified(df, "sedimentary").empty:
            found.append("names")
        if "SiO2" in df and df["SiO2"].notna().any():
            found.append("review")
        whole = [c for c in _MAJORS if c in df]
        iron = total_feo(df)
        if len(whole) == len(_MAJORS) and iron is not None and (df[whole].notna().all(axis=1) & iron.notna()).sum() > 1:
            found.append("balance")
        return found + ["spike"]

    def _lines(self, s, rows) -> tuple[list[str], list[list[str]]]:
        """The header and the first cells of each row: where it is, its name, its group."""
        names = self._names(s)
        own = s["group"] if s["group"] in self.df and s["group"] != self._names_column(s) else None
        group = self.df[own].astype(object).where(self.df[own].notna(), "") if own else None
        return (["Colonne" if self.dataset.across else "Ligne", "Nom", *([str(own)] if own else [])],
                [[str(self.lines[r] or ""), str(names[r]), *([str(group[r])] if own else [])] for r in rows])

    def _measured(self, s):
        """(table, its rows in the opened one, its errors at 1σ)"""
        df, _, rows, errors, _ = self._prepared(s)
        if not s["average"]:
            errors = self._errors_of(s).iloc[rows].reset_index(drop=True)
        return df, rows, errors

    def classes(self, settings, kind=None) -> dict:
        """Every rock in every classification: a cell is [field, how often it stays there within the errors (%)]."""
        s = self.usable(settings)
        df, rows, errors = self._measured(s)
        kind = kind or ("sedimentary" if self.main == "Altération et roches sédimentaires" else "igneous")
        names = classified(df, kind)
        sure = certainty(df, errors, kind)
        together = agreement(names, df)
        head, lines = self._lines(s, rows)
        questions = [QUESTIONS[q] for q in together]

        def cell(name, i):
            field = names[name].iloc[i]
            return ["", None] if pd.isna(field) else [str(field), None if pd.isna(p := sure[name].iloc[i]) else int(round(100 * p))]

        body = [line + ["" if pd.isna(v) else v for v in together.iloc[i]] + [cell(name, i) for name in names] for i, line in enumerate(lines)]
        flat = [[*head, *questions, *(part for name in names for part in (name, f"{name}, certitude (%)"))],
                *([c for x in line for c in (x if isinstance(x, list) else [x])] for line in body)]
        flat = [["" if c is None else str(c) for c in line] for line in flat]
        return {"kind": kind, "head": [*head, *questions, *names], "fixed": len(head), "questions": questions, "rows": body, "ids": [int(r) for r in rows], "given": bool(errors.notna().any(axis=None)),
                "figures": [name for name in (*IGNEOUS, *SEDIMENTARY) if name in names], "file": self._file(flat, len(head))}

    def _file(self, lines, fixed) -> str:
        from studio import _spreadsheet

        return _spreadsheet(lines, {1: False} | ({2: True} if fixed == 3 else {}))

    def review(self, settings, kind=None) -> dict:
        """What is out of the ordinary, next to the published rocks with the same silica, and the totals."""
        from studio import _with_comma, ALIASES, _canonical_unit

        s = self.usable(settings)
        df, rows, _ = self._measured(s)
        found = published.review(df, kind)
        _, lines = self._lines({**s, "group": None}, rows)
        total = _oxide_total(df)
        dry = _oxide_total(df.drop(columns="LOI", errors="ignore"))               # many laboratories give the oxides on a dry basis
        whole = df[[c for c in _MAJORS if c in df]].notna().all(axis=1) & (sum(c in df for c in _MAJORS) == len(_MAJORS))
        low, high = TOTALS
        off = [i for i, v in enumerate(total) if whole.iloc[i] and not low <= v <= high and not low <= dry.iloc[i] <= high]
        ids = [int(rows[i]) for i in [*off, *found.values["row"]]]
        body = [[*lines[i], "Total des oxydes", _with_comma(v, 4 if v >= 100 else 3), f"{low} à {high}", "%", ""] for i, v in enumerate(total) if i in off]
        for odd in found.values.itertuples(index=False):
            unit = "%" if odd.element in ALIASES and _canonical_unit(odd.element) == "wt%" else "ppm"
            rank = min(max(odd.rank, 0.01), 99.99)
            body.append([*lines[odd.row], odd.element, _with_comma(odd.value), _with_comma(odd.usual), unit, f"{rank:.2f}".rstrip("0").rstrip(".").replace(".", ",")])
        head = ["Colonne" if self.dataset.across else "Ligne", "Nom", "Valeur", "Mesuré", "Habituel", "Unité", "Rang (%)"]
        return {"compared": found.compared, "units": [[name, times] for name, times in found.units.items()], "head": head, "rows": body, "ids": ids, "file": self._file([head, *body], 2)}

    def near(self, row, settings, kind=None) -> dict:
        """The published rocks most like this one, and its contents out of the ordinary."""
        s = self.usable(settings)
        df, rows, _ = self._measured(s)
        if row not in list(rows):
            raise ValueError("Cette analyse est retirée")
        one, kind = df.iloc[list(rows).index(row)], kind or s["published"]
        try:
            found = published.nearest(one, kind, NEAR)
        except ValueError:
            raise ValueError(f"Il faut au moins {published.ENOUGH} éléments mesurés") from None
        odd = published.unusual(one, kind)
        return {"rocks": [{"name": "" if r.name_ == "not given" else r.name_, "sample": r.sample, "title": r.title, "where": r.where, "doi": r.doi if r.doi.startswith("10.") else "", "difference": round(100 * r.difference),
                           "compared": int(r.compared), "place": [round(r.latitude, 2), round(r.longitude, 2)]} for r in found.rename(columns={"name": "name_"}).itertuples()],
                "unusual": [[name, float(f"{v.value:.3g}"), float(f"{v.usual:.3g}"), round(v.rank, 2)] for name, v in odd.iterrows()], "among": odd.attrs["among"]}

    # ── The balance between two magmas ──

    def _magmas(self, s) -> tuple[dict, object]:
        """The compositions to choose from, and what gives one of them."""
        df, _, rows = self.table(s)
        names = self._names(s).iloc[rows].reset_index(drop=True)
        if equilibrium.kinds(df).notna().any():                    # crystals beside glasses and rocks
            liquid = equilibrium.is_liquid(df)
            df, names = df[liquid].reset_index(drop=True), names[liquid.to_numpy()].reset_index(drop=True)
        return self._poles(df, names, s)

    def balance_form(self, settings) -> dict:
        s = self.usable(settings)
        families, composition = self._magmas(s)
        df = self.table(s)[0]
        families = [(family, found) for family, found in families if family != "Une composition publiée"]
        # only those with every major element
        magnesium = {key: float(one["MgO"]) for _, found in families for key in found
                     if (one := composition(key)[0]).reindex(_MAJORS).notna().all() and total_feo(pd.DataFrame([one])) is not None}
        poles = [[family, kept] for family, found in families if (kept := [[label, key] for key, label in found.items() if key in magnesium])]
        usual = [key for key in magnesium if key.startswith("group:")]
        among = usual if len(usual) > 1 else [key for key in magnesium if key.startswith("sample:")]
        ordered = sorted(among, key=magnesium.get)
        parent = ordered[-1] if ordered else None
        daughter = ordered[len(ordered) // 2 if len(ordered) > 2 else 0] if ordered else None
        shares = default_minerals(composition(parent)[0]) if parent else {name: m[1] for name, m in MINERALS.items()}
        beside = measured(df)
        return {"poles": poles, "from": parent, "to": daughter, "count": len(df),
                "minerals": [{"key": key, "name": MINERAL_NAMES[key], "end": MINERALS[key][0], "share": shares[key], "measured": beside[key][1] if key in beside else None} for key in MINERALS]}

    def _two(self, s, parent, daughter):
        _, composition = self._magmas(s)
        if parent == daughter:
            raise ValueError("Choisis deux compositions différentes")
        return composition(parent), composition(daughter)

    def balance(self, settings, parent, daughter, minerals) -> dict:
        """minerals : {name: share of its end-member, None for the usual one, "measured" for the mean of those of the table}"""
        from studio import _said, _with_comma

        s = self.usable(settings)
        (start, a), (end, b) = self._two(s, parent, daughter)
        beside = measured(self.table(s)[0]) if "measured" in minerals.values() else {}
        given = {name: beside[name][0] if share == "measured" and name in beside else None if share == "measured" else share for name, share in minerals.items() if name in MINERALS}
        own = {name: beside[name][1] for name, one in given.items() if isinstance(one, pd.Series)}
        try:
            found = balance(start, end, given)
        except ValueError as e:
            raise ValueError("Il manque " + str(e).split(": ", 1)[-1]) from None
        whole = found.cumulate
        kinds = [[name, MINERAL_NAMES[name], MINERALS[name][0], None if (share := found.compositions.get(name)) is None else round(share), round(found.minerals[name], 1), round(whole[name], 1), own.get(name)]
                 for name in found.minerals]
        traces = bulk_coefficients(start, end, found.melt) if 1 < found.melt < 99 else pd.Series(dtype=float)
        oxides = [[name, *(round(float(v), 2) + 0.0 for v in line)] for name, line in zip(found.oxides.index, found.oxides.to_numpy())]
        lines = [["Bilan", f"{a} → {b}", "", ""], ["Liquide restant (%)", _with_comma(found.melt, 4), "", ""], ["Somme des carrés des écarts", _with_comma(found.residual, 3), "", ""],
                 ["Minéral", "Composition", "% de la roche mère", "% du cumulat"], *([name, f"mesuré (n = {n})" if n else f"{end_}{share}" if end_ else "", _with_comma(x, 3), _with_comma(y, 3)] for _, name, end_, share, x, y, n in kinds),
                 ["Oxyde", "Mère (%)", "Calculé (%)", "Écart (%)"], *([name, *(_with_comma(v, 4) for v in values)] for name, *values in oxides),
                 *([["Élément", "D global", "", ""]] if len(traces) else []), *([name, _with_comma(d, 3), "", ""] for name, d in traces.items())]
        return {"melt": round(found.melt, 1), "residual": round(found.residual, 3), "freedom": found.freedom, "kind": found.kind, "minerals": kinds, "oxides": oxides,
                "traces": [[name, round(float(d), 2)] for name, d in traces.items()], "names": [a, b], "title": _said("Bilan de masse"), "file": self._file(lines, 0)}

    def best_balances(self, settings, parent, daughter) -> list[dict]:
        s = self.usable(settings)
        (start, _), (end, _) = self._two(s, parent, daughter)
        try:
            crystals = {name: one for name, (one, _) in measured(self.table(s)[0]).items()}
            # with the minerals of these rocks, and those too small for the probe to be sent on
            seen = {"among": [name for name in SETS if name in {*crystals, "magnetite", "ilmenite", "apatite"}]} if len(crystals) > 1 else {}
            ranked = best_balances(start, end, crystals, **seen)
        except ValueError as e:
            raise ValueError("Il manque " + str(e).split(": ", 1)[-1]) from None
        return [{"melt": round(one.melt, 1), "residual": round(one.residual, 3), "minerals": [[name, MINERAL_NAMES[name], round(share, 1)] for name, share in one.minerals.items()]} for one in ranked]

    def formulas(self, settings) -> dict:
        """The structural formula of every analysis."""
        from studio import _with_comma

        s = self.usable(settings)
        df, rows, _ = self._measured(s)
        found = formulas(df)
        _, lines = self._lines({**s, "group": None}, rows)
        digits = {c: 1 if c == "Oxygens" or c.startswith(("Total", "Fe2O3", "FeO")) or c in ("An", "Ab", "Or", "Wo", "En", "Fs", "Fo", "Prp", "Alm + Sps", "Grs", "Cr#", "Mg# (spinel)") else 3 for c in found}

        def written(value, places):
            return value if isinstance(value, str) else "" if pd.isna(value) else _with_comma(round(value, places), 7)

        head = ["Colonne" if self.dataset.across else "Ligne", "Nom", *found.columns]
        body = [[*line, *(written(v, digits[c]) for c, v in zip(found, row))] for line, row in zip(lines, found.itertuples(index=False, name=None))]
        return {"head": head, "rows": body, "ids": [int(r) for r in rows], "file": self._file([head, *body], 2)}

    def durations(self, settings) -> dict:
        """How long each zoned crystal stayed hot, with the conditions, and what weakens the answer."""
        from studio import _with_comma

        s = self.usable(settings)
        df = self.table(s)[0]
        low, high = diffusion.RANGE
        head = ["Cristal", "Analyses", "T (°C)", "Angle avec c (°)", "Fo du cœur", "Fo du bord", "Durée (jours)", "De (jours)", "À (jours)", "Part du profil (%)", "Au départ", "À savoir"]
        body = []
        for name, (fit, own, rows) in fits(df, s["diff_by"], **self._diffusion(s)).items():
            line = [name, str(len(rows)), _with_comma(own["celsius"]), _with_comma(own["angle"])]
            if not isinstance(fit, diffusion.Fit):
                body.append(line + [""] * 7 + ["Magma trop réduit pour cette équation" if "fugacity" in str(fit) else "Pas assez zoné, ou trop peu d’analyses"])
                continue
            days = lambda seconds: _with_comma(float(f"{seconds / diffusion.DAY:.3g}"), 7)
            warned = [text for text, true in (
                (f"Température hors des mesures ({low} à {high} °C).", not low <= own["celsius"] <= high),
                ("Le profil s’arrête avant le cœur : durée minimale.", fit.short),
                ("Bord à bord : seule la moitié la plus zonée compte.", fit.both),
                (f"Avec l’autre départ, tout aussi proche : {days(fit.other or 1)} jours.", fit.other is not None)) if true]
            start = f"Bord ajouté sur {_with_comma(round(fit.edge))} µm" if fit.edge else "Cristal homogène"
            body.append(line + [_with_comma(round(fit.core, 1)), _with_comma(round(fit.rim, 1)), days(fit.seconds), *map(days, fit.ends),
                                _with_comma(round(100 * fit.parts["profile"])), start, " ".join(warned)])
        return {"head": head, "rows": body, "file": self._file([head, *body], 2)}
