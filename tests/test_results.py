"""Tables with one result per line, as databases of waters and laboratories give them. The values are invented."""
import pandas as pd
import pytest

import geochem


def load(tmp_path, text, name="results.csv"):
    (tmp_path / name).write_text(text, encoding="utf-8")
    return geochem.load(tmp_path / name)


WQP = ["OrganizationIdentifier,ActivityIdentifier,ActivityTypeCode,ActivityStartDate,MonitoringLocationIdentifier,MonitoringLocationName,ResultDetectionConditionText,CharacteristicName,"
       "ResultSampleFractionText,ResultMeasureValue,ResultMeasure/MeasureUnitCode,MethodSpecificationName,DetectionQuantitationLimitMeasure/MeasureValue,DetectionQuantitationLimitMeasure/MeasureUnitCode"]


def wqp(rows):
    lines = list(WQP)
    for k, (date, site, name, part, value, unit, *more) in enumerate(rows):
        basis, limit, kind = (*more, "", "", "")[:3]
        lines.append(f"USGS-X,act-{date}-{site},{kind or 'Sample-Routine'},{date},USGS-{site},Creek {site},{'Not Detected' if limit else ''},\"{name}\",{part},{value},{unit},{basis},{limit},{unit if limit else ''}")
    return "\n".join(lines) + "\n"


def samples(date, site, shift=0.0):
    return [(date, site, "Calcium", "Dissolved", 40 + shift, "mg/l"), (date, site, "Magnesium", "Dissolved", 10 + shift, "mg/l"), (date, site, "Sodium", "Dissolved", 20 + shift, "mg/l"),
            (date, site, "Potassium", "Dissolved", 2 + shift, "mg/l"), (date, site, "Chloride", "Dissolved", 15 + shift, "mg/l"), (date, site, "Sulfate", "Dissolved", 30 + shift, "mg/l"),
            (date, site, "Bicarbonate", "Dissolved", 150 + shift, "mg/l"), (date, site, "pH", "Total", 7.5, "std units"), (date, site, "Nitrate", "Dissolved", 2, "mg/l as N"),
            (date, site, "Iron", "Dissolved", 50, "ug/l"), (date, site, "Iron", "Total", 400, "ug/l"), (date, site, "Arsenic", "Dissolved", "", "ug/l", "", 1)]


def test_the_water_quality_portal(tmp_path):
    ds = load(tmp_path, wqp(samples("2020-01-05", 1) + samples("2020-06-05", 1, 1) + samples("2020-01-05", 2, 2)))
    df = ds.canonical_df()
    assert list(df["Sample"]) == ["Creek 1", "Creek 1", "Creek 2"]
    assert list(df["Ca"]) == [40, 41, 42] and list(df["HCO3"]) == [150, 151, 152] and list(df["pH"]) == [7.5] * 3
    assert list(df["NO3"]) == pytest.approx([8.85] * 3, abs=.02)                 # given as nitrogen
    assert list(df["Fe"]) == pytest.approx([.05] * 3)                           # dissolved, and not the total
    assert list(ds.df["Iron, Total (µg/L)"]) == [400] * 3
    assert list(df["As"]) == pytest.approx([.0005] * 3)                         # half of the limit, 1 µg/L
    assert list(ds.df["ActivityStartDate"]) == ["2020-01-05", "2020-06-05", "2020-01-05"]
    assert any("Un résultat par ligne" in note for note in ds.notes)


def test_blanks_of_the_field_are_not_samples(tmp_path):
    blank = [(*row[:6], *(row[6:] or ("",)), *("",) * (8 - max(len(row), 7)), "Quality Control Sample-Field Blank")[:9] for row in samples("2020-02-05", 1)]
    ds = load(tmp_path, wqp(samples("2020-01-05", 1) + samples("2020-01-05", 2) + blank))
    assert len(ds.df) == 2


def test_units_that_differ_from_a_line_to_the_next(tmp_path):
    rows = "".join(f"W{k},2021-0{k}-01,{name},{value},{unit}\n" for k in range(1, 5)
                   for name, value, unit in (("Arsenic", 5 if k < 4 else .005, "ug/L" if k < 4 else "mg/L"), ("Calcium", 40, "mg/L"), ("Sodium", 10, "mg/L")))
    df = load(tmp_path, "Station,Date,Parameter,Result,Unit\n" + rows).canonical_df()
    assert list(df["As"]) == pytest.approx([.005] * 4) and list(df["Ca"]) == [40] * 4


