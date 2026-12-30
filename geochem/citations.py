"""
The articles to cite with each figure: where its fields, its equations or its constants come from.
"""
from __future__ import annotations

from typing import NamedTuple

from .diagrams.environment import BACKGROUNDS
from .diagrams.standards import STANDARDS
from .diagrams.thresholds import GUIDELINES


class Reference(NamedTuple):
    short: str        # "Pearce (2008)"
    full: str
    doi: str = ""     # or an address


def _r(short, full, doi=""):
    return Reference(short, full, doi)


REFERENCES = {
    "longerich1996": _r("Longerich et al. (1996)", "Longerich H.P., Jackson S.E., Günther D. (1996). Laser ablation inductively coupled plasma mass spectrometric transient signal data acquisition and analyte concentration calculation. Journal of Analytical Atomic Spectrometry 11, 899-904.", "10.1039/JA9961100899"),
    "liu2008": _r("Liu et al. (2008)", "Liu Y., Hu Z., Gao S., Günther D., Xu J., Gao C., Chen H. (2008). In situ analysis of major and trace elements of anhydrous minerals by LA-ICP-MS without applying an internal standard. Chemical Geology 257, 34-43.", "10.1016/j.chemgeo.2008.08.004"),
    "lebas1986": _r("Le Bas et al. (1986)", "Le Bas M.J., Le Maitre R.W., Streckeisen A., Zanettin B. (1986). A chemical classification of volcanic rocks based on the total alkali-silica diagram. Journal of Petrology 27, 745-750.", "10.1093/petrology/27.3.745"),
    "irvine1971": _r("Irvine & Baragar (1971)", "Irvine T.N., Baragar W.R.A. (1971). A guide to the chemical classification of the common volcanic rocks. Canadian Journal of Earth Sciences 8, 523-548.", "10.1139/e71-055"),
    "depaolo1981": _r("DePaolo (1981)", "DePaolo D.J. (1981). Trace element and isotopic effects of combined wallrock assimilation and fractional crystallization. Earth and Planetary Science Letters 53, 189-202.", "10.1016/0012-821X(81)90153-9"),
    "rickwood1989": _r("Rickwood (1989)", "Rickwood P.C. (1989). Boundary lines within petrologic diagrams which use oxides of major and minor elements. Lithos 22, 247-263."),
    "peccerillo1976": _r("Peccerillo & Taylor (1976)", "Peccerillo A., Taylor S.R. (1976). Geochemistry of Eocene calc-alkaline volcanic rocks from the Kastamonu area, northern Turkey. Contributions to Mineralogy and Petrology 58, 63-81.", "10.1007/BF00384745"),
    "winchester1977": _r("Winchester & Floyd (1977)", "Winchester J.A., Floyd P.A. (1977). Geochemical discrimination of different magma series and their differentiation products using immobile elements. Chemical Geology 20, 325-343.", "10.1016/0009-2541(77)90057-2"),
    "shand1943": _r("Shand (1943)", "Shand S.J. (1943). Eruptive Rocks, 2nd ed. Wiley, New York."),
    "frost2001": _r("Frost et al. (2001)", "Frost B.R., Barnes C.G., Collins W.J., Arculus R.J., Ellis D.J., Frost C.D. (2001). A geochemical classification for granitic rocks. Journal of Petrology 42, 2033-2048.", "10.1093/petrology/42.11.2033"),
    "frost2008": _r("Frost & Frost (2008)", "Frost B.R., Frost C.D. (2008). A geochemical classification for feldspathic igneous rocks. Journal of Petrology 49, 1955-1969.", "10.1093/petrology/egn054"),
    "miyashiro1974": _r("Miyashiro (1974)", "Miyashiro A. (1974). Volcanic rock series in island arcs and active continental margins. American Journal of Science 274, 321-355.", "10.2475/ajs.274.4.321"),
    "jensen1976": _r("Jensen (1976)", "Jensen L.S. (1976). A new cation plot for classifying subalkalic volcanic rocks. Ontario Division of Mines, Miscellaneous Paper 66, 22 p."),
    "yoder1962": _r("Yoder & Tilley (1962)", "Yoder H.S., Tilley C.E. (1962). Origin of basalt magmas: an experimental study of natural and synthetic rock systems. Journal of Petrology 3, 342-532.", "10.1093/petrology/3.3.342"),
    "lemaitre1976": _r("Le Maitre (1976)", "Le Maitre R.W. (1976). Some problems of the projection of chemical data into mineralogical classifications. Contributions to Mineralogy and Petrology 56, 181-189.", "10.1007/BF00399603"),
    "hart1984": _r("Hart (1984)", "Hart S.R. (1984). A large-scale isotope anomaly in the Southern Hemisphere mantle. Nature 309, 753-757.", "10.1038/309753a0"),
    "jacobsen1980": _r("Jacobsen & Wasserburg (1980)", "Jacobsen S.B., Wasserburg G.J. (1980). Sm-Nd isotopic evolution of chondrites. Earth and Planetary Science Letters 50, 139-155.", "10.1016/0012-821X(80)90125-9"),
    "villa2015": _r("Villa et al. (2015)", "Villa I.M., De Bièvre P., Holden N.E., Renne P.R. (2015). IUPAC-IUGS recommendation on the half life of 87Rb. Geochimica et Cosmochimica Acta 164, 382-385.", "10.1016/j.gca.2015.05.025"),
    "villa2020": _r("Villa et al. (2020)", "Villa I.M., Holden N.E., Possolo A., Ickert R.B., Hibbert D.B., Renne P.R. (2020). IUPAC-IUGS recommendation on the half-lives of 147Sm and 146Sm. Geochimica et Cosmochimica Acta 285, 70-77.", "10.1016/j.gca.2020.06.022"),
    "soderlund2004": _r("Söderlund et al. (2004)", "Söderlund U., Patchett P.J., Vervoort J.D., Isachsen C.E. (2004). The 176Lu decay constant determined by Lu-Hf and U-Pb isotope systematics of Precambrian mafic intrusions. Earth and Planetary Science Letters 219, 311-324.", "10.1016/S0012-821X(04)00012-3"),
    "bouvier2008": _r("Bouvier et al. (2008)", "Bouvier A., Vervoort J.D., Patchett P.J. (2008). The Lu-Hf and Sm-Nd isotopic composition of CHUR: constraints from unequilibrated chondrites and implications for the bulk composition of terrestrial planets. Earth and Planetary Science Letters 273, 48-57.", "10.1016/j.epsl.2008.06.010"),
    "smoliar1996": _r("Smoliar et al. (1996)", "Smoliar M.I., Walker R.J., Morgan J.W. (1996). Re-Os ages of group IIA, IIIA, IVA, and IVB iron meteorites. Science 271, 1099-1102."),
    "griffin2000": _r("Griffin et al. (2000)", "Griffin W.L., Pearson N.J., Belousova E., Jackson S.E., van Achterbergh E., O'Reilly S.Y., Shee S.R. (2000). The Hf isotope composition of cratonic mantle: LAM-MC-ICPMS analysis of zircon megacrysts in kimberlites. Geochimica et Cosmochimica Acta 64, 133-147.", "10.1016/S0016-7037(99)00343-9"),
    "griffin2002": _r("Griffin et al. (2002)", "Griffin W.L., Wang X., Jackson S.E., Pearson N.J., O'Reilly S.Y., Xu X., Zhou X. (2002). Zircon chemistry and magma mixing, SE China: in-situ analysis of Hf isotopes, Tonglu and Pingtan igneous complexes. Lithos 61, 237-269.", "10.1016/S0024-4937(02)00082-8"),
    "fitton1997": _r("Fitton et al. (1997)", "Fitton J.G., Saunders A.D., Norry M.J., Hardarson B.S., Taylor R.N. (1997). Thermal and chemical structure of the Iceland plume. Earth and Planetary Science Letters 153, 197-208.", "10.1016/S0012-821X(97)00170-2"),
    "pearce2008": _r("Pearce (2008)", "Pearce J.A. (2008). Geochemical fingerprinting of oceanic basalts with applications to ophiolite classification and the search for Archean oceanic crust. Lithos 100, 14-48.", "10.1016/j.lithos.2007.06.016"),
    "shervais1982": _r("Shervais (1982)", "Shervais J.W. (1982). Ti-V plots and the petrogenesis of modern and ophiolitic lavas. Earth and Planetary Science Letters 59, 101-118.", "10.1016/0012-821X(82)90120-0"),
    "pearce1984": _r("Pearce et al. (1984)", "Pearce J.A., Harris N.B.W., Tindle A.G. (1984). Trace element discrimination diagrams for the tectonic interpretation of granitic rocks. Journal of Petrology 25, 956-983.", "10.1093/petrology/25.4.956"),
    "wetherill1956": _r("Wetherill (1956)", "Wetherill G.W. (1956). Discordant uranium-lead ages, I. Transactions, American Geophysical Union 37, 320-326.", "10.1029/TR037i003p00320"),
    "tera1972": _r("Tera & Wasserburg (1972)", "Tera F., Wasserburg G.J. (1972). U-Th-Pb systematics in three Apollo 14 basalts and the problem of initial Pb in lunar rocks. Earth and Planetary Science Letters 14, 281-304.", "10.1016/0012-821X(72)90128-8"),
    "ludwig1998": _r("Ludwig (1998)", "Ludwig K.R. (1998). On the treatment of concordant uranium-lead ages. Geochimica et Cosmochimica Acta 62, 665-676.", "10.1016/S0016-7037(98)00059-3"),
    "jaffey1971": _r("Jaffey et al. (1971)", "Jaffey A.H., Flynn K.F., Glendenin L.E., Bentley W.C., Essling A.M. (1971). Precision measurement of half-lives and specific activities of 235U and 238U. Physical Review C 4, 1889-1906.", "10.1103/PhysRevC.4.1889"),
    "hiess2012": _r("Hiess et al. (2012)", "Hiess J., Condon D.J., McLean N., Noble S.R. (2012). 238U/235U systematics in terrestrial uranium-bearing minerals. Science 335, 1610-1614.", "10.1126/science.1215507"),
    "schaen2021": _r("Schaen et al. (2021)", "Schaen A.J. et al. (2021). Interpreting and reporting 40Ar/39Ar geochronologic data. Geological Society of America Bulletin 133, 461-487.", "10.1130/B35560.1"),
    "fleck1977": _r("Fleck et al. (1977)", "Fleck R.J., Sutter J.F., Elliot D.H. (1977). Interpretation of discordant 40Ar/39Ar age-spectra of Mesozoic tholeiites from Antarctica. Geochimica et Cosmochimica Acta 41, 15-32.", "10.1016/0016-7037(77)90184-3"),
    "lee2006": _r("Lee et al. (2006)", "Lee J.-Y., Marti K., Severinghaus J.P., Kawamura K., Yoo H.-S., Lee J.B., Kim J.S. (2006). A redetermination of the isotopic abundances of atmospheric Ar. Geochimica et Cosmochimica Acta 70, 4507-4512.", "10.1016/j.gca.2006.06.1563"),
    "dodson1973": _r("Dodson (1973)", "Dodson M.H. (1973). Closure temperature in cooling geochronological and petrological systems. Contributions to Mineralogy and Petrology 40, 259-274.", "10.1007/BF00373790"),
    "cherniak2001": _r("Cherniak & Watson (2001)", "Cherniak D.J., Watson E.B. (2001). Pb diffusion in zircon. Chemical Geology 172, 5-24.", "10.1016/S0009-2541(00)00233-3"),
    "cherniak2004": _r("Cherniak et al. (2004)", "Cherniak D.J., Watson E.B., Grove M., Harrison T.M. (2004). Pb diffusion in monazite: a combined RBS/SIMS study. Geochimica et Cosmochimica Acta 68, 829-840."),
    "cherniak1993": _r("Cherniak (1993)", "Cherniak D.J. (1993). Lead diffusion in titanite and preliminary results on the effects of radiation damage on Pb transport. Chemical Geology 110, 177-194.", "10.1016/0009-2541(93)90253-F"),
    "cherniak2000": _r("Cherniak (2000)", "Cherniak D.J. (2000). Pb diffusion in rutile. Contributions to Mineralogy and Petrology 139, 198-207."),
    "cherniak1991": _r("Cherniak et al. (1991)", "Cherniak D.J., Lanford W.A., Ryerson F.J. (1991). Lead diffusion in apatite and zircon using ion implantation and Rutherford Backscattering techniques. Geochimica et Cosmochimica Acta 55, 1663-1673."),
    "clayton1973": _r("Clayton et al. (1973)", "Clayton R.N., Grossman L., Mayeda T.K. (1973). A component of primitive nuclear composition in carbonaceous meteorites. Science 182, 485-488.", "10.1126/science.182.4111.485"),
    "clayton1991": _r("Clayton et al. (1991)", "Clayton R.N., Mayeda T.K., Goswami J.N., Olsen E.J. (1991). Oxygen isotope studies of ordinary chondrites. Geochimica et Cosmochimica Acta 55, 2317-2337.", "10.1016/0016-7037(91)90107-G"),
    "young1998": _r("Young & Russell (1998)", "Young E.D., Russell S.S. (1998). Oxygen reservoirs in the early solar nebula inferred from an Allende CAI. Science 282, 452-455.", "10.1126/science.282.5388.452"),
    "ushikubo2012": _r("Ushikubo et al. (2012)", "Ushikubo T., Kimura M., Kita N.T., Valley J.W. (2012). Primordial oxygen isotope reservoirs of the solar nebula recorded in chondrules in Acfer 094 carbonaceous chondrite. Geochimica et Cosmochimica Acta 90, 242-264.", "10.1016/j.gca.2012.05.010"),
    "larsen2011": _r("Larsen et al. (2011)", "Larsen K.K., Trinquier A., Paton C., Schiller M., Wielandt D., Ivanova M.A., Connelly J.N., Nordlund Å., Krot A.N., Bizzarro M. (2011). Evidence for magnesium isotope heterogeneity in the solar protoplanetary disk. The Astrophysical Journal Letters 735, L37.", "10.1088/2041-8205/735/2/L37"),
    "nishiizumi2004": _r("Nishiizumi (2004)", "Nishiizumi K. (2004). Preparation of 26Al AMS standards. Nuclear Instruments and Methods in Physics Research B 223-224, 388-392."),
    "davis2015": _r("Davis et al. (2015)", "Davis A.M., Richter F.M., Mendybaev R.A., Janney P.E., Wadhwa M., McKeegan K.D. (2015). Isotopic mass fractionation laws for magnesium and their effects on 26Al-26Mg systematics in solar system materials. Geochimica et Cosmochimica Acta 158, 245-261."),
    "york2004": _r("York et al. (2004)", "York D., Evensen N.M., López Martínez M., De Basabe Delgado J. (2004). Unified equations for the slope, intercept, and standard errors of the best straight line. American Journal of Physics 72, 367-375.", "10.1119/1.1632486"),
    "vermeesch2012": _r("Vermeesch (2012)", "Vermeesch P. (2012). On the visualisation of detrital age distributions. Chemical Geology 312-313, 190-194.", "10.1016/j.chemgeo.2012.04.021"),
    "botev2010": _r("Botev et al. (2010)", "Botev Z.I., Grotowski J.F., Kroese D.P. (2010). Kernel density estimation via diffusion. Annals of Statistics 38, 2916-2957.", "10.1214/10-AOS799"),
    "dickinson2009": _r("Dickinson & Gehrels (2009)", "Dickinson W.R., Gehrels G.E. (2009). Use of U-Pb ages of detrital zircons to infer maximum depositional ages of strata: a test against a Colorado Plateau Mesozoic database. Earth and Planetary Science Letters 288, 115-125.", "10.1016/j.epsl.2009.09.013"),
    "vermeesch2021": _r("Vermeesch (2021)", "Vermeesch P. (2021). Maximum depositional age estimation revisited. Geoscience Frontiers 12, 843-850.", "10.1016/j.gsf.2020.08.008"),
    "richards2007": _r("Richards & Kerrich (2007)", "Richards J.P., Kerrich R. (2007). Adakite-like rocks: their diverse origins and questionable role in metallogenesis. Economic Geology 102, 537-576.", "10.2113/gsecongeo.102.4.537"),
    "large2001": _r("Large et al. (2001)", "Large R.R., Gemmell J.B., Paulick H., Huston D.L. (2001). The alteration box plot: a simple approach to understanding the relationship between alteration mineralogy and lithogeochemistry associated with volcanic-hosted massive sulfide deposits. Economic Geology 96, 957-971.", "10.2113/96.5.957"),
    "lu2016": _r("Lu et al. (2016)", "Lu Y.-J., Loucks R.R., Fiorentini M., McCuaig T.C., Evans N.J., Yang Z.-M., Hou Z.-Q., Kirkland C.L., Parra-Avila L.A., Kobussen A. (2016). Zircon compositions as a pathfinder for porphyry Cu ± Mo ± Au deposits. Society of Economic Geologists Special Publication 19, 329-347."),
    "loucks2020": _r("Loucks et al. (2020)", "Loucks R.R., Fiorentini M.L., Henríquez G.J. (2020). New magmatic oxybarometer using trace elements in zircon. Journal of Petrology 61, egaa034.", "10.1093/petrology/egaa034"),
    "ferry2007": _r("Ferry & Watson (2007)", "Ferry J.M., Watson E.B. (2007). New thermodynamic models and revised calibrations for the Ti-in-zircon and Zr-in-rutile thermometers. Contributions to Mineralogy and Petrology 154, 429-437.", "10.1007/s00410-007-0201-0"),
    "mao2016": _r("Mao et al. (2016)", "Mao M., Rukhlov A.S., Rowins S.M., Spence J., Coogan L.A. (2016). Apatite trace element compositions: a robust new tool for mineral exploration. Economic Geology 111, 1187-1222.", "10.2113/econgeo.111.5.1187"),
    "morimoto1988": _r("Morimoto et al. (1988)", "Morimoto N. et al. (1988). Nomenclature of pyroxenes. Mineralogical Magazine 52, 535-550.", "10.1180/minmag.1988.052.367.15"),
    "droop1987": _r("Droop (1987)", "Droop G.T.R. (1987). A general equation for estimating Fe3+ concentrations in ferromagnesian silicates and oxides from microprobe analyses, using stoichiometric criteria. Mineralogical Magazine 51, 431-435.", "10.1180/minmag.1987.051.361.10"),
    "leake1997": _r("Leake et al. (1997)", "Leake B.E. et al. (1997). Nomenclature of amphiboles: report of the subcommittee on amphiboles of the International Mineralogical Association. Mineralogical Magazine 61, 295-321.", "10.1180/minmag.1997.061.405.13"),
    "nesbitt1982": _r("Nesbitt & Young (1982)", "Nesbitt H.W., Young G.M. (1982). Early Proterozoic climates and plate motions inferred from major element chemistry of lutites. Nature 299, 715-717.", "10.1038/299715a0"),
    "nesbitt1984": _r("Nesbitt & Young (1984)", "Nesbitt H.W., Young G.M. (1984). Prediction of some weathering trends of plutonic and volcanic rocks based on thermodynamic and kinetic considerations. Geochimica et Cosmochimica Acta 48, 1523-1534."),
    "herron1988": _r("Herron (1988)", "Herron M.M. (1988). Geochemical classification of terrigenous sands and shales from core or log data. Journal of Sedimentary Petrology 58, 820-829.", "10.1306/212F8E77-2B24-11D7-8648000102C1865D"),
    "pettijohn1973": _r("Pettijohn et al. (1973)", "Pettijohn F.J., Potter P.E., Siever R. (1973). Sand and Sandstone. Springer, New York."),
    "folkward1957": _r("Folk & Ward (1957)", "Folk R.L., Ward W.C. (1957). Brazos River bar: a study in the significance of grain size parameters. Journal of Sedimentary Petrology 27, 3-26.", "10.1306/74D70646-2B21-11D7-8648000102C1865D"),
    "folk1954": _r("Folk (1954)", "Folk R.L. (1954). The distinction between grain size and mineral composition in sedimentary-rock nomenclature. Journal of Geology 62, 344-359.", "10.1086/626171"),
    "usda2017": _r("USDA (2017)", "Soil Science Division Staff, USDA (2017). Soil Survey Manual. USDA Handbook 18. Government Printing Office, Washington, D.C."),
    "muller1979": _r("Müller (1979)", "Müller G. (1979). Schwermetalle in den Sedimenten des Rheins: Veränderungen seit 1971. Umschau 79, 778-783."),
    "hakanson1980": _r("Hakanson (1980)", "Hakanson L. (1980). An ecological risk index for aquatic pollution control: a sedimentological approach. Water Research 14, 975-1001.", "10.1016/0043-1354(80)90143-8"),
    "tomlinson1980": _r("Tomlinson et al. (1980)", "Tomlinson D.L., Wilson J.G., Harris C.R., Jeffrey D.W. (1980). Problems in the assessment of heavy-metal levels in estuaries and the formation of a pollution index. Helgoländer Meeresuntersuchungen 33, 566-575.", "10.1007/BF02414780"),
    "macdonald2000": _r("MacDonald et al. (2000)", "MacDonald D.D., Ingersoll C.G., Berger T.A. (2000). Development and evaluation of consensus-based sediment quality guidelines for freshwater ecosystems. Archives of Environmental Contamination and Toxicology 39, 20-31.", "10.1007/s002440010075"),
    "piper1944": _r("Piper (1944)", "Piper A.M. (1944). A graphic procedure in the geochemical interpretation of water-analyses. Transactions, American Geophysical Union 25, 914-928.", "10.1029/TR025i006p00914"),
    "gibbs1970": _r("Gibbs (1970)", "Gibbs R.J. (1970). Mechanisms controlling world water chemistry. Science 170, 1088-1090.", "10.1126/science.170.3962.1088"),
    "mcdonough1995": _r("McDonough & Sun (1995)", "McDonough W.F., Sun S.-s. (1995). The composition of the Earth. Chemical Geology 120, 223-253.", "10.1016/0009-2541(94)00140-4"),
    "sun1989": _r("Sun & McDonough (1989)", "Sun S.-s., McDonough W.F. (1989). Chemical and isotopic systematics of oceanic basalts: implications for mantle composition and processes. Geological Society, London, Special Publications 42, 313-345.", "10.1144/GSL.SP.1989.042.01.19"),
    "boynton1984": _r("Boynton (1984)", "Boynton W.V. (1984). Cosmochemistry of the rare earth elements: meteorite studies. In: Henderson P. (ed.), Rare Earth Element Geochemistry. Elsevier, Amsterdam, 63-114."),
    "boehnke2013": _r("Boehnke et al. (2013)", "Boehnke P., Watson E.B., Trail D., Harrison T.M., Schmitt A.K. (2013). Zircon saturation re-revisited. Chemical Geology 351, 324-334.", "10.1016/j.chemgeo.2013.05.028"),
    "watson1983": _r("Watson & Harrison (1983)", "Watson E.B., Harrison T.M. (1983). Zircon saturation revisited: temperature and composition effects in a variety of crustal magma types. Earth and Planetary Science Letters 64, 295-304.", "10.1016/0012-821X(83)90211-X"),
    "harrison1984": _r("Harrison & Watson (1984)", "Harrison T.M., Watson E.B. (1984). The behavior of apatite during crustal anatexis: equilibrium and kinetic considerations. Geochimica et Cosmochimica Acta 48, 1467-1477.", "10.1016/0016-7037(84)90403-4"),
    "mutch2016": _r("Mutch et al. (2016)", "Mutch E.J.F., Blundy J.D., Tattitch B.C., Cooper F.J., Brooker R.A. (2016). An experimental study of amphibole stability in low-pressure granitic magmas and a revised Al-in-hornblende geobarometer. Contributions to Mineralogy and Petrology 171, 85.", "10.1007/s00410-016-1298-9"),
    "putirka2016": _r("Putirka (2016)", "Putirka K. (2016). Amphibole thermometers and barometers for igneous systems and some implications for eruption mechanisms of felsic magmas at arc volcanoes. American Mineralogist 101, 841-858.", "10.2138/am-2016-5506"),
    "putirka2008": _r("Putirka (2008)", "Putirka K.D. (2008). Thermometers and barometers for volcanic systems. Reviews in Mineralogy and Geochemistry 69, 61-120."),
    "neave2017": _r("Neave & Putirka (2017)", "Neave D.A., Putirka K.D. (2017). A new clinopyroxene-liquid barometer, and implications for magma storage pressures under Icelandic rift zones. American Mineralogist 102, 777-794.", "10.2138/am-2017-5968"),
    "neave2019": _r("Neave et al. (2019)", "Neave D.A., Bali E., Guðfinnsson G.H., Halldórsson S.A., Kahl M., Schmidt A.-S., Holtz F. (2019). Clinopyroxene-liquid equilibria and geothermobarometry in natural and experimental tholeiites: the 2014-2015 Holuhraun eruption, Iceland. Journal of Petrology 60, 1653-1680.", "10.1093/petrology/egz042"),
    "mollo2013": _r("Mollo et al. (2013)", "Mollo S., Putirka K., Misiti V., Soligo M., Scarlato P. (2013). A new test for equilibrium based on clinopyroxene-melt pairs: clues on the solidification temperatures of Etnean alkaline melts at post-eruptive conditions. Chemical Geology 352, 92-100.", "10.1016/j.chemgeo.2013.05.026"),
    "wieser2023": _r("Wieser et al. (2023)", "Wieser P.E., Kent A.J.R., Till C.B. (2023). Barometers behaving badly II: a critical evaluation of Cpx-only and Cpx-Liq thermobarometry in variably-hydrous arc magmas. Journal of Petrology 64, egad050.", "10.1093/petrology/egad050"),
    "rhodes1979": _r("Rhodes et al. (1979)", "Rhodes J.M., Dungan M.A., Blanchard D.P., Long P.E. (1979). Magma mixing at mid-ocean ridges: evidence from basalts drilled near 22°N on the Mid-Atlantic Ridge. Tectonophysics 55, 35-61.", "10.1016/0040-1951(79)90334-2"),
    "lee2009": _r("Lee et al. (2009)", "Lee C.-T.A., Luffi P., Plank T., Dalton H., Leeman W.P. (2009). Constraints on the depths and temperatures of basaltic magma generation on Earth and other terrestrial planets using new thermobarometers for mafic magmas. Earth and Planetary Science Letters 279, 20-33.", "10.1016/j.epsl.2008.12.020"),
    "plank2016": _r("Plank & Forsyth (2016)", "Plank T., Forsyth D.W. (2016). Thermal structure and melting conditions in the mantle beneath the Basin and Range province from seismology and petrology. Geochemistry, Geophysics, Geosystems 17, 1312-1338.", "10.1002/2015GC006205"),
    "tamura2000": _r("Tamura et al. (2000)", "Tamura Y., Yuhara M., Ishii T. (2000). Primary arc basalts from Daisen volcano, Japan: equilibrium crystal fractionation versus disequilibrium fractionation during supercooling. Journal of Petrology 41, 431-448."),
    "hirschmann2000": _r("Hirschmann (2000)", "Hirschmann M.M. (2000). Mantle solidus: experimental constraints and the effects of peridotite composition. Geochemistry, Geophysics, Geosystems 1, 2000GC000070.", "10.1029/2000GC000070"),
    "waters2015": _r("Waters & Lange (2015)", "Waters L.E., Lange R.A. (2015). An updated calibration of the plagioclase-liquid hygrometer-thermometer applicable to basalts through rhyolites. American Mineralogist 100, 2172-2184.", "10.2138/am-2015-5232"),
    "dohmen2007": _r("Dohmen & Chakraborty (2007)", "Dohmen R., Chakraborty S. (2007). Fe-Mg diffusion in olivine II: point defect chemistry, change of diffusion mechanisms and a model for calculation of diffusion coefficients in natural olivine. Physics and Chemistry of Minerals 34, 409-430, with its correction, 597-598, https://doi.org/10.1007/s00269-007-0185-3.", "10.1007/s00269-007-0158-6"),
    "costa2004": _r("Costa & Chakraborty (2004)", "Costa F., Chakraborty S. (2004). Decadal time gaps between mafic intrusion and silicic eruption obtained from chemical zoning patterns in olivine. Earth and Planetary Science Letters 227, 517-530.", "10.1016/j.epsl.2004.08.011"),
    "frost1991": _r("Frost (1991)", "Frost B.R. (1991). Introduction to oxygen fugacity and its petrologic importance. Reviews in Mineralogy 25, 1-9.", "10.1515/9781501508684"),
    "katz2003": _r("Katz et al. (2003)", "Katz R.F., Spiegelman M., Langmuir C.H. (2003). A new parameterization of hydrous mantle melting. Geochemistry, Geophysics, Geosystems 4, 1073.", "10.1029/2002GC000433"),
    "ferry1978": _r("Ferry & Spear (1978)", "Ferry J.M., Spear F.S. (1978). Experimental calibration of the partitioning of Fe and Mg between biotite and garnet. Contributions to Mineralogy and Petrology 66, 113-117.", "10.1007/BF00372150"),
    "craig1961": _r("Craig (1961)", "Craig H. (1961). Isotopic variations in meteoric waters. Science 133, 1702-1703.", "10.1126/science.133.3465.1702"),
    "john2010": _r("John et al. (2010)", "John D.A., Ayuso R.A., Barton M.D., et al. (2010). Porphyry copper deposit model. U.S. Geological Survey Scientific Investigations Report 2010-5070-B."),
    "taylor1967": _r("Taylor et al. (1967)", "Taylor H.P., Frechen J., Degens E.T. (1967). Oxygen and carbon isotope studies of carbonatites from the Laacher See District, West Germany and the Alnö District, Sweden. Geochimica et Cosmochimica Acta 31, 407-430."),
    "brand2014": _r("Brand et al. (2014)", "Brand W.A., Coplen T.B., Vogl J., Rosner M., Prohaska T. (2014). Assessment of international reference materials for isotope-ratio analysis (IUPAC Technical Report). Pure and Applied Chemistry 86, 425-467.", "10.1515/pac-2013-1023"),
    "sakai1984": _r("Sakai et al. (1984)", "Sakai H., Des Marais D.J., Ueda A., Moore J.G. (1984). Concentrations and isotope ratios of carbon, nitrogen and sulfur in ocean-floor basalts. Geochimica et Cosmochimica Acta 48, 2433-2441.", "10.1016/0016-7037(84)90295-3"),
    "rees1978": _r("Rees et al. (1978)", "Rees C.E., Jenkins W.J., Monster J. (1978). The sulphur isotopic composition of ocean water sulphate. Geochimica et Cosmochimica Acta 42, 377-381.", "10.1016/0016-7037(78)90268-5"),
    "blum2007": _r("Blum & Bergquist (2007)", "Blum J.D., Bergquist B.A. (2007). Reporting of variations in the natural isotopic composition of mercury. Analytical and Bioanalytical Chemistry 388, 353-359.", "10.1007/s00216-007-1236-9"),
    "bergquist2007": _r("Bergquist & Blum (2007)", "Bergquist B.A., Blum J.D. (2007). Mass-dependent and -independent fractionation of Hg isotopes by photoreduction in aquatic systems. Science 318, 417-420.", "10.1126/science.1148050"),
    "peters1994": _r("Peters & Cassa (1994)", "Peters K.E., Cassa M.R. (1994). Applied source rock geochemistry. In: Magoon L.B., Dow W.G. (eds.), The petroleum system: from source to trap. AAPG Memoir 60, 93-120."),
    "meyers1994": _r("Meyers (1994)", "Meyers P.A. (1994). Preservation of elemental and isotopic source identification of sedimentary organic matter. Chemical Geology 114, 289-302.", "10.1016/0009-2541(94)90059-0"),
    "lamb2006": _r("Lamb et al. (2006)", "Lamb A.L., Wilson G.P., Leng M.J. (2006). A review of coastal palaeoclimate and relative sea-level reconstructions using δ13C and C/N ratios in organic material. Earth-Science Reviews 75, 29-57.", "10.1016/j.earscirev.2005.10.003"),
    "berner1983": _r("Berner & Raiswell (1983)", "Berner R.A., Raiswell R. (1983). Burial of organic carbon and pyrite sulfur in sediments over Phanerozoic time: a new theory. Geochimica et Cosmochimica Acta 47, 855-862.", "10.1016/0016-7037(83)90151-5"),
    "cohen2025": _r("Cohen et al. (2025)", "Cohen K.M., Harper D.A.T., Gibbard P.L., Car N. (2025). The ICS international chronostratigraphic chart this decade. Episodes 48, 105-115.", "10.18814/epiiugs/2025/025001"),
    "aitchison2002": _r("Aitchison & Greenacre (2002)", "Aitchison J., Greenacre M. (2002). Biplots of compositional data. Journal of the Royal Statistical Society, Series C 51, 375-392.", "10.1111/1467-9876.00275"),
}

