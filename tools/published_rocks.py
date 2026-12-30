"""
Makes geochem/published.npz, the rocks to compare one's own with, from the compilation of Gard, Hasterok & Halpin (2019),
https://doi.org/10.5281/zenodo.3359791, CC BY 4.0:

    python tools/published_rocks.py complete.zip reference.csv geochem/published.npz

Kept: volcanic, plutonic and sedimentary rocks, sampled at the outcrop or in a core, with every major element, a total of 96
to 102.5 %, Rb, Sr, Y, Zr, Nb, Ba, La, Yb, Th and twenty trace elements at least. Then a few at random in each square of one
degree, or a well studied volcano would weigh more than a continent.
"""

import json
import sys

import numpy as np
import pandas as pd

OXIDES = {"SiO2": "sio2", "TiO2": "tio2", "Al2O3": "al2o3", "MgO": "mgo", "MnO": "mno", "CaO": "cao", "Na2O": "na2o", "K2O": "k2o", "P2O5": "p2o5"}
MAJORS = ["SiO2", "TiO2", "Al2O3", "FeOT", "MgO", "CaO", "Na2O", "K2O", "P2O5"]
TRACES = ("Sc V Cr Co Ni Cu Zn Ga Rb Sr Y Zr Nb Cs Ba La Ce Pr Nd Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta Pb Th U").split()
NEEDED = ["Rb", "Sr", "Y", "Zr", "Nb", "Ba", "La", "Yb", "Th"]
PLACES = {"outcrop sample", "unknown", "drill chips/cuttings", "core diamond", "core unspecified", "log"}
IN_A_SQUARE = {"volcanic": 4, "plutonic": 5, "sedimentary": 12}
FE = 0.8998                                    # FeO in Fe2O3


def chosen(path) -> pd.DataFrame:
    columns = ["sample_name", "rock_name", "rock_origin", "rock_group", "material", "latitude", "longitude", "ref_id", "loi",
               "feo", "fe2o3", "feo_tot", "fe2o3_tot", *OXIDES.values(), *(t.lower() + "_ppm" for t in TRACES)]
    raw = pd.read_csv(path, usecols=columns, encoding="latin-1", low_memory=False)

    def positive(name):
        return pd.to_numeric(raw[name], errors="coerce").where(lambda v: v > 0)

    table = pd.DataFrame({name: positive(column) for name, column in OXIDES.items()} | {t: positive(t.lower() + "_ppm") for t in TRACES})
    both = (positive("feo") + FE * positive("fe2o3"))
    table["FeOT"] = positive("feo_tot").fillna(FE * positive("fe2o3_tot")).fillna(both).fillna(FE * positive("fe2o3")).fillna(positive("feo"))
    total = table[[*MAJORS, "MnO"]].sum(axis=1) + positive("loi").fillna(0)
    kind = raw["rock_origin"].where(raw["rock_origin"].isin(["volcanic", "plutonic"])).fillna(raw["rock_group"].where(raw["rock_group"] == "sedimentary"))
    good = (table[MAJORS + NEEDED].notna().all(axis=1) & total.between(96, 102.5) & kind.notna() & raw["material"].fillna("unknown").isin(PLACES)
            & (table[TRACES].notna().sum(axis=1) >= 20) & raw["latitude"].between(-90, 90) & raw["longitude"].between(-180, 180))
    table = table[good]
    table = table[~table.round(3).duplicated()]
    about = raw.loc[table.index, ["latitude", "longitude", "ref_id", "rock_name", "sample_name"]].assign(kind=kind[table.index])
    order = np.random.default_rng(1).permutation(len(table))
    table, about = table.iloc[order], about.iloc[order]
    rank = about.groupby(["kind", about["latitude"].round(), about["longitude"].round()]).cumcount()
    kept = (rank < about["kind"].map(IN_A_SQUARE)).to_numpy()
    return table[kept], about[kept]


def studies(path, used) -> list[list[str]]:
    """[title, journal and year, DOI] of each study."""
    given = pd.read_csv(path, encoding="latin-1").set_index("ref_id").reindex(used)

    def text(value, most=160):
        return "" if pd.isna(value) else " ".join(str(value).replace("^", '"').split())[:most]

    out = []
    for row in given.itertuples():
        year = "" if pd.isna(row.year) else str(int(float(row.year)))
        where = ", ".join(part for part in (text(row.journal, 60), year) if part)
        name = text(row.title) or text(row.author) or text(row.data_source)
        out.append([name[:1].upper() + name[1:], where, text(row.doi, 80)])
    return out


def main(source, references, out):
    table, about = chosen(source)
    values = table.to_numpy(float).T
    small = np.where(values > 65000, np.nan, values).astype(np.float16)
    names, name = np.unique(about["rock_name"].fillna("").astype(str).str.lower(), return_inverse=True)
    used, study = np.unique(about["ref_id"], return_inverse=True)
    kinds = list(IN_A_SQUARE)
    said = json.dumps({"columns": list(table.columns), "kinds": kinds, "names": list(names), "studies": studies(references, used),
                       "samples": about["sample_name"].fillna("").astype(str).str[:24].tolist()}, ensure_ascii=False, separators=(",", ":"))
    pairs = small.view(np.uint8).reshape(*small.shape, 2)                  # the two bytes of a number apart: smaller once compressed
    np.savez_compressed(out, values=np.moveaxis(pairs, 2, 0), kind=about["kind"].map(kinds.index).to_numpy(np.uint8), name=name.astype(np.uint16),
                        study=study.astype(np.uint16), latitude=(about["latitude"] * 100).round().to_numpy(np.int16), longitude=(about["longitude"] * 100).round().to_numpy(np.int16),
                        said=np.frombuffer(said.encode(), np.uint8))
    print(len(table), "rocks,", len(used), "studies")


if __name__ == "__main__":
    main(*sys.argv[1:])