def test_naiades(tmp_path):
    head = "CdStationMesureEauxSurface;LbStationMesureEauxSurface;DatePrel;HeurePrel;CdParametre;LbLongParamètre;RsAna;CdUniteMesure;SymUniteMesure;CdRqAna;MnemoRqAna;LbFractionAnalysee\n"
    rows = "".join(f"0600{s};La Rivière à Village {s};2022-03-0{d};10:00:00;{code};{name};{value};1;{unit};{mark};{'Domaine de validité' if mark == 1 else 'Résultat < seuil de quantification'};{part}\n"
                   for s in (1, 2) for d in (1, 2) for code, name, value, unit, mark, part in (
                       (1374, "Calcium", 80 + s, "mg(Ca)/L", 1, "Phase aqueuse"), (1372, "Magnésium", 6 + d, "mg(Mg)/L", 1, "Phase aqueuse"), (1340, "Nitrates", 12, "mg(NO3)/L", 1, "Phase aqueuse"),
                       (1337, "Chlorures", 20, "mg(Cl)/L", 1, "Phase aqueuse"), (1302, "Potentiel en Hydrogène (pH)", 8.1, "unité pH", 1, "Eau brute"), (1369, "Arsenic", .5, "µg(As)/L", 10, "Phase aqueuse")))
    ds = load(tmp_path, head + rows)
    df = ds.canonical_df()
    assert list(df["Ca"]) == [81, 81, 82, 82] and list(df["Mg"]) == [7, 8, 7, 8] and list(df["NO3"]) == [12] * 4 and list(df["pH"]) == [8.1] * 4
    assert list(df["As"]) == pytest.approx([.00025] * 4)                        # code 10: under the limit
    assert df["Sample"].iloc[0] == "La Rivière à Village 1"


def test_the_header_is_found_over_better_known_names(tmp_path):
    """A line of data, with "Bromide", "Br" and "w", holds more names of elements than the header."""
    rows = "".join(f"S{k}\t2021-01-0{k}\t{name}\t{sym}\tw\t\t{k * 10}\tug/L\n" for k in (1, 2, 3) for name, sym in (("Bromide", "Br"), ("Lithium", "Li"), ("Boron", "B")))
    df = load(tmp_path, "USGS_Station_Name\tDate_Time\tConstituent_Name\tHeader_Short_Name\tSample_Matrix\tRemark\tReported_Value\tUNITS\n" + rows, "t.txt").canonical_df()
    assert list(df["Li"]) == pytest.approx([.01, .02, .03]) and len(df) == 3


def test_a_laboratory_with_several_methods(tmp_path):
    """The leach, and the % of the element that is bioaccessible, are not the content of the soil."""
    rows = "".join(f"S{k},{method},{el},{value},{unit}\n" for k in (1, 2, 3) for el in ("Pb", "Zn", "Al") for method, value, unit in (
        ("DI_LEACH", 1, "ppm"), ("ICP61", 100 * k if el != "Al" else 7, "ppm" if el != "Al" else "%"), ("IVBA", 44, "%")))
    df = load(tmp_path, "Sample_ID,Method,Analyte,Result,Units\n" + rows).canonical_df()
    assert list(df["Pb"]) == [100, 200, 300] and list(df["Zn"]) == [100, 200, 300] and list(df["Al"]) == pytest.approx([70000] * 3)


def test_the_format_of_egret(tmp_path):
    """Below the limit, the result lies between 0 and the limit."""
    rows = "".join(f"{name},0{s},{c},2001-0{s}-01,{0 if not c else 3},3\n" for s in (1, 2, 3) for name in ("Calcium", "Sodium", "Potassium") for c in [int(s != 2)])
    df = load(tmp_path, "paramShortName,site_no,Uncen,Date,ConcLow,ConcHigh\n" + rows).df
    assert [str(v).removesuffix(".0") for v in df["Na"]] == ["3", "<3", "3"]


def test_the_name_of_ph_in_french():
    from geochem.aliases import recognize
    assert recognize("Potentiel en Hydrogène (pH)") == "pH" and recognize("Soil acidity (pH)") is None


def test_calcium_without_a_unit_is_not_an_oxide(tmp_path):
    rows = "".join(f"R{s},200{s},{name},{value + s}\n" for s in (1, 2, 3) for name, value in (("Calcium", 10), ("Magnesium", 2), ("Sodium", 7)))
    df = load(tmp_path, "Site,Year,Parameter,Value\n" + rows).canonical_df()
    assert not {"CaO", "MgO", "Na2O"} & set(df)


def test_the_error_of_a_result_follows_its_unit(tmp_path):
    rows = "".join(f"W{k},2021-0{k}-01,{name},{value},{error},{unit}\n" for k in (1, 2, 3)
                   for name, value, error, unit in (("Arsenic", 5 if k < 3 else .005, .5 if k < 3 else .0005, "ug/L" if k < 3 else "mg/L"), ("Calcium", 40, 4, "mg/L"), ("Sodium", 10, 1, "mg/L")))
    ds = load(tmp_path, "Station,Date,Parameter,Result,Std_Deviation,Unit\n" + rows)
    assert list(ds.canonical_df()["As"]) == pytest.approx([.005] * 3)
    assert list(ds.errors()["As"]) == pytest.approx([.0005] * 3) and list(ds.errors()["Ca"]) == [4] * 3
