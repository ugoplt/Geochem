"""The modules already compiled, for the browser to keep: Python in a page compiles everything again at each visit."""

import io
import sys
import tarfile
from pathlib import Path

_UNCHECKED = (1).to_bytes(4, "little")        # PEP 552: by hash, never compared with the source


def compiled() -> bytes:
    """A tar, from the root, of the compiled files of the modules in use. Their sources have a new date at each visit: it is not compared."""
    found = {}
    for module in list(sys.modules.values()):
        path = getattr(getattr(module, "__spec__", None), "cached", None)
        if path and Path(path).is_file():
            found[path] = Path(path).read_bytes()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for path, data in found.items():
            entry = tarfile.TarInfo(path.lstrip("/"))
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data[:4] + _UNCHECKED + data[8:]))
    return buffer.getvalue()
