"""
The caption of a figure and the paragraph on how it was made, in English ("en") or in French ("fr"), ready to paste.

`facts`, all optional:
    analyses     how many are drawn, None when the figure does not show them one by one
    groups       {name: how many of them}
    means        True when each point is the mean of the analyses of a sample
    axes         [x, y], the names of the axes of a figure where they are chosen
    errors       half-length of the error bars, in σ
    references   short names of the articles its fields, curves and constants come from
    rows, below  analyses in the table, and values given as below the detection limit
    by_hand, materials   analyses taken out one by one, and because they are reference materials
    cleaned      {"rows": analyses, "cells": values} that the filters of settings took out
    recalibrated (name of the material, its analyses, whether the drift was followed)
    solution     how the rocks were calculated from the solutions: mass, volume, dilution, blanks
    laser        how the concentrations were calculated: glass, internal, content, drift
    settings     what was chosen, as named in web/studio.py
"""
from __future__ import annotations

from .diagrams.environment import BACKGROUNDS, DEEPEST
from .diagrams.standards import STANDARDS
from .diagrams.thresholds import GUIDELINES
from .laser import isotope

MANY_GROUPS = 8        # beyond, they are counted and not named

SHOWS = {
    "TAS": ("Total alkalis versus silica (TAS) diagram", "Diagramme alcalins totaux selon silice (TAS)"),
    "K₂O vs SiO₂": ("K₂O versus SiO₂", "K₂O selon SiO₂"),
    "Zr/TiO₂ vs Nb/Y": ("Zr/TiO₂ versus Nb/Y classification of volcanic rocks", "Classification des roches volcaniques, Zr/TiO₂ selon Nb/Y"),
    "AFM": ("AFM diagram (Na₂O + K₂O, total FeO, MgO)", "Diagramme AFM (Na₂O + K₂O, FeO total, MgO)"),
    "Indice de Shand": ("Alumina saturation: A/NK versus A/CNK, in moles", "Saturation en alumine : A/NK selon A/CNK, en moles"),
    "MALI (Frost 2001)": ("Modified alkali-lime index (MALI) versus SiO₂", "Indice alcalino-calcique modifié (MALI) selon SiO₂"),
    "Tholéiitique ou calco-alcalin (Miyashiro)": ("Total FeO/MgO versus SiO₂, tholeiitic and calc-alkaline series", "FeO total/MgO selon SiO₂, séries tholéiitique et calco-alcaline"),
    "Ferreux ou magnésien (Frost)": ("Fe-number versus SiO₂, ferroan and magnesian rocks", "Fe-number selon SiO₂, roches ferreuses et magnésiennes"),
    "Volcanites, cations (Jensen)": ("Cation plot of volcanic rocks (Al, total Fe + Ti, Mg)", "Triangle des cations des volcanites (Al, Fe total + Ti, Mg)"),
    "Basaltes normatifs (Ne-Ol-Di-Hy-Q)": ("Normative basalt diagram (Ne-Ol-Di-Hy-Q)", "Diagramme des basaltes normatifs (Ne-Ol-Di-Hy-Q)"),
    "Minéraux normatifs (CIPW)": ("Normative minerals of each analysis (CIPW, wt%)", "Minéraux normatifs de chaque analyse (CIPW, % poids)"),
    "Deux axes au choix": ("Binary diagram", "Diagramme binaire"),
    "Triangle au choix": ("Ternary diagram", "Diagramme triangulaire"),
    "Harker (oxydes vs SiO₂)": ("Harker diagrams: major oxides versus SiO₂", "Diagrammes de Harker : oxydes majeurs selon SiO₂"),
    "Cr vs Ni": ("Ni versus Cr", "Ni selon Cr"),
    "Anomalie en Eu": ("Europium anomaly", "Anomalie en europium"),
    "Terres rares, chondrite (McDonough & Sun)": ("Chondrite-normalized rare earth element patterns", "Spectres de terres rares normalisés à la chondrite"),
    "Terres rares, chondrite (Boynton)": ("Chondrite-normalized rare earth element patterns", "Spectres de terres rares normalisés à la chondrite"),
    "Terres rares, autre normalisation": ("Normalized rare earth element patterns", "Spectres de terres rares normalisés"),
    "Spider, manteau primitif": ("Primitive mantle-normalized trace element patterns", "Spectres d'éléments en traces normalisés au manteau primitif"),
    "Spider, N-MORB": ("N-MORB-normalized trace element patterns", "Spectres d'éléments en traces normalisés au N-MORB"),
    "Spider, autre normalisation": ("Normalized trace element patterns", "Spectres d'éléments en traces normalisés"),
    "Sr-Nd": ("εNd versus ⁸⁷Sr/⁸⁶Sr", "εNd selon ⁸⁷Sr/⁸⁶Sr"),
    "Pb-Pb": ("Pb isotope ratios: ²⁰⁷Pb/²⁰⁴Pb and ²⁰⁸Pb/²⁰⁴Pb versus ²⁰⁶Pb/²⁰⁴Pb", "Rapports isotopiques du Pb : ²⁰⁷Pb/²⁰⁴Pb et ²⁰⁸Pb/²⁰⁴Pb selon ²⁰⁶Pb/²⁰⁴Pb"),
    "Manteau ou croûte recyclée (εHf, âge)": ("εHf(t) of zircon versus U-Pb age", "εHf(t) des zircons selon leur âge U-Pb"),
    "La/Yb vs Nb/Yb": ("La/Yb versus Nb/Yb", "La/Yb selon Nb/Yb"),
    "Nb/Y vs Zr/Y": ("Nb/Y versus Zr/Y", "Nb/Y selon Zr/Y"),
    "Zr vs Nb": ("Nb versus Zr", "Nb selon Zr"),
    "(La/Yb)N vs YbN": ("(La/Yb)ₙ versus Ybₙ", "(La/Yb)ₙ selon Ybₙ"),
    "Th/Yb vs Nb/Yb (Pearce)": ("Th/Yb versus Nb/Yb", "Th/Yb selon Nb/Yb"),
    "Contexte des basaltes (Ti, V)": ("V versus Ti/1000, tectonic setting of basalts", "V selon Ti/1000, contexte tectonique des basaltes"),
    "Contexte des granites (Rb, Y + Nb)": ("Rb versus Y + Nb, tectonic setting of granites", "Rb selon Y + Nb, contexte tectonique des granites"),
    "Contexte des granites (Nb, Y)": ("Nb versus Y, tectonic setting of granites", "Nb selon Y, contexte tectonique des granites"),
    "Contexte des granites (Rb, Yb + Ta)": ("Rb versus Yb + Ta, tectonic setting of granites", "Rb selon Yb + Ta, contexte tectonique des granites"),
    "Contexte des granites (Ta, Yb)": ("Ta versus Yb, tectonic setting of granites", "Ta selon Yb, contexte tectonique des granites"),
    "Concordia U-Pb (Wetherill)": ("Wetherill U-Pb concordia diagram", "Diagramme concordia U-Pb de Wetherill"),
    "Concordia U-Pb (Tera-Wasserburg)": ("Tera-Wasserburg U-Pb concordia diagram", "Diagramme concordia U-Pb de Tera-Wasserburg"),
    "Spectre d'âges U-Pb (zircons détritiques)": ("Distribution of U-Pb ages", "Distribution des âges U-Pb"),
    "Âge moyen pondéré": ("Weighted mean age", "Âge moyen pondéré"),
    "Isochrone Rb-Sr": ("Rb-Sr isochron diagram", "Isochrone Rb-Sr"),
    "Isochrone Sm-Nd": ("Sm-Nd isochron diagram", "Isochrone Sm-Nd"),
    "Isochrone Lu-Hf": ("Lu-Hf isochron diagram", "Isochrone Lu-Hf"),
    "Isochrone Re-Os": ("Re-Os isochron diagram", "Isochrone Re-Os"),
    "Isochrone Re-Os (molybdénite)": ("Re-Os isochron diagram of molybdenite, ¹⁸⁷Os versus ¹⁸⁷Re", "Isochrone Re-Os de la molybdénite, ¹⁸⁷Os selon ¹⁸⁷Re"),
    "Ar-Ar, spectre par paliers": ("Age spectra (⁴⁰Ar/³⁹Ar) of the step-heated samples (boxes: 2σ), with their plateau", "Spectres d'âges ⁴⁰Ar/³⁹Ar des échantillons chauffés par paliers (boîtes : 2σ), avec leur plateau"),
    "Ar-Ar, isochrone inverse": ("Inverse isochrons, ³⁶Ar/⁴⁰Ar versus ³⁹Ar/⁴⁰Ar", "Isochrones inverses, ³⁶Ar/⁴⁰Ar selon ³⁹Ar/⁴⁰Ar"),
    "Al-Mg, isochrone (chondres, CAI)": ("Al-Mg isochron diagram, δ²⁶Mg* versus ²⁷Al/²⁴Mg", "Isochrone Al-Mg, δ²⁶Mg* selon ²⁷Al/²⁴Mg"),
    "Refroidissement (âges, fermeture)": ("Cooling path: closure temperature of each dated mineral versus its age", "Chemin de refroidissement : température de fermeture de chaque minéral daté selon son âge"),
    "Profil d'âge dans un cristal": ("Ages across the crystals, from their rim, with the profiles of volume diffusion and of a front of fluid (error bars: 2σ)", "Âges à travers les cristaux, depuis leur bord, avec les profils d'une diffusion en volume et d'un front de fluide (barres d'erreur : 2σ)"),
    "Oxygène triple (δ¹⁷O, δ¹⁸O)": ("δ¹⁷O versus δ¹⁸O (VSMOW)", "δ¹⁷O selon δ¹⁸O (VSMOW)"),
    "Oxygène triple (Δ¹⁷O, Mg#)": ("Δ¹⁷O versus Mg#", "Δ¹⁷O selon Mg#"),
    "Hydrogène et eau (δD, H₂O)": ("δD versus water content", "δD selon la teneur en eau"),
    "Eaux (δ¹⁸O, δD)": ("δD versus δ¹⁸O of waters", "δD selon δ¹⁸O des eaux"),
    "Carbonates (δ¹³C, δ¹⁸O)": ("δ¹³C versus δ¹⁸O of carbonates", "δ¹³C selon δ¹⁸O des carbonates"),
    "Soufre (δ³⁴S)": ("Sulfur isotope compositions (δ³⁴S)", "Compositions isotopiques du soufre (δ³⁴S)"),
    "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)": ("Δ¹⁹⁹Hg versus δ²⁰²Hg", "Δ¹⁹⁹Hg selon δ²⁰²Hg"),
    "Potentiel pétrolier (S2, COT)": ("S2 versus total organic carbon, petroleum potential", "S2 selon le carbone organique total, potentiel pétrolier"),
    "Type et maturité de la matière organique (HI, Tmax)": ("Hydrogen index versus Tmax, type and maturity of organic matter", "Indice d'hydrogène selon Tmax, type et maturité de la matière organique"),
    "Type de matière organique (HI, OI)": ("Hydrogen index versus oxygen index, type of organic matter", "Indice d'hydrogène selon l'indice d'oxygène, type de matière organique"),
    "Source de la matière organique (C/N, δ¹³C)": ("C/N and δ¹³C of organic matter", "C/N et δ¹³C de la matière organique"),
    "Soufre et carbone organique (S, COT)": ("Total sulfur versus total organic carbon", "Soufre total selon le carbone organique total"),
    "Saturation en zircon (Zr, M)": ("Zr content versus M = (Na + K + 2Ca)/(Al × Si), with zircon saturation isotherms", "Teneur en Zr selon M = (Na + K + 2Ca)/(Al × Si), et isothermes de saturation en zircon"),
    "Saturation en apatite (P₂O₅, SiO₂)": ("P₂O₅ versus SiO₂, with apatite saturation isotherms", "P₂O₅ selon SiO₂, et isothermes de saturation en apatite"),
    "Pression et température (amphibole)": ("Pressure and temperature of crystallization of calcic amphiboles", "Pression et température de cristallisation des amphiboles calciques"),
    "Température (clinopyroxène)": ("Temperature of crystallization of clinopyroxenes", "Température de cristallisation des clinopyroxènes"),
    "Température (grenat et biotite)": ("Fe-Mg exchange between garnet and biotite, and its temperature", "Échange Fe-Mg entre grenat et biotite, et sa température"),
    "Pression et température (deux pyroxènes)": ("Pressure and temperature of crystallization of clinopyroxene and orthopyroxene", "Pression et température de cristallisation du clinopyroxène et de l'orthopyroxène"),
    "Pression et température (clinopyroxène et liquide)": ("Pressure and temperature of crystallization of clinopyroxenes and the liquids in equilibrium with them", "Pression et température de cristallisation des clinopyroxènes et des liquides en équilibre avec eux"),
    "Température (olivine et liquide)": ("Temperature of crystallization of olivines against their forsterite content", "Température de cristallisation des olivines selon leur teneur en forstérite"),
    "Température (plagioclase et liquide)": ("Temperature of crystallization of plagioclases against their anorthite content", "Température de cristallisation des plagioclases selon leur teneur en anorthite"),
    "Eau du magma (plagioclase et liquide)": ("Water content of the liquids in equilibrium with the plagioclases against their anorthite content", "Teneur en eau des liquides en équilibre avec les plagioclases selon leur teneur en anorthite"),
    "Équilibre du cristal et du liquide (Rhodes)": ("Mg# of the crystals versus Mg# of the liquid of their sample, with the band of Fe-Mg equilibrium", "Mg# des cristaux selon le Mg# du liquide de leur échantillon, et bande d'équilibre Fe-Mg"),
    "Fusion du manteau (Lee, Plank et Forsyth)": ("Pressure and temperature of the last equilibrium of the basalts with the mantle", "Pression et température du dernier équilibre des basaltes avec le manteau"),
    "Durée de diffusion (olivine)": ("Forsterite content across the zoned olivines, from their rim, with the diffusion model that fits each best and its duration (1σ)", "Teneur en forstérite à travers les olivines zonées, depuis leur bord, avec le modèle de diffusion le plus proche et sa durée (1σ)"),
    "Sr/Y vs Y": ("Sr/Y versus Y", "Sr/Y selon Y"),
    "(La/Yb)N vs Y": ("(La/Yb)ₙ versus Y", "(La/Yb)ₙ selon Y"),
    "Sr/Y vs (La/Yb)N": ("Sr/Y versus (La/Yb)ₙ", "Sr/Y selon (La/Yb)ₙ"),
    "Altération hydrothermale (AI, CCPI)": ("Alteration box plot: chlorite-carbonate-pyrite index (CCPI) versus alteration index (AI)", "Altération hydrothermale : indice chlorite-carbonate-pyrite (CCPI) selon l'indice d'altération (AI)"),
    "Fertilité du magma (zircon, Lu et al. 2016)": ("Trace element ratios of zircon and fertility of the magma", "Rapports d'éléments en traces des zircons et fertilité du magma"),
    "Oxybarométrie et température (zircon)": ("Oxygen fugacity and temperature recorded by zircon", "Fugacité d'oxygène et température enregistrées par les zircons"),
    "Roche ou gisement (apatite)": ("Discrimination of apatite from ore deposits, unmineralized rocks and carbonatites", "Discrimination des apatites de gisements, de roches stériles et de carbonatites"),
    "Type de gisement (apatite)": ("Discrimination of apatite by type of ore deposit", "Discrimination des apatites par type de gisement"),
    "Porphyre ou skarn (apatite)": ("Discrimination of apatite from porphyry and skarn deposits", "Discrimination des apatites de porphyres et de skarns"),
    "Halogènes F-Cl-OH (apatite)": ("F-Cl-OH occupancy of apatite", "Occupation du site F-Cl-OH des apatites"),
    "Nom des feldspaths (An-Ab-Or)": ("An-Ab-Or classification of feldspars", "Classification An-Ab-Or des feldspaths"),
    "Nom des pyroxènes (En-Fs-Wo)": ("En-Fs-Wo classification of pyroxenes", "Classification En-Fs-Wo des pyroxènes"),
    "Olivines (NiO, forstérite)": ("NiO content versus forsterite content of olivine", "Teneur en NiO selon la teneur en forstérite des olivines"),
    "Nom des spinelles (Cr-Al-Fe³⁺)": ("Cr-Al-Fe³⁺ classification of spinels", "Classification Cr-Al-Fe³⁺ des spinelles"),
    "Spinelles (Cr#, Mg#)": ("Cr# versus Mg# of spinels", "Cr# selon Mg# des spinelles"),
    "Grenats (pyrope, almandin, grossulaire)": ("Garnet compositions (pyrope, almandine + spessartine, grossular)", "Compositions des grenats (pyrope, almandin + spessartine, grossulaire)"),
    "Nom des amphiboles calciques (Si, Mg#)": ("Classification of calcic amphiboles, Mg/(Mg + Fe²⁺) versus Si", "Classification des amphiboles calciques, Mg/(Mg + Fe²⁺) selon Si"),
    "Micas noirs (phlogopite, annite)": ("Compositions of dark micas between phlogopite, annite, eastonite and siderophyllite", "Compositions des micas noirs entre phlogopite, annite, eastonite et sidérophyllite"),
    "Micas blancs (phengite, paragonite)": ("Compositions of white micas", "Compositions des micas blancs"),
    "Sulfures (Cu-Fe-S)": ("Cu-Fe-S diagram of sulfides (atomic %)", "Diagramme Cu-Fe-S des sulfures (% atomiques)"),
    "Altération météorique (A-CN-K, CIA)": ("A-CN-K diagram and chemical index of alteration (CIA)", "Diagramme A-CN-K et indice d'altération chimique (CIA)"),
    "Grès et argilites (Herron)": ("Classification of sandstones and shales, log(Fe₂O₃/K₂O) versus log(SiO₂/Al₂O₃)", "Classification des grès et argilites, log(Fe₂O₃/K₂O) selon log(SiO₂/Al₂O₃)"),
    "Grès (Pettijohn)": ("Classification of sandstones, log(Na₂O/K₂O) versus log(SiO₂/Al₂O₃)", "Classification des grès, log(Na₂O/K₂O) selon log(SiO₂/Al₂O₃)"),
    "Courbes granulométriques": ("Grain size distributions", "Courbes granulométriques"),
    "Granulométrie cumulée": ("Cumulative grain size distributions", "Courbes granulométriques cumulées"),
    "Taille et tri des grains (Folk et Ward)": ("Sorting versus mean grain size", "Tri selon la taille moyenne des grains"),
    "Texture des sédiments (Folk)": ("Texture of sediments", "Texture des sédiments"),
    "Carte des échantillons": ("Location of the samples", "Localisation des échantillons"),
    "Profil en profondeur": ("Profiles with depth", "Profils en profondeur"),
    "Log stratigraphique": ("Stratigraphic log", "Log stratigraphique"),
    "Texture des sols (USDA)": ("Texture of soils (sand, silt, clay)", "Texture des sols (sable, limon, argile)"),
    "Facteur d'enrichissement": ("Enrichment factors (EF)", "Facteurs d'enrichissement (EF)"),
    "Géoaccumulation (Igeo)": ("Geoaccumulation indices (Igeo)", "Indices de géoaccumulation (Igeo)"),
    "Contamination (CF, PLI)": ("Contamination factors (CF) and pollution load index (PLI)", "Facteurs de contamination (CF) et indice de charge polluante (PLI)"),
    "Seuils écologiques (TEC, PEC)": ("Contents compared with the threshold and probable effect concentrations (TEC, PEC)", "Teneurs comparées aux concentrations d'effet seuil et d'effet probable (TEC, PEC)"),
    "Piper": ("Piper diagram of waters", "Diagramme de Piper des eaux"),
    "Schoeller": ("Schoeller diagram of waters", "Diagramme de Schoeller des eaux"),
    "Gibbs": ("Gibbs diagrams of waters", "Diagrammes de Gibbs des eaux"),
    "Balance ionique": ("Sum of anions versus sum of cations", "Somme des anions selon la somme des cations"),
    "Eau potable (UE, OMS)": ("Contents of waters compared with the limits for drinking water", "Teneurs des eaux comparées aux limites pour l'eau potable"),
    "Boîtes à moustaches": ("Box plots of the contents", "Boîtes à moustaches des teneurs"),
    "Violons": ("Violin plots of the contents", "Diagrammes en violon des teneurs"),
    "Histogrammes": ("Histograms of the contents", "Histogrammes des teneurs"),
    "Matrice de corrélation": ("Correlation matrix (Pearson coefficients)", "Matrice de corrélation (coefficients de Pearson)"),
    "Matrice de nuages": ("Scatter plot matrix", "Matrice de nuages de points"),
    "Densité de points (2D)": ("Density of the analyses", "Densité des analyses"),
    "ACP (biplot)": ("Principal component analysis: scores of the analyses and loadings of the elements", "Analyse en composantes principales : analyses et poids des éléments"),
    "Dendrogramme": ("Hierarchical clustering of the analyses", "Classification hiérarchique des analyses"),
    "Signal du laser (temps)": ("Signal of the laser ablation analyses against time", "Signal des analyses par ablation laser selon le temps"),
    "Matériaux de référence": ("Measured versus recommended values of the reference materials", "Valeurs mesurées et recommandées des matériaux de référence"),
    "Dérive de la séance": ("Reference materials through the session: measured over recommended values", "Matériaux de référence au cours de la séance : valeur mesurée sur valeur recommandée"),
}

