"""A table for the paper: how many analyses, their mean and scatter, for each value of each group."""
from __future__ import annotations

import pandas as pd

from .diagrams.stats import _chemistry_cols

STATISTICS = {"n": "count", "mean": "mean", "sd": "std", "median": "median", "min": "min", "max": "max"}


def summary(df: pd.DataFrame, group_col: str = None, extra: pd.DataFrame = None) -> pd.DataFrame:
    """
    One row per group and per column of numbers that has a value in it: n, mean, sd (n - 1),
    median, min, max. The analyses without a group are left out.

    extra : more columns, one row per row of df, such as those of calculated()
    """
    numbers = df[_chemistry_cols(df)]
    if extra is not None:
        numbers = pd.concat([numbers, extra.select_dtypes("number").drop(columns=numbers.columns, errors="ignore")], axis=1)
    by = df[group_col] if group_col else pd.Series("", index=df.index)
    rows = [{"group": str(group), "column": column, **found}
            for group, members in numbers.groupby(by, sort=False)
            for column, found in members.agg(list(STATISTICS.values())).rename({old: new for new, old in STATISTICS.items()}).to_dict().items()
            if found["n"]]
    found = pd.DataFrame(rows, columns=["group", "column", *STATISTICS])
    found["sd"] = found["sd"].mask(found["sd"] < 1e-12 * found["mean"].abs(), 0)          # the rounding of the computer
    return found.astype({"n": int})
