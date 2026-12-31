"""inazuma eklenti testleri için ortak paket yükleyici."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

KLASOR = Path(__file__).resolve().parents[1]
PAKET = "eklenti_inazuma"


def load_plugin_module() -> ModuleType:
    """`plugin.py`'yi NXTR yükleyicisinin yaptığı gibi paket olarak yükler."""
    if PAKET in sys.modules:
        return sys.modules[PAKET]
    spec = importlib.util.spec_from_file_location(
        PAKET,
        KLASOR / "plugin.py",
        submodule_search_locations=[str(KLASOR)],
    )
    assert spec is not None
    assert spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[PAKET] = mod
    spec.loader.exec_module(mod)
    return mod