PUBLISHED = _r("Gard et al. (2019)", "Gard M., Hasterok D., Halpin J.A. (2019). Global whole-rock geochemical database compilation. Earth System Science Data 11, 1553-1566.", "10.5194/essd-11-1553-2019")
TOOL = _r("geochem-autoplotter (2026)", "geochem-autoplotter (2026). Automatic geochemical diagrams from any spreadsheet. Zenodo.", "10.5281/zenodo.25570552")

_U_PB = ("ludwig1998", "york2004", "jaffey1971", "hiess2012")
_CHONDRITE, _BOYNTON, _SUN = "CI_McDonough1995", "Chondrite_Boynton1984", "PM_Sun1989"

# name of the figure: keys of REFERENCES. A composition of STANDARDS comes from _COMPOSITIONS below.
CITED = {
    "TAS": ("lebas1986", "irvine1971", "rickwood1989"),
    "K₂O vs SiO₂": ("peccerillo1976", "rickwood1989"),
    "Zr/TiO₂ vs Nb/Y": ("winchester1977",),
    "AFM": ("irvine1971", "rickwood1989"),
    "Indice de Shand": ("shand1943",),
    "MALI (Frost 2001)": ("frost2001",),
    "Tholéiitique ou calco-alcalin (Miyashiro)": ("miyashiro1974",),
    "Ferreux ou magnésien (Frost)": ("frost2008",),
    "Volcanites, cations (Jensen)": ("jensen1976", "rickwood1989"),
    "Basaltes normatifs (Ne-Ol-Di-Hy-Q)": ("yoder1962", "lemaitre1976"),
    "Minéraux normatifs (CIPW)": ("lemaitre1976",),
    "Anomalie en Eu": (),
    "Terres rares, chondrite (McDonough & Sun)": (),
    "Terres rares, chondrite (Boynton)": (),
    "Terres rares, autre normalisation": (),
    "Spider, manteau primitif": (),
    "Spider, N-MORB": (),
    "Spider, autre normalisation": (),
    "Sr-Nd": ("jacobsen1980",),
    "Pb-Pb": ("hart1984",),
    "Manteau ou croûte recyclée (εHf, âge)": ("soderlund2004", "bouvier2008", "griffin2000", "griffin2002"),
    "Nb/Y vs Zr/Y": ("fitton1997",),
    "(La/Yb)N vs YbN": (),
    "Th/Yb vs Nb/Yb (Pearce)": ("pearce2008",),
    "Contexte des basaltes (Ti, V)": ("shervais1982",),
    "Contexte des granites (Rb, Y + Nb)": ("pearce1984",),
    "Contexte des granites (Nb, Y)": ("pearce1984",),
    "Contexte des granites (Rb, Yb + Ta)": ("pearce1984",),
    "Contexte des granites (Ta, Yb)": ("pearce1984",),
    "Concordia U-Pb (Wetherill)": ("wetherill1956", *_U_PB),
    "Concordia U-Pb (Tera-Wasserburg)": ("tera1972", *_U_PB),
    "Spectre d'âges U-Pb (zircons détritiques)": ("vermeesch2012", "botev2010", "dickinson2009", "vermeesch2021"),
    "Isochrone Rb-Sr": ("york2004", "villa2015"),
    "Isochrone Sm-Nd": ("york2004", "villa2020", "jacobsen1980"),
    "Isochrone Lu-Hf": ("york2004", "soderlund2004", "bouvier2008"),
    "Eaux (δ¹⁸O, δD)": ("craig1961", "john2010"),
    "Carbonates (δ¹³C, δ¹⁸O)": ("taylor1967", "brand2014"),
    "Soufre (δ³⁴S)": ("sakai1984", "rees1978"),
    "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)": ("blum2007", "bergquist2007"),
    "Potentiel pétrolier (S2, COT)": ("peters1994",),
    "Type et maturité de la matière organique (HI, Tmax)": ("peters1994",),
    "Type de matière organique (HI, OI)": ("peters1994",),
    "Source de la matière organique (C/N, δ¹³C)": ("meyers1994", "lamb2006"),
    "Soufre et carbone organique (S, COT)": ("berner1983",),
    "Saturation en zircon (Zr, M)": ("boehnke2013", "watson1983"),
    "Saturation en apatite (P₂O₅, SiO₂)": ("harrison1984",),
    "Pression et température (amphibole)": ("mutch2016", "putirka2016", "leake1997"),
    "Température (clinopyroxène)": ("putirka2008",),
    "Température (grenat et biotite)": ("ferry1978",),
    "Pression et température (clinopyroxène et liquide)": ("putirka2008", "wieser2023"),
    "Pression et température (deux pyroxènes)": ("putirka2008",),
    "Température (olivine et liquide)": ("putirka2008",),
    "Température (plagioclase et liquide)": ("putirka2008",),
    "Eau du magma (plagioclase et liquide)": ("waters2015", "putirka2008"),
    "Équilibre du cristal et du liquide (Rhodes)": ("rhodes1979", "putirka2008"),
    "Fusion du manteau (Lee, Plank et Forsyth)": (),
    "Durée de diffusion (olivine)": ("dohmen2007", "costa2004", "frost1991"),
    "Isochrone Re-Os": ("york2004", "smoliar1996"),
    "Isochrone Re-Os (molybdénite)": ("york2004", "smoliar1996"),
    "Ar-Ar, spectre par paliers": ("fleck1977", "schaen2021"),
    "Ar-Ar, isochrone inverse": ("york2004", "schaen2021", "lee2006"),
    "Al-Mg, isochrone (chondres, CAI)": ("york2004", "larsen2011", "nishiizumi2004", "davis2015"),
    "Refroidissement (âges, fermeture)": ("dodson1973", "schaen2021", "cherniak1991", "cherniak1993", "cherniak2000", "cherniak2001", "cherniak2004"),
    "Profil d'âge dans un cristal": (),
    "Oxygène triple (δ¹⁷O, δ¹⁸O)": ("clayton1973", "young1998", "ushikubo2012"),
    "Oxygène triple (Δ¹⁷O, Mg#)": ("clayton1991",),
    "Hydrogène et eau (δD, H₂O)": (),
    "Sr/Y vs Y": ("richards2007",),
    "(La/Yb)N vs Y": ("richards2007",),
    "Sr/Y vs (La/Yb)N": ("richards2007",),
    "Altération hydrothermale (AI, CCPI)": ("large2001",),
    "Fertilité du magma (zircon, Lu et al. 2016)": ("lu2016",),
    "Oxybarométrie et température (zircon)": ("loucks2020", "ferry2007"),
    "Roche ou gisement (apatite)": ("mao2016",),
    "Type de gisement (apatite)": ("mao2016",),
    "Porphyre ou skarn (apatite)": ("mao2016",),
    "Nom des pyroxènes (En-Fs-Wo)": ("morimoto1988", "droop1987"),
    "Nom des spinelles (Cr-Al-Fe³⁺)": ("droop1987",),
    "Spinelles (Cr#, Mg#)": ("droop1987",),
    "Nom des amphiboles calciques (Si, Mg#)": ("leake1997",),
    "Altération météorique (A-CN-K, CIA)": ("nesbitt1982", "nesbitt1984"),
    "Grenats (pyrope, almandin, grossulaire)": ("droop1987",),
    "Grès et argilites (Herron)": ("herron1988",),
    "Grès (Pettijohn)": ("pettijohn1973",),
    "Taille et tri des grains (Folk et Ward)": ("folkward1957",),
    "Texture des sédiments (Folk)": ("folk1954",),
    "Texture des sols (USDA)": ("usda2017",),
    "Facteur d'enrichissement": (),
    "Géoaccumulation (Igeo)": ("muller1979",),
    "Contamination (CF, PLI)": ("hakanson1980", "tomlinson1980"),
    "Seuils écologiques (TEC, PEC)": ("macdonald2000",),
    "Piper": ("piper1944",),
    "Gibbs": ("gibbs1970",),
    "Eau potable (UE, OMS)": (),
    "ACP (biplot)": ("aitchison2002",),
}
_COMPOSITIONS = {
    "Anomalie en Eu": _CHONDRITE, "Terres rares, chondrite (McDonough & Sun)": _CHONDRITE, "(La/Yb)N vs YbN": _CHONDRITE,
    "(La/Yb)N vs Y": _CHONDRITE, "Sr/Y vs (La/Yb)N": _CHONDRITE, "Terres rares, chondrite (Boynton)": _BOYNTON,
    "Spider, manteau primitif": _SUN, "Spider, N-MORB": "NMORB_Sun1989",
}
# the choice that names the composition
_CHOSEN = {"Terres rares, autre normalisation": "norm_ree", "Spider, autre normalisation": "norm_spider"}
_ON_A_BACKGROUND = ("Facteur d'enrichissement", "Géoaccumulation (Igeo)", "Contamination (CF, PLI)")