_YOUNGEST = {
    "yc2s": ("the weighted mean of the youngest cluster of three grains or more that overlap at 2σ", "la moyenne pondérée des trois grains ou plus les plus jeunes qui se recouvrent à 2σ"),
    "yc1s": ("the weighted mean of the youngest cluster of two grains or more that overlap at 1σ", "la moyenne pondérée des deux grains ou plus les plus jeunes qui se recouvrent à 1σ"),
    "ysg": ("the age of the youngest single grain", "l'âge du grain le plus jeune"),
    "mla": ("the maximum likelihood age of all the grains", "l'âge du maximum de vraisemblance de tous les grains"),
}
_FREE_AXES = ("Deux axes au choix", "Densité de points (2D)")
# their Fe3+ is that of Droop (1987)
_FORMULAS = ("Nom des pyroxènes (En-Fs-Wo)", "Nom des spinelles (Cr-Al-Fe³⁺)", "Spinelles (Cr#, Mg#)", "Grenats (pyrope, almandin, grossulaire)")
_COMPOSITIONS = {
    "Anomalie en Eu": "CI_McDonough1995", "Terres rares, chondrite (McDonough & Sun)": "CI_McDonough1995", "(La/Yb)N vs YbN": "CI_McDonough1995",
    "(La/Yb)N vs Y": "CI_McDonough1995", "Sr/Y vs (La/Yb)N": "CI_McDonough1995", "Terres rares, chondrite (Boynton)": "Chondrite_Boynton1984",
    "Spider, manteau primitif": "PM_Sun1989", "Spider, N-MORB": "NMORB_Sun1989",
}


