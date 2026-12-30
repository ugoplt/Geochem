"""What the browser keeps from a visit to the next: the modules already compiled."""

import importlib.util
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
from compiled import compiled  # noqa: E402


def test_the_compiled_modules_are_used_whatever_the_date_of_the_source(tmp_path):
    source = tmp_path / "kept_module.py"
    source.write_text("VALUE = 1\n")
    script = ("import sys; sys.dont_write_bytecode = False; sys.path[:0] = sys.argv[1:3]; import kept_module; from compiled import compiled; "
              "open(sys.argv[3], 'wb').write(compiled())")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPYCACHEPREFIX", "PYTHONDONTWRITEBYTECODE")}
    subprocess.run([sys.executable, "-c", script, str(tmp_path), str(Path(__file__).resolve().parents[1] / "web"), str(tmp_path / "all.tar")],
                   check=True, env=env)
    kept = importlib.util.cache_from_source(str(source))
    with tarfile.open(tmp_path / "all.tar") as archive:
        data = archive.extractfile(kept.lstrip("/")).read()
    assert data[4:8] == b"\x01\0\0\0"                                                       # neither date nor size are looked at
    source.write_text("VALUE = 2  # another size and another date\n")
    Path(kept).write_bytes(data)
    said = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(tmp_path)!r}); import kept_module; print(kept_module.VALUE)"],
                          capture_output=True, text=True, check=True, env=env).stdout
    assert said.strip() == "1"


def test_a_module_without_a_compiled_file_is_left_out(tmp_path, monkeypatch):
    (tmp_path / "never_kept.py").write_text("VALUE = 1\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    __import__("never_kept")
    with tarfile.open(fileobj=io.BytesIO(compiled())) as archive:
        assert not any("never_kept" in name for name in archive.getnames())