_LEAD = {"Zircon U-Pb": ["cherniak2001"], "Monazite U-Pb": ["cherniak2004"], "Titanite U-Pb": ["cherniak1993"], "Rutile U-Pb": ["cherniak2000"], "Apatite U-Pb": ["cherniak1991"]}

# nothing but the data on them, or a construction that belongs to nobody
NO_ARTICLE = {
    "Deux axes au choix", "Triangle au choix", "Harker (oxydes vs SiO₂)", "Cr vs Ni", "La/Yb vs Nb/Yb", "Zr vs Nb",
    "Âge moyen pondéré", "Halogènes F-Cl-OH (apatite)", "Nom des feldspaths (An-Ab-Or)", "Olivines (NiO, forstérite)",
    "Micas noirs (phlogopite, annite)", "Micas blancs (phengite, paragonite)", "Sulfures (Cu-Fe-S)",
    "Courbes granulométriques", "Granulométrie cumulée", "Carte des échantillons", "Profil en profondeur",
    "Log stratigraphique", "Schoeller", "Balance ionique", "Boîtes à moustaches", "Violons", "Histogrammes",
    "Matrice de corrélation", "Matrice de nuages", "Densité de points (2D)", "Dendrogramme", "Signal du laser (temps)",
    "Matériaux de référence", "Dérive de la séance",
}


