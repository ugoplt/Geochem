"""
Rock, soil and sediment powders of the laboratories: their recommended values.

Oxides in wt%, elements in ppm, FeOT for all the iron. Provenance:
- the "proposed values" of the U.S. Geological Survey, Open-File Report 02-223 (Taggart, 2002),
  chapters G, I, J, K, T, U and X. They come from the certificates of the USGS and of NIST, and from
  the compilations of Govindaraju (1994) and Potts et al. (1992). Each was read with the recovery
  printed beside it, which tells it from the measured mean.
- what is missing there of W-2, DNC-1 and BIR-1: the "best values" of USGS Bulletin 1623 (Flanagan,
  1984), as corrected in Open-File Report 86-220 (Flanagan, 1986). Only the means of three
  laboratories or more.
Where two chapters differ, by 10 % at most (BHVO-1), chapter X, from Potts et al. (1992), is kept.
BCR-2, BHVO-2 and BIR-1 agree within 12 % with GeoReM for the glasses made from them. Left out, for they do
not: Ni of BCR-2 (10 ppm), Ta (1.4) and Sn (1.9) of BHVO-2, Li, Lu, Hf, K2O and P2O5 of BIR-1.
BCR-2 holds 248 ppm of Mo, from its grinding: this is not a slip.
These values are those of 1984 to 2002: GeoReM and the certificates of today may be more precise.
"""
from __future__ import annotations

from .from_elements import SHARES

SURVEY = {"USGS Open-File Report 02-223": "10.3133/ofr02223"}
FLANAGAN = {"USGS Bulletin 1623": "10.3133/b1623", "USGS Open-File Report 86-220": "10.3133/ofr86220"}


def with_elements(values: dict) -> dict:
    """The oxides also as elements, in ppm: what a portable XRF or an ICP writes."""
    return {**{element: float(f"{values[oxide] * share * 1e4:.3g}") for oxide, (element, share) in SHARES.items() if oxide in values}, **values}


# Names short enough to be those of a well or of a sample: the analysis has to look like the material
SHORT = {"W-2", "G-2", "SY-3", "JA-2", "TILL-4", "GSD-3", "GSD-5", "GSD-6", "GSD-12"}

