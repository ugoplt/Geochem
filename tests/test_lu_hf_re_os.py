"""Lu-Hf and Re-Os isochrons. The values are invented from a known age."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.diagrams import lu_hf_isochron, re_os_isochron
from geochem.isochron import fit_isochron, isochron_data

GARNET = np.array([0.012, 0.035, 0.6, 1.4, 2.9])
SHALE = np.array([120., 260, 410, 640, 905])


def line(x, start, decay, age):
    return start + x * np.expm1(decay * age * 1e6)


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


@pytest.mark.parametrize("header, name", [
    ("187Re/188Os", "187Re/188Os"), ("Re187Os188", "187Re/188Os"), ("187Os/188Os (i)", "187Os/188Os"), ("187Os_188Os", "187Os/188Os"),
    ("187Re/187Os", None), ("187Os/188Os 2SE", None), ("176Lu/177Hf", "176Lu/177Hf"),
])
def test_headers(header, name):
    assert recognize(header) == name


def test_garnets(tmp_path):
    path = tmp_path / "garnet.csv"
    y = line(GARNET, 0.28245, 1.867e-11, 430)
    path.write_text("Sample,176Lu/177Hf,2SE,176Hf/177Hf,2SE\n" + "\n".join(f"g{i},{a},{a * .005:.6f},{b:.7f},0.000008" for i, (a, b) in enumerate(zip(GARNET, y))))
    data = geochem.load(path)
    df = data.canonical_df()
    points = isochron_data(df, "Lu-Hf")
    assert points["given"].all() and points["sy"].tolist() == pytest.approx([4e-6] * 5)
    found = fit_isochron(points, "Lu-Hf")
    assert found.age == pytest.approx(430, abs=0.2) and found.initial == pytest.approx(0.28245, abs=2e-6)
    assert found.epsilon == pytest.approx(-2.4, abs=0.2)
    text = lu_hf_isochron(df).axes[0].texts[0].get_text()
    assert "Age = 430" in text and "εHf(t)" in text and "Hf" in text.split("\n")[1]


def test_shales(tmp_path):
    path = tmp_path / "shale.csv"
    y = line(SHALE, 0.62, 1.666e-11, 183)
    path.write_text("Sample,Re (ppb),Os (ppt),187Re/188Os,±2σ,187Os/188Os,±2σ,rho\n"
                    + "\n".join(f"s{i},20,900,{a},{a * .004:.3f},{b:.5f},{b * .004:.5f},0.5" for i, (a, b) in enumerate(zip(SHALE, y))))
    df = geochem.load(path).canonical_df()
    points = isochron_data(df, "Re-Os")
    assert points["given"].all() and set(points["r"]) == {0.5}
    found = fit_isochron(points, "Re-Os")
    assert found.age == pytest.approx(183, abs=0.1) and found.initial == pytest.approx(0.62, abs=1e-3) and found.epsilon is None
    fig = re_os_isochron(df)
    assert "Age = 183" in fig.axes[0].texts[0].get_text() and "Os" in fig.axes[0].get_ylabel()


def test_lutetium_and_hafnium_contents_are_enough():
    df = pd.DataFrame({"Lu": [0.3, 1.2, 9], "Hf": [4., 1, 0.9], "176Hf/177Hf": [0.2825, 0.2838, 0.294]})
    assert isochron_data(df, "Lu-Hf")["x"].tolist() == pytest.approx([0.0107, 0.1705, 1.421], rel=0.01)


def test_zircons_hold_too_little_lutetium():
    df = pd.DataFrame({"176Lu/177Hf": [0.0005, 0.001, 0.002], "176Hf/177Hf": [0.2820, 0.2824, 0.2828]})
    with pytest.raises(ValueError, match="too little Lu"):
        lu_hf_isochron(df)


def test_initial_osmium_is_not_measured(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("Sample,187Re/188Os,(187Os/188Os)i\na,1,0.12\nb,2,0.13\nc,3,0.14\n")
    data = geochem.load(path)
    assert "187Os/188Os" in data.initial
    with pytest.raises(ValueError, match="measured"):
        re_os_isochron(data.canonical_df(), initial=data.initial)