def _of(published) -> Reference:
    """The reference of a composition: the full one when it is above, or its authors and where to find it."""
    short = published.reference if hasattr(published, "reference") else published.label.split(", ", 1)[1]
    known = next((r for r in REFERENCES.values() if r.short == short), None)
    if known:
        return known
    link = published.source.startswith("10.")
    return Reference(short, f"{short}." if link else f"{short}. {published.source}.", published.source if link else "")


def of_laser(reduction: dict) -> list[Reference]:
    """What to cite for concentrations calculated from the raw signal of a laser."""
    return [REFERENCES[key] for key in ["longerich1996", *["liu2008"] * (reduction.get("internal") == "100")]]


def cited(name: str, settings: dict | None = None) -> list[Reference]:
    """What to cite with this figure, given what was chosen for it."""
    s = settings or {}
    keys = list(CITED.get(name, ()))
    if name == "Sr-Nd" and (s.get("age") is not None or s.get("age_column")):       # brought back to an age
        keys += ["villa2015", "villa2020"]
    if name == "Spectre d'âges U-Pb (zircons détritiques)":
        keys = [k for k, used in (("vermeesch2012", s.get("spec_curve", "kde") == "kde"), ("botev2010", s.get("spec_curve", "kde") == "kde" and not s.get("spec_bandwidth")),
                                  ("dickinson2009", s.get("spec_youngest", "yc2s") not in (None, "mla")), ("vermeesch2021", s.get("spec_youngest") == "mla")) if used]
    if name == "Deux axes au choix" and s.get("xy_model") == "afc":
        keys.append("depaolo1981")
    if name == "Pression et température (clinopyroxène et liquide)":
        keys += ["neave2017"] * (s.get("pt_barometer") == "neave2017") + ["mollo2013", "neave2019"] * bool(s.get("pt_strict"))
    if name == "Fusion du manteau (Lee, Plank et Forsyth)":
        keys += ["plank2016" if s.get("mantle_method") == "plank2016" else "lee2009"] + ["tamura2000"] * (not s.get("mantle_kd")) + ["hirschmann2000", "katz2003"] * bool(s.get("mantle_solidus", True))
    if name == "Profil d'âge dans un cristal" and s.get("ap_system") and s.get("ap_t"):         # the time that diffusion took
        keys += _LEAD.get(s["ap_system"], ["schaen2021"])
    if name == "Log stratigraphique" and str(s.get("ages", "")).strip():
        keys.append("cohen2025")
    found = [REFERENCES[key] for key in keys]
    if composition := s.get(_CHOSEN[name]) if name in _CHOSEN else _COMPOSITIONS.get(name):
        found.append(_of(STANDARDS[composition]))
    if name in _ON_A_BACKGROUND and (chosen := BACKGROUNDS.get(s.get("background"))):
        found.append(_of(chosen))
    if name == "Eau potable (UE, OMS)" and (text := GUIDELINES.get(s.get("guideline"))):
        found.append(Reference(text.name, f"{text.label}.", text.source))
    return list(dict.fromkeys(found))


def written(references) -> str:
    """One per line, in alphabetical order, as in the list at the end of an article."""
    def where(r):
        return "" if not r.doi else f" {r.doi}" if "://" in r.doi else f" https://doi.org/{r.doi}"
    return "\n".join(sorted({r.full + where(r) for r in references}, key=str.casefold))