# {key: (family, name on the figure, pattern of its name, sources, values)}
POWDERS = {
    "BHVO-1": (
        "Poudres de roches (USGS)", "BHVO-1", r"bhvo-?1", SURVEY,
        {
            "FeOT": 11.01, "CaO": 11.4, "Na2O": 2.26, "K2O": 0.52, "Sc": 31.8, "Cr": 289,
            "Co": 45, "Ni": 121, "Zn": 105, "As": 0.4, "Rb": 11, "Sr": 403, "Zr": 179,
            "Sb": 0.16, "Cs": 0.13, "Ba": 139, "La": 15.8, "Ce": 39, "Pr": 5.2, "Nd": 25.2,
            "Sm": 6.2, "Eu": 2.06, "Gd": 6.4, "Tb": 0.96, "Dy": 5.3, "Ho": 0.99, "Er": 2.47,
            "Yb": 2.02, "Lu": 0.291, "Hf": 4.38, "Ta": 1.23, "W": 0.27, "Th": 1.08, "U": 0.42,
        }),
    "BHVO-2": (
        "Poudres de roches (USGS)", "BHVO-2", r"bhvo-?2", SURVEY,
        {
            "FeOT": 11.07, "CaO": 11.4, "Na2O": 2.22, "K2O": 0.52, "Sc": 32, "V": 317,
            "Cr": 280, "Co": 45, "Ni": 119, "Cu": 127, "Zn": 103, "Ga": 22, "Rb": 9.8,
            "Sr": 389, "Y": 26, "Zr": 172, "Nb": 18, "Ba": 130, "La": 15, "Ce": 38, "Pr": 5.57,
            "Nd": 25, "Sm": 6.2, "Eu": 2.19, "Gd": 6.3, "Tb": 0.9, "Dy": 5.28, "Ho": 1.04,
            "Er": 2.68, "Yb": 2, "Lu": 0.28, "Hf": 4.1, "Th": 1.2,
        }),
    "BCR-1": (
        "Poudres de roches (USGS)", "BCR-1", r"bcr-?1", SURVEY,
        {
            "FeOT": 12.07, "CaO": 6.95, "Na2O": 3.27, "K2O": 1.69, "Sc": 32.6, "Cr": 16,
            "Co": 37, "Ni": 13, "Zn": 129.5, "As": 0.65, "Rb": 47.2, "Sr": 330, "Zr": 190,
            "Sb": 0.62, "Cs": 0.96, "Ba": 681, "La": 24.9, "Ce": 53.7, "Pr": 6.8, "Nd": 28.8,
            "Sm": 6.59, "Eu": 1.95, "Gd": 6.68, "Tb": 1.05, "Dy": 6.34, "Ho": 1.26, "Er": 3.63,
            "Yb": 3.38, "Lu": 0.51, "Hf": 4.95, "Ta": 0.81, "W": 0.44, "Th": 5.98, "U": 1.75,
        }),
    "BCR-2": (
        "Poudres de roches (USGS)", "BCR-2", r"bcr-?2", SURVEY,
        {
            "SiO2": 54.1, "TiO2": 2.26, "Al2O3": 13.5, "FeOT": 12.42, "MgO": 3.59, "CaO": 7.12,
            "Na2O": 3.16, "K2O": 1.79, "Sc": 33, "V": 416, "Cr": 18, "Co": 37, "Cu": 19,
            "Zn": 127, "Ga": 23, "Rb": 48, "Sr": 346, "Y": 37, "Zr": 188, "Mo": 248, "Cs": 1.1,
            "Ba": 683, "La": 25, "Ce": 53, "Pr": 6.8, "Nd": 28, "Sm": 6.7, "Eu": 2, "Gd": 6.8,
            "Tb": 1.07, "Dy": 6.54, "Ho": 1.33, "Er": 3.45, "Yb": 3.5, "Lu": 0.51, "Hf": 4.8,
            "Pb": 11, "Th": 6.2, "U": 1.69,
        }),
    "BIR-1": (
        "Poudres de roches (USGS)", "BIR-1", r"bir-?1a?", SURVEY | FLANAGAN,
        {
            "SiO2": 47.96, "TiO2": 0.96, "Al2O3": 15.53, "FeOT": 10.16, "MnO": 0.175,
            "MgO": 9.7, "CaO": 13.32, "Na2O": 1.82, "Sc": 43.4, "V": 312.8, "Cr": 372.5,
            "Co": 51.5, "Ni": 173.5, "Cu": 124.7, "Zn": 71.2, "Ga": 15, "Sr": 106.6, "Y": 15.5,
            "Sb": 0.5, "Ba": 6.08, "La": 0.62, "Ce": 1.95, "Pr": 0.38, "Nd": 2.5, "Sm": 1.1,
            "Eu": 0.54, "Gd": 1.85, "Tb": 0.36, "Ho": 0.57, "Er": 1.7, "Yb": 1.65,
        }),
    "DNC-1": (
        "Poudres de roches (USGS)", "DNC-1", r"dnc-?1a?", FLANAGAN,
        {
            "SiO2": 47.15, "TiO2": 0.484, "Al2O3": 18.34, "FeOT": 8.973, "MnO": 0.148,
            "MgO": 10.13, "CaO": 11.49, "Na2O": 1.886, "K2O": 0.234, "P2O5": 0.07, "Li": 5.24,
            "Sc": 31.4, "V": 147.5, "Cr": 270.1, "Co": 56.93, "Ni": 246.7, "Cu": 99.7,
            "Zn": 70.7, "Ga": 14.7, "Rb": 4.7, "Sr": 144.5, "Y": 18.5, "Zr": 38.5, "Nb": 3.19,
            "Sb": 0.96, "Ba": 117.6, "La": 3.58, "Ce": 9.14, "Nd": 5.2, "Sm": 1.41, "Eu": 0.59,
            "Tb": 0.42, "Dy": 3, "Tm": 0.33, "Yb": 1.98, "Lu": 0.32, "Hf": 1.01,
        }),
    "W-2": (
        "Poudres de roches (USGS)", "W-2", r"w-?2a?", SURVEY | FLANAGAN,
        {
            "SiO2": 52.68, "TiO2": 1.062, "Al2O3": 15.45, "FeOT": 9.67, "MnO": 0.167,
            "MgO": 6.37, "CaO": 10.86, "Na2O": 2.2, "K2O": 0.63, "P2O5": 0.141, "Li": 9.56,
            "Sc": 36, "V": 258.8, "Cr": 93, "Co": 44, "Ni": 70, "Cu": 106.2, "Zn": 77,
            "Ga": 16.8, "As": 1.24, "Rb": 21, "Sr": 190, "Y": 23.4, "Zr": 94, "Nb": 6.75,
            "Sb": 0.79, "Cs": 0.99, "Ba": 170, "La": 11.4, "Ce": 24, "Nd": 14, "Sm": 3.3,
            "Eu": 1.1, "Tb": 0.63, "Ho": 0.76, "Yb": 2.05, "Lu": 0.33, "Hf": 2.56, "Ta": 0.5,
            "Th": 2.2, "U": 0.53,
        }),
    "AGV-1": (
        "Poudres de roches (USGS)", "AGV-1", r"agv-?1", SURVEY,
        {
            "TiO2": 1.05, "Al2O3": 17.1, "FeOT": 6.1, "MgO": 1.53, "CaO": 4.94, "Na2O": 4.26,
            "K2O": 2.91, "P2O5": 0.504, "Li": 12, "Be": 2.1, "Sc": 12.2, "V": 121, "Cr": 10.1,
            "Mn": 774, "Co": 15.3, "Ni": 16, "Cu": 60, "Zn": 88, "Ga": 20, "As": 0.85,
            "Rb": 67.3, "Sr": 662, "Y": 20, "Zr": 227, "Nb": 15, "Sb": 4.3, "Cs": 1.28,
            "Ba": 1226, "La": 38, "Ce": 67, "Pr": 7.6, "Nd": 33, "Sm": 5.9, "Eu": 1.64, "Gd": 5,
            "Tb": 0.7, "Dy": 3.6, "Ho": 0.67, "Er": 1.7, "Yb": 1.72, "Lu": 0.27, "Hf": 5.1,
            "Ta": 0.9, "W": 0.55, "Pb": 36, "Th": 6.5, "U": 1.92,
        }),
    "AGV-2": (
        "Poudres de roches (USGS)", "AGV-2", r"agv-?2", SURVEY,
        {
            "SiO2": 59.3, "TiO2": 1.05, "Al2O3": 16.91, "FeOT": 6.02, "MgO": 1.79, "CaO": 5.2,
            "Na2O": 4.19, "K2O": 2.88, "Sc": 13, "V": 120, "Cr": 17, "Co": 16, "Ni": 19,
            "Cu": 53, "Zn": 86, "Ga": 20, "Rb": 69, "Sr": 658, "Y": 20, "Zr": 230, "Nb": 15,
            "Sn": 2.3, "Sb": 0.6, "Cs": 1.16, "Ba": 1140, "La": 38, "Ce": 68, "Pr": 8.3,
            "Nd": 30, "Sm": 5.7, "Eu": 1.54, "Gd": 4.69, "Tb": 0.64, "Dy": 3.6, "Ho": 0.71,
            "Er": 1.79, "Yb": 1.6, "Lu": 0.25, "Hf": 5.08, "Ta": 0.89, "Pb": 13, "Th": 6.1,
            "U": 1.88,
        }),
    "GSP-1": (
        "Poudres de roches (USGS)", "GSP-1", r"gsp-?1", SURVEY,
        {
            "FeOT": 3.92, "CaO": 2.07, "Na2O": 2.8, "K2O": 5.51, "Sc": 6.2, "Cr": 13, "Co": 6.6,
            "Ni": 8.8, "Zn": 104, "As": 0.1, "Rb": 254, "Sr": 234, "Zr": 530, "Sb": 3.2,
            "Cs": 1.02, "Ba": 1310, "La": 184, "Ce": 399, "Nd": 196, "Sm": 26.3, "Eu": 2.33,
            "Gd": 12.1, "Ho": 1.01, "Yb": 1.7, "Lu": 0.214, "Hf": 15.5, "Ta": 0.97, "W": 0.62,
            "Th": 106, "U": 2.54,
        }),
    "GSP-2": (
        "Poudres de roches (USGS)", "GSP-2", r"gsp-?2", SURVEY,
        {
            "FeOT": 4.41, "CaO": 2.1, "Na2O": 2.78, "K2O": 5.38, "Sc": 6.3, "V": 52, "Cr": 20,
            "Co": 7.3, "Ni": 17, "Cu": 43, "Zn": 120, "Ga": 22, "Rb": 245, "Sr": 240, "Y": 28,
            "Zr": 550, "Nb": 27, "Mo": 2.1, "Cs": 1.2, "Ba": 1340, "La": 180, "Ce": 410,
            "Pr": 51, "Nd": 200, "Sm": 27, "Eu": 2.3, "Gd": 12, "Tb": 1.27, "Dy": 6.1, "Ho": 1,
            "Er": 2.2, "Yb": 1.6, "Lu": 0.23, "Hf": 14, "Pb": 42, "Th": 105, "U": 2.4,
        }),
    "G-2": (
        "Poudres de roches (USGS)", "G-2", r"g-?2", SURVEY,
        {
            "La": 89, "Ce": 160, "Pr": 18, "Nd": 55, "Sm": 7.2, "Eu": 1.4, "Gd": 4.3,
            "Tb": 0.48, "Dy": 2.4, "Ho": 0.4, "Er": 0.92, "Yb": 0.8,
        }),
    "RGM-1": (
        "Poudres de roches (USGS)", "RGM-1", r"rgm-?1", SURVEY,
        {
            "SiO2": 73.45, "TiO2": 0.267, "MgO": 0.275, "CaO": 1.15, "Na2O": 4.07, "K2O": 4.3,
        }),
    "SY-3": (
        "Autres poudres de roches", "SY-3", r"sy-?3", SURVEY,
        {
            "La": 1340, "Ce": 2230, "Pr": 223, "Nd": 670, "Sm": 109, "Eu": 17, "Gd": 105,
            "Tb": 18, "Dy": 118, "Ho": 29.5, "Er": 68, "Yb": 62,
        }),
    "JA-2": (
        "Autres poudres de roches", "JA-2", r"ja-?2", SURVEY,
        {
            "SiO2": 56.18, "TiO2": 0.67, "Al2O3": 15.32, "FeOT": 6.254, "MnO": 0.11,
            "MgO": 7.68, "CaO": 6.48, "Na2O": 3.08, "K2O": 1.8, "P2O5": 0.15,
        }),
    "SRM2704": (
        "Sols et sédiments", "NIST SRM 2704", r"(?:n|(?:nist-?|nbs-?|srm-?)+)2704", SURVEY,
        {
            "TiO2": 0.768, "Al2O3": 11.5, "FeOT": 5.29, "MgO": 1.99, "CaO": 3.64, "Na2O": 0.741,
            "K2O": 2.41, "P2O5": 0.229, "Li": 47.5, "Sc": 12, "V": 95, "Cr": 135, "Mn": 558,
            "Co": 14, "Ni": 44.1, "Cu": 98.6, "Zn": 438, "Ga": 15, "As": 23.4, "Sr": 130,
            "Mo": 5.2, "Cd": 3.45, "Sn": 9.5, "Sb": 3.79, "Ba": 414, "La": 29, "Ce": 72,
            "Nd": 32, "Eu": 1.3, "Yb": 2.8, "Tl": 1.06, "Pb": 161, "Th": 9.2, "U": 3.13,
        }),
    "SRM2709": (
        "Sols et sédiments", "NIST SRM 2709", r"(?:n|(?:nist-?|nbs-?|srm-?)+)2709", SURVEY,
        {
            "TiO2": 0.571, "Al2O3": 14.2, "FeOT": 4.5, "MgO": 2.5, "CaO": 2.64, "Na2O": 1.56,
            "K2O": 2.45, "P2O5": 0.142, "Sc": 12, "V": 112, "Cr": 130, "Mn": 538, "Co": 13.4,
            "Ni": 88, "Cu": 34.6, "Zn": 106, "Ga": 14, "As": 17.7, "Sr": 231, "Y": 18,
            "Ba": 968, "La": 23, "Ce": 42, "Yb": 1.6, "Pb": 18.9, "Th": 10.8,
        }),
    "SRM2710": (
        "Sols et sédiments", "NIST SRM 2710", r"(?:n|(?:nist-?|nbs-?|srm-?)+)2710", SURVEY,
        {
            "TiO2": 0.472, "Al2O3": 12.2, "FeOT": 4.35, "MgO": 1.41, "CaO": 1.75, "Na2O": 1.54,
            "K2O": 2.54, "P2O5": 0.243, "Sc": 8.7, "V": 76.6, "Cr": 39, "Mn": 10100, "Co": 10,
            "Ni": 14.3, "Cu": 2950, "Zn": 6952, "Ga": 34, "As": 626, "Sr": 240, "Y": 23,
            "Mo": 19, "Ag": 35.3, "Cd": 21.8, "Ba": 707, "La": 34, "Ce": 57, "Eu": 1, "Yb": 1.3,
            "Pb": 5532, "Th": 13.5,
        }),
    "SRM2711": (
        "Sols et sédiments", "NIST SRM 2711", r"(?:n|(?:nist-?|nbs-?|srm-?)+)2711", SURVEY,
        {
            "SiO2": 65.12, "TiO2": 0.51, "Al2O3": 12.34, "FeOT": 3.72, "MnO": 0.0823,
            "MgO": 1.74, "CaO": 4.03, "Na2O": 1.54, "K2O": 2.95, "P2O5": 0.197, "Sc": 9,
            "V": 81.6, "Cr": 47, "Mn": 638, "Co": 10, "Ni": 20.6, "Cu": 114, "Zn": 350.4,
            "Ga": 15, "As": 105, "Se": 1.5, "Br": 5, "Rb": 110, "Sr": 245.3, "Y": 25, "Zr": 230,
            "Mo": 1.6, "Ag": 4.63, "Cd": 41.7, "Sb": 19, "Cs": 6.1, "Ba": 726, "La": 40,
            "Ce": 69, "Nd": 31, "Eu": 1.1, "Yb": 2.7, "Pb": 1162, "Th": 13.6, "U": 2.6,
        }),
    "TILL-4": (
        "Sols et sédiments", "TILL-4", r"till-?4", SURVEY,
        {
            "TiO2": 0.818, "Al2O3": 14.4, "FeOT": 5.07, "MgO": 1.26, "CaO": 1.25, "Na2O": 2.45,
            "K2O": 3.25, "P2O5": 0.206, "Li": 30, "Be": 3.7, "Sc": 10, "V": 67, "Cr": 53,
            "Mn": 465, "Co": 8, "Ni": 17, "Cu": 237, "Zn": 70, "As": 111, "Br": 8.6, "Rb": 161,
            "Sr": 109, "Y": 33, "Zr": 385, "Nb": 15, "Mo": 16, "Sb": 1, "Cs": 12, "Ba": 395,
            "La": 41, "Ce": 78, "Nd": 30, "Yb": 3.4, "Ta": 1.6, "W": 204, "Pb": 50, "Bi": 40,
            "Th": 17.4, "U": 5,
        }),
    "LKSD-3": (
        "Sols et sédiments", "LKSD-3", r"lksd-?3", SURVEY,
        {
            "TiO2": 0.517, "Al2O3": 12.5, "FeOT": 5.16, "MgO": 1.99, "CaO": 2.29, "Na2O": 2.32,
            "K2O": 2.22, "P2O5": 0.252, "Li": 25, "Be": 1.9, "Sc": 13, "V": 82, "Cr": 87,
            "Mn": 1394, "Co": 30, "Ni": 47, "Cu": 35, "Zn": 152, "As": 27, "Sr": 240, "Y": 30,
            "Nb": 5, "Ag": 2.7, "Sn": 3, "Sb": 1.3, "Ba": 680, "La": 52, "Ce": 90, "Nd": 44,
            "Eu": 1.5, "Yb": 2.7, "Pb": 29, "Th": 11.4, "U": 4.6,
        }),
    "STSD-2": (
        "Sols et sédiments", "STSD-2", r"stsd-?2", SURVEY,
        {
            "TiO2": 0.784, "Al2O3": 16.1, "FeOT": 6.75, "MgO": 3.12, "CaO": 4, "Na2O": 1.75,
            "K2O": 2.12, "P2O5": 0.321, "Li": 65, "Be": 5.2, "Sc": 16, "V": 101, "Cr": 116,
            "Mn": 1084, "Co": 19, "Ni": 53, "Cu": 47, "Zn": 246, "As": 42, "Br": 4, "Rb": 104,
            "Sr": 400, "Y": 37, "Zr": 185, "Nb": 20, "Mo": 13, "Ag": 0.5, "Sn": 5, "Sb": 4.8,
            "Cs": 12, "Ba": 540, "La": 59, "Ce": 93, "Nd": 43, "Eu": 2, "Yb": 3.7, "Ta": 1.6,
            "W": 7, "Pb": 66, "Th": 17.2, "U": 18.6,
        }),
    "GSD-3": (
        "Sols et sédiments", "GSD-3", r"gsd-?3", SURVEY,
        {
            "TiO2": 1.07, "Al2O3": 12.1, "FeOT": 5.88, "MgO": 0.68, "CaO": 0.252, "Na2O": 0.324,
            "K2O": 2.43, "P2O5": 0.137, "Li": 33, "Be": 1.5, "Sc": 14.3, "V": 120, "Cr": 87,
            "Mn": 387, "Co": 11.7, "Ni": 25.6, "Cu": 177, "Zn": 52, "Ga": 15.9, "As": 17.6,
            "Sr": 90, "Y": 22, "Nb": 16, "Mo": 92, "Ba": 615, "La": 39, "Ce": 64, "Nd": 30,
            "Eu": 1.3, "Yb": 2.6, "Pb": 40, "Th": 9.2,
        }),
    "GSD-5": (
        "Sols et sédiments", "GSD-5", r"gsd-?5", SURVEY,
        {
            "TiO2": 0.901, "Al2O3": 15.5, "FeOT": 5.25, "MgO": 0.962, "CaO": 5.3, "Na2O": 0.404,
            "K2O": 2.04, "P2O5": 0.137, "Li": 45, "Be": 2.3, "Sc": 14.5, "V": 109, "Cr": 70,
            "Mn": 1162, "Co": 18.9, "Ni": 34, "Cu": 137, "Zn": 243, "Ga": 20.3, "As": 75,
            "Sr": 204, "Y": 26, "Nb": 19, "Ba": 440, "La": 46, "Ce": 89, "Nd": 35, "Eu": 1.4,
            "Yb": 2.9, "Pb": 112, "Th": 15.2,
        }),
    "GSD-6": (
        "Sols et sédiments", "GSD-6", r"gsd-?6", SURVEY,
        {
            "SiO2": 61.23, "TiO2": 0.78, "Al2O3": 14.16, "FeOT": 5.29, "MnO": 0.13, "MgO": 3,
            "CaO": 3.87, "Na2O": 2.31, "K2O": 2.44, "P2O5": 0.23, "Li": 40, "Be": 1.7, "Sc": 17,
            "V": 142, "Cr": 190, "Mn": 1007, "Co": 24.4, "Ni": 78, "Cu": 383, "Zn": 144,
            "Ga": 16.7, "As": 13.6, "Sr": 266, "Y": 23.8, "Nb": 12, "Mo": 7.7, "Ag": 0.36,
            "Cd": 0.43, "Sn": 2.8, "Sb": 1.25, "Ba": 330, "La": 39, "Ce": 68, "Nd": 33,
            "Eu": 1.5, "Ho": 0.78, "Yb": 2.1, "Tl": 1.08, "Pb": 27, "Bi": 5, "Th": 9, "U": 2.4,
        }),
    "GSD-12": (
        "Sols et sédiments", "GSD-12", r"gsd-?12", SURVEY,
        {
            "SiO2": 77.29, "TiO2": 0.25, "Al2O3": 9.3, "FeOT": 4.391, "MnO": 0.18, "MgO": 0.47,
            "CaO": 1.16, "Na2O": 0.44, "K2O": 2.91, "P2O5": 0.055,
        }),
}
