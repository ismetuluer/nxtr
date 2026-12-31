"""higurashi_hou eklentisi testleri. Gerçek oyun dosyası kullanılmaz; örnek elle üretilir.

Çalıştırma (uygulama klasöründen): python -m pytest eklentiler/higurashi_hou/tests
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

# plugin.py, uygulamadaki gibi paket olarak yüklenir: yanındaki modüller `from . import yardimci` ile alınabilir.
KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_higurashi_hou", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN

ORNEK = b"NXORNEK\nbaslik=Hello World\nsecim_1=Yes\n\nsecim_2=T\xc3\xbcrk\xc3\xa7e \xc4\xb1\xc5\x9f\n"


def test_round_trip_is_byte_identical() -> None:
    entries = PLUGIN.extract(ORNEK)
    assert PLUGIN.inject(ORNEK, {e.key: e.source for e in entries}) == ORNEK
    assert PLUGIN.inject(ORNEK, {}) == ORNEK


def test_detect_and_extract() -> None:
    assert PLUGIN.detect("a.nxornek", ORNEK[:64])
    assert not PLUGIN.detect("a.nxornek", b"BASKA")
    assert [e.key for e in PLUGIN.extract(ORNEK)] == ["baslik", "secim_1", "secim_2"]


def test_inject_changes_only_the_translated_text() -> None:
    out = PLUGIN.inject(ORNEK, {"secim_1": "Evet"})
    assert out == ORNEK.replace(b"secim_1=Yes", b"secim_1=Evet")


def test_inject_rejects_newline_in_translation() -> None:
    with pytest.raises(Exception, match="satır sonu"):
        PLUGIN.inject(ORNEK, {"secim_1": "iki\nsatır"})
