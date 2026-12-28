"""Headers and units written out in full, as public tables have them. The values are invented."""
import pytest

import geochem
from geochem.aliases import recognize
from geochem.units import parse_unit, split_unit


@pytest.mark.parametrize("header, name", [
    ("Calcium (Ca)", "Ca"), ("Silica (SiO2)", "SiO2"), ("Sulfate (SO4)", "SO4"), ("Chloride (Cl)", "Cl"),
    ("Flouride (F) (mg/L)", "F"), ("Phosphorous (P) mg/L", "P"), ("Lead (Pb) ppm", "Pb"), ("Uranium (U)", "U"),
    ("Tungsten (W), µg/L", "W"), ("Arsenic [As]", "As"),
    ("Mercury (Hg)", None), ("Mercury (Hg) ng/L", "Hg"),                  # still needs its unit
    ("Temperature (K)", None), ("Voltage (V)", None), ("Lead (Pb) error", None), ("Calcium (Mg)", None),
    ("Lat_WGS84", "Latitude"), ("Longitude (NAD83)", "Longitude"), ("Long_NAD27", "Longitude"), ("Latitude WGS 84", "Latitude"),
    ("Lat.", "Latitude"), ("Latitude_dd", "Latitude"), ("Longitude (decimal degrees)", "Longitude"), ("Lateral", None),
    ("Arsenic, water, filtered, micrograms per liter", "As"), ("Calcium, water, unfiltered, mg/l", "Ca"),
])
def test_headers_in_full(header, name):
    assert recognize(header) == name


@pytest.mark.parametrize("text, unit", [
    ("milligrams per liter", "mg/L"), ("micrograms per litre", "µg/L"), ("milligrams per kilogram", "ppm"), ("parts per million", "ppm"),
    ("Parts per billion", "ppb"), ("weight percent", "wt%"), ("micrograms per gram", "ppm"), ("percent", "wt%"), ("milliequivalents per liter", "meq/L"),
    ("milligrams per liter as HCO3", "mg/L"), ("milligrams per liter as CaCO3", None), ("standard units", None), ("meters", None),
])
def test_units_in_full(text, unit):
    assert parse_unit(text) == unit


def test_the_unit_after_a_name_in_full():
    assert split_unit("Arsenic (micrograms per liter)") == ("arsenic", "µg/L")


def test_water_table_with_units_in_full(tmp_path):
    path = tmp_path / "water.csv"
    path.write_text("Sample ID,Collection Date,pH,Calcium (Ca),Sodium (Na),Alkalinity,Chloride (Cl),Nitrate (NO3),Iron (Fe),Tritium\n"
                    ",,standard units,milligrams per liter,milligrams per liter,milligrams per liter as HCO3,milligrams per liter,milligrams per liter as N,micrograms per liter,\n"
                    "a,3/3/2020,6.9,90,1030,38.7,1769,0.4,159,1.1\nb,3/3/2020,7.1,85,980,---,1650,<0.005,---,0.9\n", encoding="utf-8")
    data = geochem.load(path)
    df = data.canonical_df()
    assert data.water and df["Sample"].tolist() == ["a", "b"]
    assert df["Ca"].tolist() == [90, 85] and df["Fe"].iloc[0] == pytest.approx(0.159)


def test_reading_number_is_the_name_only_when_no_other(tmp_path):
    path = tmp_path / "gun.csv"
    path.write_text("Reading No,Location,Zr ppm,Nb ppm\n9,19XX001,150,9\n10,19XX002,160,8\n11,19XX003,170,7\n", encoding="utf-8")
    assert geochem.load(path).canonical_df()["Sample"].tolist() == ["19XX001", "19XX002", "19XX003"]
    path.write_text("Reading No,Zr ppm,Nb ppm\n9,150,9\n10,160,8\n11,170,7\n", encoding="utf-8")
    assert geochem.load(path).canonical_df()["Sample"].tolist() == [9, 10, 11]


@pytest.mark.parametrize("header, times", [
    ("Alkalinity (mg/L as HCO3)", 1), ("Alkalinity, mg/L as CaCO3", 1.2193), ("Total alkalinity (mg/L CaCO3)", 1.2193),
    ("Alk (as CaCO3) mg/L", 1.2193), ("Alkalinity_mg/L_as_CaCO3", 1.2193), ("Alkalinity (meq/L)", 61.016), ("Alkalinity (mg/L)", None), ("Alkalinity", None),
])
def test_alkalinity_is_bicarbonate_when_it_says_how_it_is_given(tmp_path, header, times):
    path = tmp_path / "water.csv"
    path.write_text(f'Sample,"{header}",Ca mg/L,Na mg/L\na,100,40,20\nb,200,50,30\n', encoding="utf-8")
    df = geochem.load(path).canonical_df()
    assert "HCO3" not in df if times is None else df["HCO3"].tolist() == pytest.approx([100 * times, 200 * times], rel=1e-3)


@pytest.mark.parametrize("basis, times", [("milligrams per liter as HCO3", 1), ("mg/L as CaCO3", 1.2193)])
def test_alkalinity_whose_unit_is_under_the_name(tmp_path, basis, times):
    path = tmp_path / "water.csv"
    path.write_text(f"Sample,Alkalinity,Calcium (Ca),Sodium (Na),Nitrate (NO3)\n,{basis},mg/L,mg/L,mg/L as N\na,100,40,20,1\nb,200,50,30,2\n", encoding="utf-8")
    data = geochem.load(path)
    df = data.canonical_df()
    assert df["HCO3"].tolist() == pytest.approx([100 * times, 200 * times], rel=1e-3)
    assert df["NO3"].tolist() == pytest.approx([4.4266, 8.8532], rel=1e-3) and not data.notes


@pytest.mark.parametrize("header, name, times", [
    ("NO3-N (mg/L)", "NO3", 4.4266), ("Nitrate as N, mg/L", "NO3", 4.4266), ("NO3_N_mg/L", "NO3", 4.4266), ("Nitrate (mg/L as N)", "NO3", 4.4266),
    ("NO2-N mg/L", "NO2", 3.2847), ("NH4-N (mg/L)", "NH4", 1.2879), ("Ammonia-N (mg/L)", "NH4", 1.2879), ("SO4-S (mg/L)", "SO4", 2.996),
    ("NO3 (mg/L)", "NO3", 1), ("Nitrate (NO3) mg/L", "NO3", 1), ("Nitrate (mg/L as NO3)", "NO3", 1), ("Nitrate + nitrite as N (mg/L)", None, 0),
])
def test_ions_given_as_nitrogen_or_sulfur(tmp_path, header, name, times):
    path = tmp_path / "water.csv"
    path.write_text(f'Sample,"{header}",Ca mg/L,Na mg/L\na,1,40,20\nb,2,50,30\n', encoding="utf-8")
    df = geochem.load(path).canonical_df()
    if name is None:
        assert not {"NO3", "NO2", "NH4", "SO4"} & set(df)
    else:
        assert df[name].tolist() == pytest.approx([times, 2 * times], rel=1e-3)


def test_a_unit_that_is_not_for_this_column_leaves_it_out(tmp_path):
    path = tmp_path / "water.csv"
    path.write_text("Sample,Silica (SiO2),Calcium (Ca),Sodium (Na)\n,mg/L as Si,mg/L,mg/L\na,10,40,20\nb,20,50,30\n", encoding="utf-8")
    data = geochem.load(path)
    assert "SiO2" not in data.canonical_df() and data.canonical_df()["Ca"].tolist() == [40, 50]
    assert sum("Silica" in note for note in data.notes) == 1