def _number(value, french) -> str:
    said = f"{value:.6g}"
    return said.replace(".", ",") if french else said


def _share(value, french) -> str:
    return _number(value, french) + (" %" if french else "%")


def _count(n, one, many) -> str:
    return f"{n} {one if n == 1 else many}"


def _join(items, french) -> str:
    *first, last = items
    return f"{', '.join(first)} {'et' if french else 'and'} {last}" if first else last


def caption(name: str, facts: dict, language: str = "en") -> str:
    french = language == "fr"
    n, groups, means = facts.get("analyses"), facts.get("groups") or {}, facts.get("means")
    said = SHOWS[name][french]
    if name in _FREE_AXES and all(facts.get("axes") or ("",)):
        x, y = facts["axes"]
        axes = f"{y} selon {x}" if french else f"{y} versus {x}"
        said = axes if name == "Deux axes au choix" else said + (" : " if french else ": ") + axes
    if n:
        what = (("échantillon", "échantillons") if means else ("analyse", "analyses")) if french else (("sample", "samples") if means else ("analysis", "analyses"))
        said += f", {'pour' if french else 'for'} {_count(n, *what)}"
        if len(groups) > MANY_GROUPS:
            said += f" {'dans' if french else 'in'} {len(groups)} {'groupes' if french else 'groups'}"
        elif len(groups) > 1:
            said += (" : " if french else ": ") + ", ".join(f"{group} (n = {many})" for group, many in groups.items())
    said += "."
    if means:
        said += " Chaque échantillon est la moyenne de ses analyses." if french else " Each sample is the mean of its analyses."
    if facts.get("errors"):
        said += f" Barres d'erreur : {facts['errors']}σ." if french else f" Error bars: {facts['errors']}σ."
    if facts.get("published"):
        kind, many = facts["published"]
        named = {"volcanic": "volcaniques", "plutonic": "plutoniques", "sedimentary": "sédimentaires"}[kind] if french else kind
        said += (f" En gris, les contours qui contiennent 50, 75 et 90 % de roches {named} publiées (n = {many}), Gard et al. (2019)." if french
                 else f" Gray outlines hold 50, 75 and 90 % of published {named} rocks (n = {many}), Gard et al. (2019).")
    if facts.get("references"):
        said += (" Champs, courbes et constantes : " if french else " Fields, curves and constants: ") + ", ".join(facts["references"]) + "."
    return said


