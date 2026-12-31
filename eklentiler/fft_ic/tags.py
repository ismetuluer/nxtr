"""Faith motoru (FFT:IC) kontrol kodu çözümleyici ve yer tutucu dönüşümü."""

from __future__ import annotations

import re

from nxceviri.core.formats.base import ControlCode, FormatError
from nxceviri.core.translate import markup, placeholders

# <tag>, </tag>, <tag=val>, <tag="val"> biçimindeki Faith etiketleri
_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9_]*(?:=(?:\"[^\"]*\"|[^>]*))?>")

# Tek başına duran, çeviride yeri değişebilen serbest etiketler
_MOVABLE_PREFIXES = (
    b"<icon=",
    b"<Icon=",
    b"<num=",
    b"<string=",
    b"<noset=",
    b"<valset=",
)

# Açılış/kapanış çifti oluşturmayan ama özel adla kapanan çiftler
_CUSTOM_PAIRS: dict[bytes, tuple[str, str]] = {
    b"<cursor>": ("cursor", "open"),
    b"<cursorend>": ("cursor", "close"),
}


def _etiket_aciklamasi(raw: bytes) -> str:
    s = raw.decode("utf-8", "replace")
    low = s.lower()
    if low.startswith("<color") or low == "</color>":
        return "Renk"
    if low.startswith("<icon="):
        return "Simge"
    if low.startswith("<num="):
        return "Sayı"
    if low.startswith("<string="):
        return "Metin değişkeni"
    if low in ("<center>", "</center>"):
        return "Ortala"
    if low in ("<i>", "</i>"):
        return "İtalik"
    if low.startswith("<scale"):
        return "Boyut"
    if low in ("<crwait>", "<br>"):
        return "Satır/bekleme"
    if low.startswith("<speaker="):
        return "Konuşmacı"
    return s


def metni_coz(raw_text: str) -> tuple[str, tuple[ControlCode, ...]]:
    """Ham metindeki Faith etiketlerini ⟦1⟧, ⟦2⟧... yer tutucularına çevirir."""
    codes: list[ControlCode] = []
    out: list[str] = []
    last = 0
    for m in _TAG_RE.finditer(raw_text):
        if m.start() > last:
            out.append(raw_text[last : m.start()])
        raw = m.group(0).encode("utf-8")
        codes.append(ControlCode(raw=raw, label=_etiket_aciklamasi(raw)))
        out.append(placeholders.token(len(codes)))
        last = m.end()
    if last < len(raw_text):
        out.append(raw_text[last:])
    return "".join(out), tuple(codes)


def metni_geri_yaz(
    key: str,
    source: str,
    translated: str,
    codes: tuple[ControlCode, ...],
) -> str:
    """Çevirideki yer tutucuları doğrular ve ham Faith etiketlerine geri dönüştürür."""
    sorunlar = placeholders.problems(source, translated)
    if sorunlar:
        raise FormatError(
            f"'{key}' çevirisinde kontrol kodu uyuşmazlığı: {'; '.join(sorunlar)}",
            key=key,
        )
    if not codes:
        return translated
    # Yer tutucuları ham etiketlerle değiştir
    result = translated
    for idx, code in enumerate(codes, 1):
        tok = placeholders.token(idx)
        result = result.replace(tok, code.raw.decode("utf-8"))
    return result


def kod_serbest_mi(code: ControlCode) -> bool:
    return any(code.raw.startswith(p) for p in _MOVABLE_PREFIXES)


def kod_cifti(code: ControlCode) -> tuple[str, str] | None:
    if code.raw in _CUSTOM_PAIRS:
        return _CUSTOM_PAIRS[code.raw]
    # <scale=...> açılış, <scale> kapanış
    if code.raw.startswith(b"<scale="):
        return ("scale", "open")
    if code.raw == b"<scale>":
        return ("scale", "close")
    return markup.tag_pair(code.raw)
