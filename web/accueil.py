"""
What the first page shows before any file is opened: for each published example, a few
lines of the table as it is written, and the figure drawn from it by the tool itself.

    python web/accueil.py            writes web/exemples.js and web/vues/

Run it again when an example, or the look of these diagrams, changes.
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "web")]

import matplotlib.pyplot as plt                                          # noqa: E402
import studio                                                            # noqa: E402

REE = ["La", "Ce", "Pr", "Nd", "Sm", "Eu"]
# example: (its button, its diagram, columns shown before those the diagram reads, those it reads)
SHOWN = {
    "grand_canyon": ("Classification des roches", "TAS", ["Sample", "Group"], ["SiO2", "Na2O", "K2O"]),
    "oman": ("Spectres de terres rares", "Terres rares, chondrite (McDonough & Sun)", ["Sample ID", "Lithology"], REE),
    "arizona": ("Fertilité d’un magma", "Sr/Y vs Y", ["Sample", "Locality", "SiO2"], ["Sr", "Y"]),
    "arizona_micas": ("Datation par isochrone", "Isochrone Rb-Sr", ["Sample", "Mineral"],
                      ["87Rb/86Sr", "87Rb/86Sr 2SE", "87Sr/86Sr", "87Sr/86Sr 2SE"]),
    "anshan": ("Datation U-Pb, discordia", "Concordia U-Pb (Wetherill)", ["Sample", "Spot"],
               ["207Pb/235U", "207Pb/235U 1σ (%)", "206Pb/238U", "206Pb/238U 1σ (%)", "ρ"]),
    "caucasus": ("Âges de zircons détritiques", "Spectre d'âges U-Pb (zircons détritiques)", ["Sample", "Analysis"],
                 ["206Pb/238U age (Ma)", "206Pb/238U age 2σ (Ma)", "207Pb/206Pb age (Ma)", "207Pb/206Pb age 2σ (Ma)"]),
    "zircons": ("Oxybarométrie sur zircon", "Oxybarométrie et température (zircon)", ["Sample", "Spot_ID"],
                ["Ti_ppm", "Ce_ppm", "U_ppm"]),
    "taurus": ("Type de gisement d’après l’apatite", "Type de gisement (apatite)", ["Sample", "Description"],
               ["Mn (ppm)", "Sr (ppm)", "Y (ppm)", "La (ppm)", "Ce (ppm)"]),
    "matan": ("Minéraux à la microsonde", "Nom des pyroxènes (En-Fs-Wo)", ["Sample Name", "Mineral phase"],
              ["SiO2", "Al2O3", "FeO", "Fe2O3", "CaO", "Na2O", "MgO"]),
    "misti": ("Pression et température d’un magma", "Pression et température (clinopyroxène et liquide)", ["Analysis", "Sample"],
              ["SiO2 (wt%)", "Al2O3 (wt%)", "FeO (wt%)", "MgO (wt%)", "CaO (wt%)", "Na2O (wt%)"]),
    "kilauea": ("Durée entre recharge et éruption", "Durée de diffusion (olivine)", ["Sample", "Distance (µm)"],
                ["SiO2 (wt%)", "FeO (wt%)", "MgO (wt%)", "NiO (wt%)"]),
    "butte": ("Datation Ar-Ar par paliers", "Ar-Ar, spectre par paliers", ["Sample_No", "Run_ID", "Material"],
              ["Ar39_fA", "Age_Ma", "Age_Er_Ma"]),
    "svalbard": ("Potentiel pétrolier de schistes noirs", "Potentiel pétrolier (S2, COT)", ["Sample"],
                 ["TOC (wt%)", "S1 (mg HC/g)", "S2 (mg HC/g)", "Tmax (°C)", "HI (mg HC/g TOC)"]),
    "stockholm": ("Profil le long d’une carotte", "Profil en profondeur", ["Site"],
                  ["Sediment depth (cm)", "Pb (mg/kg)", "Cd (mg/kg)", "Cu (mg/kg)", "Zn (mg/kg)"]),
    "yucatan": ("Classification des eaux", "Piper", ["Sample", "Zone", "pH"],
                ["Ca (mg/L)", "Mg (mg/L)", "SO4 (mg/L)", "Cl (mg/L)"]),
}
LINES = 4
ZIRCONS = ROOT / "examples/usgs_yukon_tanana/geochronology_SHRIMP-RG_yukonTananaUpland_kreiner.csv"


def excerpt(name) -> dict:
    """The first lines of the file where these columns are filled, written as they are in it."""
    title, diagram, before, read = SHOWN[name]
    path = ZIRCONS if name == "zircons" else ROOT / "examples/published" / studio.EXAMPLES[name]
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:   # odd bytes in long descriptions
        head, *rows = csv.reader(f)
    at = [head.index(c) for c in before + read]
    def filled(row):
        return all(row[i].strip() not in ("", "nan") for i in at)
    start = next(i for i in range(len(rows)) if all(map(filled, rows[i:i + LINES])))
    return {"id": name, "title": title, "diagram": diagram, "lines": len(rows), "width": len(head),
            "columns": before + read, "read": len(read),
            "rows": [[start + i + 2, *(rows[start + i][c] for c in at)] for i in range(LINES)]}


def script() -> str:
    """The module the page reads."""
    lines = ",\n".join("  " + json.dumps(excerpt(name), ensure_ascii=False) for name in SHOWN)
    return f"// Written by accueil.py: a few lines of each published example\nexport const SHOWN = [\n{lines},\n];\n"


if __name__ == "__main__":
    os.environ["SOURCE_DATE_EPOCH"] = "0"                       # no date in the pictures
    (ROOT / "web/exemples.js").write_text(script(), encoding="utf-8")
    (ROOT / "web/vues").mkdir(exist_ok=True)
    for name, (_, diagram, *_) in SHOWN.items():
        example = studio.Studio.example(name)
        with plt.rc_context({"svg.hashsalt": name}):            # the same file each time
            picture = example.draw(diagram, example.settings, "svg")
        (ROOT / f"web/vues/{name}.svg").write_bytes(picture)