def _of_the_figure(name: str, s: dict, french: bool) -> list[str]:
    """What this figure calculates, and what was chosen for it."""
    def say(english, in_french):
        return in_french if french else english

    composition = s.get({"Terres rares, autre normalisation": "norm_ree", "Spider, autre normalisation": "norm_spider"}.get(name)) or _COMPOSITIONS.get(name)
    if composition:
        known = STANDARDS[composition]
        return [say(f"Concentrations were normalized to the composition of {known.reference} ({known.name}).",
                    f"Les concentrations sont normalisées à la composition de {known.reference} ({known.label}).")]
    if name == "Sr-Nd":
        if s.get("age_column"):
            return [say("Isotope ratios were recalculated at the age of each sample.", "Les rapports isotopiques sont recalculés à l'âge de chaque échantillon.")]
        if s.get("age") is not None:
            return [say(f"Isotope ratios were recalculated at {s['age']:g} Ma.", f"Les rapports isotopiques sont recalculés à {_number(s['age'], True)} Ma.")]
    if name.startswith("Isochrone"):
        x, y = (s.get("iso_re", 1.0), s.get("iso_os", 1.0)) if "Re-Os" in name else (s.get("iso_x", 1.0), s.get("iso_y", 0.003))
        return [say(f"Isochrons were fitted by weighted regression with errors on both axes; where the table gives no error, {_share(x, False)} was assumed on x and {_share(y, False)} on y (2σ). "
                    "Uncertainties of the ages are at 95% confidence, multiplied by the square root of the MSWD when the scatter exceeds the errors, and leave out that of the decay constant.",
                    f"Les isochrones sont ajustées par régression pondérée, avec des erreurs sur les deux axes ; quand le tableau n'en donne pas, {_share(x, True)} en x et {_share(y, True)} en y (2σ). "
                    "Les incertitudes des âges sont à 95 % de confiance, multipliées par la racine du MSWD quand la dispersion dépasse les erreurs, sans celle de la constante de désintégration.")]
    if name.startswith("Concordia"):
        return [say(f"Where the table gives no error, {_share(s.get('upb_68', 2.0), False)} was assumed on ²⁰⁶Pb/²³⁸U and {_share(s.get('upb_76', 1.0), False)} on ²⁰⁷Pb/²⁰⁶Pb (2σ). "
                    "Uncertainties of the ages are at 95% confidence and leave out those of the decay constants.",
                    f"Quand le tableau ne donne pas d'erreur, {_share(s.get('upb_68', 2.0), True)} pour ²⁰⁶Pb/²³⁸U et {_share(s.get('upb_76', 1.0), True)} pour ²⁰⁷Pb/²⁰⁶Pb (2σ). "
                    "Les incertitudes des âges sont à 95 % de confiance, sans celles des constantes de désintégration.")]
    if name in ("Spectre d'âges U-Pb (zircons détritiques)", "Âge moyen pondéré"):
        said = [say(f"The ²⁰⁷Pb/²⁰⁶Pb age was taken above {s.get('spec_cutoff', 1000):g} Ma, and the ²⁰⁶Pb/²³⁸U age below.",
                    f"L'âge est ²⁰⁷Pb/²⁰⁶Pb au-dessus de {s.get('spec_cutoff', 1000):g} Ma, ²⁰⁶Pb/²³⁸U en dessous.")]
        if s.get("spec_discordance") is not None:
            said.append(say(f"Grains discordant by more than {_share(s['spec_discordance'], False)} were left out.", f"Les grains discordants de plus de {_share(s['spec_discordance'], True)} sont écartés."))
        if name == "Âge moyen pondéré":
            said.append(say("Each age has the weight of the inverse square of its error; the uncertainty of the mean, at 95% confidence, is multiplied by the square root of the MSWD when the scatter exceeds the errors.",
                            "Chaque âge a pour poids l'inverse du carré de son erreur ; l'incertitude de la moyenne, à 95 % de confiance, est multipliée par la racine du MSWD quand la dispersion dépasse les erreurs."))
            if s.get("mean_reject", True):
                said.append(say("Outliers were rejected by the criterion of Chauvenet.", "Les âges aberrants sont écartés par le critère de Chauvenet."))
            return said
        if s.get("spec_curve", "kde") == "kde":
            width = s.get("spec_bandwidth")
            said.append(say("The curves are adaptive kernel density estimates" + (f" with a bandwidth of {_number(width, False)} Ma." if width else ", whose bandwidth was calculated from the ages."),
                            "Les courbes sont des estimations par noyau, de largeur adaptative" + (f" ({_number(width, True)} Ma)." if width else " calculée d'après les âges.")))
        elif s.get("spec_curve") == "pdp":
            said.append(say("The curves are probability density plots, where each age is spread by its error.", "Les courbes sont des densités de probabilité, où chaque âge est étalé par son erreur."))
        if s.get("spec_youngest") in _YOUNGEST:
            said.append(say("The maximum depositional age is " + _YOUNGEST[s["spec_youngest"]][0] + ".", "L'âge maximal de dépôt est " + _YOUNGEST[s["spec_youngest"]][1] + "."))
        return said
    if name in ("Facteur d'enrichissement", "Géoaccumulation (Igeo)", "Contamination (CF, PLI)"):
        background, element = s.get("background", "UCC_Rudnick2003"), s.get("reference")
        known = BACKGROUNDS.get(background)
        name_of, reference = (STANDARDS[background], STANDARDS[background].reference) if background in STANDARDS else (None, "")
        said = [say("The background is the deepest level of each core.", "Le fond géochimique est le niveau le plus profond de chaque carotte.") if background == DEEPEST or known is None
                else say(f"The background is the composition of {reference} ({name_of.name}).", f"Le fond géochimique est la composition de {reference} ({name_of.label}).")]
        if name == "Facteur d'enrichissement" and element:
            said.append(say(f"The reference element is {element}.", f"L'élément de référence est {element}."))
        return said
    if name == "Eau potable (UE, OMS)" and s.get("guideline") in GUIDELINES:
        known = GUIDELINES[s["guideline"]]
        return [say(f"The limits are those of {known.name}.", f"Les limites sont celles de {known.label}.")]
    if name == "ACP (biplot)":
        return [say("Concentrations were converted to centered log-ratios before the analysis.", "Les concentrations sont converties en log-ratios centrés avant l'analyse.") if s.get("clr") else
                say("Concentrations were standardized (zero mean, unit variance) before the analysis.", "Les concentrations sont centrées et réduites avant l'analyse."),
                say("Analyses with a missing value were left out.", "Les analyses à qui il manque une valeur sont écartées.")]
    if name == "Dendrogramme":
        return [say("Clustering used the method of Ward on standardized concentrations; analyses with a missing value were left out.",
                    "La classification suit la méthode de Ward, sur des concentrations centrées et réduites ; les analyses à qui il manque une valeur sont écartées.")]
    if name in ("Basaltes normatifs (Ne-Ol-Di-Hy-Q)", "Minéraux normatifs (CIPW)"):
        return [say(f"Norms are anhydrous; total iron was divided into Fe₂O₃ and FeO with the equation for {'plutonic' if s.get('norm_plutonic') else 'volcanic'} rocks of Le Maitre (1976).",
                    f"Les normes sont anhydres ; le fer total est réparti entre Fe₂O₃ et FeO par l'équation des roches {'plutoniques' if s.get('norm_plutonic') else 'volcaniques'} de Le Maitre (1976).")]
    if name == "Altération météorique (A-CN-K, CIA)":
        return [say("CaO* is the calcium of the silicates, corrected for apatite" + (" and, for carbonates, never above Na₂O in moles." if s.get("cia_carbonates") else "."),
                    "CaO* est le calcium des silicates, corrigé de l'apatite" + (" et, pour les carbonates, jamais au-dessus de Na₂O en moles." if s.get("cia_carbonates") else "."))]
    if name == "Saturation en zircon (Zr, M)":
        article = {"watson1983": "Watson & Harrison (1983)"}.get(s.get("zr_method"), "Boehnke et al. (2013)")
        return [say(f"Zircon saturation temperatures follow {article}.", f"Les températures de saturation en zircon suivent {article}.")]
    if name in ("Température (clinopyroxène)", "Température (grenat et biotite)"):
        return [say(f"Temperatures were calculated at {s.get('pt_pressure', 5):g} kbar.", f"Les températures sont calculées à {_number(s.get('pt_pressure', 5), True)} kbar."),
                *([say("Each garnet was paired with the mean biotite of its sample.", "Chaque grenat est associé à la biotite moyenne de son échantillon.")] if "biotite" in name else [])]
    if name == "Fusion du manteau (Lee, Plank et Forsyth)":
        return _mantle(s, say)
    if name in _ISOTOPES:
        return _isotopes(name, s, say)
    if name == "Durée de diffusion (olivine)":
        return _diffusion(s, say)
    if name in _CRYSTAL_LIQUID:
        return _crystal_liquid(name, s, say)
    if name in _FORMULAS:
        return [say("Fe³⁺ was calculated from the charge balance of the formulas.", "Fe³⁺ est calculé par l'équilibre des charges des formules.")]
    if name in ("Nom des amphiboles calciques (Si, Mg#)", "Pression et température (amphibole)"):
        return [say("Formulas are for 23 oxygens, with Fe³⁺ midway between its two limits.", "Les formules sont calculées pour 23 oxygènes, avec Fe³⁺ au milieu de ses deux limites.")]
    if name == "Carbonates (δ¹³C, δ¹⁸O)":
        return [say(f"δ¹⁸O values are given against {s.get('carbonate_scale', 'VPDB')}.", f"Les valeurs de δ¹⁸O sont données par rapport au {s.get('carbonate_scale', 'VPDB')}.")]
    return []


