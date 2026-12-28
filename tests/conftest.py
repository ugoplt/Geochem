import sys
from pathlib import Path

import matplotlib

matplotlib.rcdefaults()              # not those of the computer the tests run on
matplotlib.use("Agg")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import pytest


@pytest.fixture(autouse=True)
def _alone():
    """Neither the figures nor the style of a test reach the next one."""
    with plt.rc_context():
        yield
    plt.close("all")