_ISOTOPES = ("Ar-Ar, spectre par paliers", "Ar-Ar, isochrone inverse", "Al-Mg, isochrone (chondres, CAI)", "Refroidissement (âges, fermeture)", "Profil d'âge dans un cristal",
             "Oxygène triple (δ¹⁷O, δ¹⁸O)", "Oxygène triple (Δ¹⁷O, Mg#)")


def _isotopes(name, s, say) -> list[str]:
    if name.startswith("Ar-Ar"):
        least = s.get("ar_least", 5)
        plateau = say(f"A plateau is {least} consecutive steps or more, with 50% of the ³⁹Ar or more, whose ages agree within their errors (95% confidence).",
                      f"Un plateau compte au moins {least} paliers consécutifs et 50 % du ³⁹Ar, avec des âges égaux aux erreurs près (95 % de confiance).")
        if "spectre" in name:
            return [plateau, say("Its age is the mean of the steps weighted by the inverse square of their errors.", "Son âge est la moyenne des paliers, pondérée par l'inverse du carré de leurs erreurs.")]
        which = say("Isochrons were fitted to all the steps.", "Les isochrones sont ajustées sur tous les paliers.") if s.get("ar_every") else \
            say("Isochrons were fitted to the steps of the plateau, or to all of them without a plateau.", "Les isochrones sont ajustées sur les paliers du plateau, ou sur tous s'il n'y en a pas.")
        return [which, *([] if s.get("ar_every") else [plateau]), say("The regression takes the errors on both axes and their correlation; J, the decay constant and the ratio of air are those that the ages of the table imply.",
                                                                     "La régression compte les erreurs des deux axes et leur corrélation ; J, la constante de désintégration et le rapport de l'air sont ceux que les âges du tableau supposent.")]
    if name.startswith("Al-Mg"):
        x, y = s.get("al_x", 2.0), s.get("al_y", 0.5)
        return [say(f"Isochrons were fitted by weighted regression with errors on both axes; where the table gives no error, {_share(x, False)} was assumed on ²⁷Al/²⁴Mg and {_number(y, False)}‰ on δ²⁶Mg* (2σ).",
                    f"Les isochrones sont ajustées par régression pondérée, avec des erreurs sur les deux axes ; quand le tableau n'en donne pas, {_share(x, True)} sur ²⁷Al/²⁴Mg et {_number(y, True)} ‰ sur δ²⁶Mg* (2σ)."),
                say("Times are relative to a canonical ²⁶Al/²⁷Al of 5.25 × 10⁻⁵, with a half-life of 0.705 Myr and an even distribution of ²⁶Al.",
                    "Les durées sont comptées depuis un ²⁶Al/²⁷Al canonique de 5,25 × 10⁻⁵, avec une demi-vie de 0,705 Ma et une répartition uniforme de ²⁶Al.")]
    if name.startswith("Refroidissement"):
        rate = s.get("cool_rate")
        return [say(f"Closure temperatures follow Dodson (1973), at a cooling rate of {rate:g} °C/Myr" if rate else "Closure temperatures follow Dodson (1973), at the cooling rate that the ages of each rock give",
                    f"Les températures de fermeture suivent Dodson (1973), pour un refroidissement de {_number(rate, True)} °C/Ma" if rate else "Les températures de fermeture suivent Dodson (1973), à la vitesse de refroidissement que donnent les âges de chaque roche")
                + say(f", for a diffusion radius of {s.get('cool_radius', 100):g} µm where the table gives none.", f", pour un rayon de diffusion de {_number(s.get('cool_radius', 100), True)} µm quand le tableau n'en donne pas.")]
    if name.startswith("Profil d'âge"):
        said = [say("Two models were fitted to each crystal by weighted least squares: diffusion from a rim kept at one age (error function), and a front with one age on each side.",
                    "Deux modèles sont ajustés à chaque cristal par moindres carrés pondérés : une diffusion depuis un bord maintenu à un âge (fonction d'erreur), et un front avec un âge de chaque côté.")]
        if s.get("ap_spot"):
            said.append(say(f"Both were averaged over analyses {s['ap_spot']:g} µm wide.", f"Les deux sont moyennés sur des analyses larges de {_number(s['ap_spot'], True)} µm."))
        if s.get("ap_system") and s.get("ap_t"):
            mineral, method = s["ap_system"].rsplit(" ", 1)
            said.append(say(f"Durations are for the diffusion of {'argon' if method == 'Ar-Ar' else 'lead'} in {mineral.lower() if mineral != 'K-feldspar' else 'K-feldspar'} at {s['ap_t']:g} °C.",
                            f"Les durées sont celles de la diffusion {'de l’argon' if method == 'Ar-Ar' else 'du plomb'} ({MINERALS_IN_FRENCH[mineral]}) à {_number(s['ap_t'], True)} °C."))
        return said
    return [say("Δ¹⁷O = δ¹⁷O − 0.52 δ¹⁸O.", "Δ¹⁷O = δ¹⁷O − 0,52 δ¹⁸O.")]


MINERALS_IN_FRENCH = {"Clinopyroxene": "clinopyroxène", "Orthopyroxene": "orthopyroxène", "Hornblende": "hornblende", "Muscovite": "muscovite", "Phlogopite": "phlogopite", "Biotite": "biotite",
                      "Sanidine": "sanidine", "Plagioclase": "plagioclase", "K-feldspar": "feldspath potassique", "Zircon": "zircon", "Monazite": "monazite", "Titanite": "titanite", "Rutile": "rutile",
                      "Apatite": "apatite"}


def _mantle(s, say) -> list[str]:
    fo, kd, water, ferric, least = s.get("mantle_fo", 90), s.get("mantle_kd"), s.get("mantle_water", 0), s.get("mantle_ferric", 15), s.get("mantle_mgo", 8.5)
    exchange = (f"of {kd:g}", f"de {_number(kd, True)}") if kd else ("of Tamura et al. (2000)", "de Tamura et al. (2000)")
    method = "Plank & Forsyth (2016)" if s.get("mantle_method") == "plank2016" else "Lee et al. (2009)"
    said = [say(f"Olivine in equilibrium was added to the basalts with at least {least:g} wt% MgO until it reached Fo {fo:g}, with a KD(Fe-Mg) {exchange[0]}.",
                f"De l'olivine en équilibre est ajoutée aux basaltes à au moins {_number(least, True)} % de MgO jusqu'à Fo {_number(fo, True)}, avec un KD(Fe-Mg) {exchange[1]}."),
            say(f"{ferric:g}% of the iron was taken as Fe³⁺, and the lavas {'with ' + format(water, 'g') + ' wt% H₂O' if water else 'as anhydrous'}.",
                f"{_number(ferric, True)} % du fer est compté en Fe³⁺, et les laves sont supposées {'à ' + _number(water, True) + ' % de H₂O' if water else 'anhydres'}."),
            say(f"Pressures and temperatures follow {method}.", f"Les pressions et les températures suivent {method}.")]
    if s.get("mantle_solidus", True):
        said.append(say("The dry solidus of peridotite is that of Hirschmann (2000), and the adiabats are those of a solid mantle (Katz et al. 2003).",
                        "Le solidus sec de la péridotite est celui de Hirschmann (2000), et les adiabates sont celles d'un manteau solide (Katz et al. 2003)."))
    return said


def _diffusion(s, say) -> list[str]:
    fmq, mpa, own = s.get("diff_fmq", 0), s.get("diff_p", 100), s.get("diff_crystals") or []
    signed = f"{fmq:+g}".replace("-", "−") if fmq else ""
    warm = say(f"{s.get('diff_t', 1200):g} °C", f"{_number(s.get('diff_t', 1200), True)} °C")
    if own:
        warm = say(f"{warm} unless a crystal has its own temperature", f"{warm} sauf pour les cristaux qui ont leur propre température")
    step = say("; the width of the added rim was given for some crystals", " ; la largeur du bord ajouté est donnée pour certains cristaux") if any(edge for *_, edge in own) else ""
    if not any(celsius for _, celsius, *_ in own):
        warm = warm.split(say(" unless", " sauf"))[0]
    start = {"edge": ("an even crystal whose rim changed", "un cristal homogène dont le bord a changé"), "step": ("a core with a new rim around it", "un cœur entouré d'un nouveau bord")}.get(
        s.get("diff_shape"), ("an even crystal whose rim changed or, when it is closer to the analyses (F test, 99%), a core with a new rim around it",
                              "un cristal homogène dont le bord a changé ou, s'il est plus proche des analyses (test F, 99 %), un cœur entouré d'un nouveau bord"))
    return [say(f"Durations are those that bring a one-dimensional model of Fe-Mg diffusion closest to each profile, starting from {start[0]}, with a rim of constant composition{step}.",
                f"Les durées sont celles qui rapprochent le plus un modèle de diffusion Fe-Mg à une dimension de chaque profil, en partant d'{start[1]}, avec un bord de composition constante{step}."),
            say(f"The diffusion coefficient is that of Dohmen & Chakraborty (2007), which varies with the composition along the profile, at {warm}, FMQ{signed} (Frost 1991) and {mpa:g} MPa; it is six times lower along a and b than along c.",
                f"Le coefficient de diffusion est celui de Dohmen & Chakraborty (2007), qui varie avec la composition le long du profil, à {warm}, FMQ{signed} (Frost 1991) et {_number(mpa, True)} MPa ; il est six fois plus faible selon a et b que selon c."),
            say(f"The 1σ interval adds the fit to the profile, ± {s.get('diff_sigma_t', 10):g} °C and ± {s.get('diff_sigma_fmq', 0.3):g} log unit of oxygen fugacity; that of the diffusion coefficient itself is not in it.",
                f"L'intervalle à 1σ ajoute l'ajustement au profil, ± {_number(s.get('diff_sigma_t', 10), True)} °C et ± {_number(s.get('diff_sigma_fmq', 0.3), True)} unité log de fugacité d'oxygène ; celle du coefficient de diffusion lui-même n'y est pas.")]


_CRYSTAL_LIQUID = ("Pression et température (clinopyroxène et liquide)", "Pression et température (deux pyroxènes)", "Température (olivine et liquide)",
                   "Température (plagioclase et liquide)", "Équilibre du cristal et du liquide (Rhodes)", "Eau du magma (plagioclase et liquide)")


def _crystal_liquid(name, s, say) -> list[str]:
    """The crystals, the liquids they were set against, and what was supposed of these."""
    clinopyroxene, two, olivine, plagioclase, rhodes, wet = _CRYSTAL_LIQUID
    known = s.get("pt_t")
    said = []
    if name == two:
        said.append(say("Each clinopyroxene was set against the orthopyroxenes{of}, and the mean was taken over those with a KD(Fe-Mg) of 1.09 ± 0.14 (Putirka 2008).",
                        "Chaque clinopyroxène est comparé aux orthopyroxènes{of}, et la moyenne porte sur ceux dont le KD(Fe-Mg) est de 1,09 ± 0,14 (Putirka 2008)."))
    elif name != rhodes:
        test = {clinopyroxene: ("a KD(Fe-Mg) within 0.08 of that expected at this temperature", "un KD(Fe-Mg) à moins de 0,08 de celui attendu à cette température"),
                olivine: ("a KD(Fe-Mg) of 0.30 ± 0.05", "un KD(Fe-Mg) de 0,30 ± 0,05"),
                plagioclase: ("a KD(Ab-An) of 0.10 ± 0.05 below 1050 °C and 0.27 ± 0.11 above", "un KD(Ab-An) de 0,10 ± 0,05 sous 1050 °C et 0,27 ± 0,11 au-dessus")}[plagioclase if name == wet else name]
        said.append(say(f"Each crystal was set against the glasses and rocks{{of}}, and the mean was taken over the liquids with {test[0]} (Putirka 2008).",
                        f"Chaque cristal est comparé aux verres et aux roches{{of}}, et la moyenne porte sur les liquides avec {test[1]} (Putirka 2008)."))
    every = s.get("pt_liquids") == "*"
    said = [t.replace("{of}", say(*((" of the table", " du tableau") if every else (" of its sample", " de son échantillon")))) for t in said]
    if name == clinopyroxene:
        chosen = s.get("pt_barometer") == "neave2017"
        said.append(say(f"Pressures follow {'Neave & Putirka (2017)' if chosen else 'equation 31 of Putirka (2008)'} and temperatures equation 33 of Putirka (2008), solved together.",
                        f"Les pressions suivent {'Neave & Putirka (2017)' if chosen else 'l’équation 31 de Putirka (2008)'} et les températures l'équation 33 de Putirka (2008), résolues ensemble."))
        if s.get("pt_strict"):
            said.append(say("The contents in Di-Hd, En-Fs (Mollo et al. 2013) and Ca-Ts (Putirka 1999) also had to be those expected, within 0.06, 0.05 and 0.03 (Neave et al. 2019).",
                            "Les teneurs en Di-Hd, En-Fs (Mollo et al. 2013) et Ca-Ts (Putirka 1999) doivent aussi être celles attendues, à 0,06, 0,05 et 0,03 près (Neave et al. 2019)."))
    if name == wet:
        error = ("0.4", "0,4") if known else ("1.3", "1,3")
        said.append(say(f"The water of the liquids follows Waters & Lange (2015), at {s.get('pt_pressure', 5):g} kbar and "
                        + (f"{known:g} °C" if known else "at the temperature of equation 24a of Putirka (2008), both solved together") + f" (± {error[0]} wt%).",
                        f"L'eau des liquides suit Waters & Lange (2015), à {_number(s.get('pt_pressure', 5), True)} kbar et "
                        + (f"{_number(known, True)} °C" if known else "à la température de l'équation 24a de Putirka (2008), résolues ensemble") + f" (± {error[1]} %)."))
    if name in (olivine, plagioclase):
        said.append(say(f"Temperatures were calculated at {s.get('pt_pressure', 5):g} kbar.", f"Les températures sont calculées à {_number(s.get('pt_pressure', 5), True)} kbar."))
    if name in (clinopyroxene, olivine, plagioclase):
        water = s.get("pt_water", 0)
        said.append(say(f"The liquids were taken {f'with {water:g} wt% H₂O' if water else 'as anhydrous'}.", f"Les liquides sont supposés {f'à {_number(water, True)} % de H₂O' if water else 'anhydres'}."))
    if name in (clinopyroxene, olivine, rhodes) and s.get("pt_ferric"):
        said.append(say(f"{s['pt_ferric']:g}% of the iron of the liquids was taken as Fe³⁺.", f"{_number(s['pt_ferric'], True)} % du fer des liquides est compté en Fe³⁺."))
    return said


def details(name: str, facts: dict, language: str = "en") -> str:
    """The part of method() that is of this figure alone."""
    return " ".join(_of_the_figure(name, facts.get("settings") or {}, language == "fr"))


def method(name: str | None, facts: dict, language: str = "en") -> str:
    """How the figure was made, from the table to what is drawn. name None: what holds for every figure of the table."""
    french, s = language == "fr", facts.get("settings") or {}

    def say(english, in_french):
        return in_french if french else english

    said = [say("Figures were drawn with geochem-autoplotter (2026).", "Les figures sont tracées avec geochem-autoplotter (2026).")]
    if rows := facts.get("rows"):
        said.append(say(f"The table holds {_count(rows, 'analysis', 'analyses')}.", f"Le tableau contient {_count(rows, 'analyse', 'analyses')}."))
    if laser := facts.get("laser"):
        if laser.get("internal") == "100":
            standard = say("without an internal standard, the oxides of each analysis summing to 100 wt%", "sans étalon interne, la somme des oxydes de chaque analyse valant 100 %")
        else:
            element, mass = (isotope(laser.get("internal") or "") or ("", ""))[:2]
            sign = str(mass).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + element
            content = f" ({_number(laser['content'], french)}{' %' if french else ' wt%'})" if laser.get("content") else ""
            standard = say(f"with {sign} as the internal standard{content}", f"avec {sign} comme étalon interne{content}")
        said.append(say(f"Concentrations were calculated from the signal of the laser ablation analyses, after subtraction of the gas blank, {standard}, and {laser.get('glass')} as the external standard.",
                        f"Les concentrations sont calculées à partir du signal des analyses par ablation laser, blanc de gaz soustrait, {standard}, et {laser.get('glass')} comme étalon externe."))
        if laser.get("drift", "line") != "mean":
            said.append(say("The drift of the sensitivity was followed through the session.", "La dérive de la sensibilité est suivie au cours de la séance."))
    if liquid := facts.get("solution"):
        water, common = liquid["kind"] == "water", not liquid["own"] and liquid["mass"] and liquid["volume"]
        blanks = f", after subtraction of the mean of {_count(liquid['blanks'], 'blank', 'blanks')}" if liquid["blanks"] else ""
        blancs = f", après soustraction de la moyenne de {_count(liquid['blanks'], 'blanc', 'blancs')}" if liquid["blanks"] else ""
        if water:
            said.append(say(f"Concentrations were calculated from those measured in the solutions{blanks}.", f"Les concentrations sont calculées à partir de celles mesurées dans les solutions{blancs}."))
        else:
            prepared = say(f" ({_number(liquid['mass'], False)} g of sample in {_number(liquid['volume'], False)} mL)", f" ({_number(liquid['mass'], True)} g d'échantillon dans {_number(liquid['volume'], True)} mL)") if common else say(
                ", with the mass and the volume of each sample", ", avec la masse et le volume de chaque échantillon")
            said.append(say(f"Concentrations in the rocks were calculated from those measured in the solutions{prepared}{blanks}.",
                            f"Les concentrations dans les roches sont calculées à partir de celles mesurées dans les solutions{prepared}{blancs}."))
        if liquid["dilution"] != 1:
            said.append(say(f"The solutions were diluted {_number(liquid['dilution'], False)} times before the measurement.", f"Les solutions ont été diluées {_number(liquid['dilution'], True)} fois avant la mesure."))
        elif liquid["file"]:
            said.append(say("The dilution of each solution was taken into account.", "La dilution de chaque solution est prise en compte."))
        if liquid["blanks"] >= 3:
            said.append(say("The detection limit is three standard deviations (3σ) of these blanks.", "La limite de détection vaut trois écarts-types (3σ) de ces blancs."))
    if n := facts.get("below"):
        said.append(say(f"{_count(n, 'value', 'values')} below the detection limit {'was' if n == 1 else 'were'} replaced by half of it.",
                        f"{_count(n, 'valeur', 'valeurs')} sous la limite de détection {'a été remplacée' if n == 1 else 'ont été remplacées'} par la moitié de cette limite."))
    if done := facts.get("recalibrated"):
        material, many, drift = done
        said.append(say(f"Concentrations were corrected with the recommended values of {material} ({_count(many, 'analysis', 'analyses')} in the table){', following the drift of the session' if drift else ''}.",
                        f"Les concentrations sont recalées sur les valeurs recommandées de {material} ({_count(many, 'analyse', 'analyses')} dans le tableau){', en suivant la dérive de la séance' if drift else ''}."))
    if n := facts.get("by_hand"):
        said.append(say(f"{_count(n, 'analysis was', 'analyses were')} removed by hand.", f"{_count(n, 'analyse a été retirée', 'analyses ont été retirées')} à la main."))
    if n := facts.get("materials"):
        said.append(say(f"{_count(n, 'analysis', 'analyses')} of reference materials {'is' if n == 1 else 'are'} not shown.",
                        f"{_count(n, 'analyse', 'analyses')} de matériaux de référence ne {'figure' if n == 1 else 'figurent'} pas."))
    rules = []
    if s.get("impossible"):
        rules.append(say("impossible values (negative, or above what a substance can hold)", "les valeurs impossibles (négatives, ou au-dessus de ce qu'une substance peut contenir)"))
    if s.get("totals"):
        low, high = (_number(s.get(k, d), french) for k, d in (("total_min", 95), ("total_max", 105)))
        rules.append(say(f"analyses whose oxides total outside {low}–{high} wt%", f"les analyses dont le total des oxydes sort de {low} à {high} %"))
    if s.get("outliers"):
        times, own = _number(s.get("threshold", 3.5), french), s.get("per_group")
        rules.append(say((f"values with a modified z-score above {times}, from the median absolute deviation" if s["outliers"] == "mad" else f"values more than {times} interquartile ranges beyond the quartiles")
                         + (" of their group" if own else ""),
                         (f"les valeurs dont le score z modifié dépasse {times}, d'après l'écart absolu médian" if s["outliers"] == "mad" else f"les valeurs à plus de {times} fois l'écart interquartile des quartiles")
                         + (" de leur groupe" if own else "")))
    if rules:
        gone_rows, cells = ((facts.get("cleaned") or {}).get(k, 0) for k in ("rows", "cells"))
        found = [_count(gone_rows, say("analysis", "analyse"), "analyses")] * bool(gone_rows) + [_count(cells, say("value", "valeur"), say("values", "valeurs"))] * bool(cells)
        said.append(say("The following were left out: " + _join(rules, False) + (f"; that is {_join(found, False)}." if found else "; there was none."),
                        "Sont écartées " + _join(rules, True) + (f", soit {_join(found, True)}." if found else " ; il n'y en avait pas.")))
    if facts.get("means"):
        said.append(say("Analyses of the same sample were averaged.", "Les analyses d'un même échantillon sont moyennées."))
    return " ".join(said + (_of_the_figure(name, s, french) if name else []))
