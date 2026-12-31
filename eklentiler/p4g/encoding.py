"""Persona 4 Golden metin kodlaması ve MSG1 kontrol kodu yer tutucuları.

P4G, 1 baytlık ASCII (0x20..0x7E, 0x0A, 0x09) ile 2 baytlık özel glif kodlaması
(b1 in 0x80..0xEF, b2 in 0x80..0xFF; glif indeksi = (b1 - 0x80) * 128 + (b2 - 0x80))
kullanır. MSG1 kontrol kodları 0xF1..0xFF ile başlar ve uzunlukları ``(b & 0x0F) * 2``
bayttır.

Yerleşik Switch `font0.fnt` dosyasında `ç Ç ö Ö ü Ü â Â î Î û Û` glifleri `0x9C`
bloğunda mevcuttur. Eksik 6 Türkçe harf (`ı İ ş Ş ğ Ğ`), `font.py` tarafından
kullanılmayan `0x9C` yuvalarına (`0xF1, 0xF2, 0xF3, 0xF8, 0xF6, 0xF7`) eklenir.
"""

from __future__ import annotations

from nxceviri.core.formats.base import ControlCode, FormatError
from nxceviri.core.translate import placeholders

#: 2 baytlık P4G glif kodu → Unicode karakteri.
#: 0x9C bloğu: yerleşik Batı Avrupa Latin harfleri + yamalanan 6 Türkçe harf.
BYTES_TO_CHAR: dict[bytes, str] = {
    # Yerleşik 0x9C Latin büyük harfler (ISO-8859-1 tabanlı)
    b"\x9c\xbb": "À",
    b"\x9c\xbc": "Á",
    b"\x9c\xbd": "Â",
    b"\x9c\xbe": "Ã",
    b"\x9c\xbf": "Ä",
    b"\x9c\xc0": "Å",
    b"\x9c\xc1": "Æ",
    b"\x9c\xc2": "Ç",
    b"\x9c\xc3": "È",
    b"\x9c\xc4": "É",
    b"\x9c\xc5": "Ê",
    b"\x9c\xc6": "Ë",
    b"\x9c\xc7": "Ì",
    b"\x9c\xc8": "Í",
    b"\x9c\xc9": "Î",
    b"\x9c\xca": "Ï",
    b"\x9c\xcb": "Ð",
    b"\x9c\xcc": "Ñ",
    b"\x9c\xcd": "Ò",
    b"\x9c\xce": "Ó",
    b"\x9c\xcf": "Ô",
    b"\x9c\xd0": "Õ",
    b"\x9c\xd1": "Ö",
    b"\x9c\xd2": "Ø",
    b"\x9c\xd3": "Ù",
    b"\x9c\xd4": "Ú",
    b"\x9c\xd5": "Û",
    b"\x9c\xd6": "Ü",
    b"\x9c\xd7": "Ý",
    b"\x9c\xd8": "Þ",
    b"\x9c\xd9": "ß",
    # Yerleşik 0x9C Latin küçük harfler
    b"\x9c\xda": "à",
    b"\x9c\xdb": "á",
    b"\x9c\xdc": "â",
    b"\x9c\xdd": "ã",
    b"\x9c\xde": "ä",
    b"\x9c\xdf": "å",
    b"\x9c\xe0": "æ",
    b"\x9c\xe1": "ç",
    b"\x9c\xe2": "è",
    b"\x9c\xe3": "é",
    b"\x9c\xe4": "ê",
    b"\x9c\xe5": "ë",
    b"\x9c\xe6": "ì",
    b"\x9c\xe7": "í",
    b"\x9c\xe8": "î",
    b"\x9c\xe9": "ï",
    b"\x9c\xea": "ð",
    b"\x9c\xeb": "ñ",
    b"\x9c\xec": "ò",
    b"\x9c\xed": "ó",
    b"\x9c\xee": "ô",
    b"\x9c\xef": "õ",
    b"\x9c\xf0": "ö",
    b"\x9c\xf4": "û",
    b"\x9c\xf5": "ü",
    # Yamalanan 6 Türkçe harf (font.py ile font0.fnt'ye eklenir)
    b"\x9c\xf1": "ı",
    b"\x9c\xf2": "İ",
    b"\x9c\xf3": "ş",
    b"\x9c\xf8": "Ş",
    b"\x9c\xf6": "ğ",
    b"\x9c\xf7": "Ğ",
}

CHAR_TO_BYTES: dict[str, bytes] = {ch: raw for raw, ch in BYTES_TO_CHAR.items()}

#: Türkçe harf → font0.fnt glif indeksi (font.py ile ortak tanım).
TURKISH_GLYPH_SLOTS: dict[str, int] = {
    "ı": (0x9C - 0x80) * 128 + (0xF1 - 0x80),  # 3697
    "İ": (0x9C - 0x80) * 128 + (0xF2 - 0x80),  # 3698
    "ş": (0x9C - 0x80) * 128 + (0xF3 - 0x80),  # 3699
    "Ş": (0x9C - 0x80) * 128 + (0xF8 - 0x80),  # 3704
    "ğ": (0x9C - 0x80) * 128 + (0xF6 - 0x80),  # 3702
    "Ğ": (0x9C - 0x80) * 128 + (0xF7 - 0x80),  # 3703
}

#: Çeviride yaygın Unicode noktalama işaretlerinin ASCII karşılıkları (kayıpsız yazım için).
_PUNCT_FALLBACK: dict[str, str] = {
    "\u2018": "'",  # ‘
    "\u2019": "'",  # ’
    "\u201c": '"',  # “
    "\u201d": '"',  # ”
    "\u2026": "...",  # …
    "\u2013": "-",  # –
    "\u2014": "-",  # —
    "\u00a0": " ",  # NBSP
}


def normalize_text(text: str) -> str:
    """Yazmadan önce Unicode noktalama işaretlerini P4G'nin desteklediği karşılıklara çevirir."""
    if "\r" in text:
        text = text.replace("\r", "")
    for src, dst in _PUNCT_FALLBACK.items():
        if src in text:
            text = text.replace(src, dst)
    return text


def control_code_label(raw: bytes) -> str:
    """MSG1 kontrol kodu için kullanıcıya gösterilecek kısa Türkçe etiket."""
    if not raw:
        return "Kod"
    b0 = raw[0]
    b1 = raw[1] if len(raw) > 1 else 0
    if b0 == 0xF1 and b1 == 0x41:
        return "Başla"
    if b0 == 0xF1 and b1 == 0x21:
        return "Sayfa sonu"
    if b0 == 0xF1 and b1 == 0x24:
        return "Kahraman soyadı"
    if b0 == 0xF1 and b1 == 0x25:
        return "Kahraman adı"
    if b0 == 0xF1 and b1 in (0x81, 0x82):
        return "Kahraman tam adı"
    if b0 == 0xF2 and b1 == 0x01:
        return "Renk"
    if b0 == 0xF2 and b1 == 0x05:
        return "Portre/Stil"
    if b0 == 0xF2 and b1 in (0x23, 0x26, 0x44):
        return "Değişken/Bekle"
    if b0 >= 0xF0:
        return f"Kod {b0:02X}{b1:02X}"
    if raw == b"\x80\x80":
        return "Geniş boşluk"
    return f"Glif {raw.hex().upper()}"


def is_movable_code(code: ControlCode) -> bool:
    """Yalnızca ad/değişken döndüren tek başına kodlar serbesttir."""
    return bool(len(code.raw) == 2 and code.raw[0] == 241 and code.raw[1] in (36, 37, 129, 130))


def decode_msg_bytes(data: bytes, *, allow_control_codes: bool = True) -> tuple[str, tuple[ControlCode, ...]]:
    """Ham P4G bayt dizisini `⟦n⟧` yer tutuculu metne ve kontrol kodu demetine dönüştürür."""
    out: list[str] = []
    codes: list[ControlCode] = []
    pos = 0
    n = len(data)
    while pos < n:
        b = data[pos]
        if allow_control_codes and b >= 0xF0:
            clen = (b & 0x0F) * 2
            if clen == 0:
                clen = 2
            if pos + clen > n:
                clen = n - pos
            raw = data[pos : pos + clen]
            codes.append(ControlCode(raw, control_code_label(raw)))
            out.append(placeholders.token(len(codes)))
            pos += clen
            continue
        if b >= 0x80:
            if pos + 1 < n and data[pos + 1] >= 0x80:
                pair = data[pos : pos + 2]
                ch = BYTES_TO_CHAR.get(pair)
                if ch is not None:
                    out.append(ch)
                else:
                    codes.append(ControlCode(pair, control_code_label(pair)))
                    out.append(placeholders.token(len(codes)))
                pos += 2
                continue
            raw = bytes((b,))
            codes.append(ControlCode(raw, f"Bayt {b:02X}"))
            out.append(placeholders.token(len(codes)))
            pos += 1
            continue
        if b == 0x0A:
            out.append("\n")
            pos += 1
            continue
        if b == 0x09 or 0x20 <= b <= 0x7E:
            out.append(chr(b))
            pos += 1
            continue
        raw = bytes((b,))
        codes.append(ControlCode(raw, f"Bayt {b:02X}"))
        out.append(placeholders.token(len(codes)))
        pos += 1
    return "".join(out), tuple(codes)


def encode_msg_text(
    text: str,
    codes: tuple[ControlCode, ...],
    *,
    key: str = "",
) -> bytes:
    """`⟦n⟧` yer tutuculu çeviriyi ham P4G baytlarına dönüştürür."""
    out = bytearray()
    for piece in placeholders.split(text):
        if isinstance(piece, int):
            if piece < 1 or piece > len(codes):
                raise FormatError(f"'{key}' çevirisinde geçersiz yer tutucu: ⟦{piece}⟧.", key=key or None)
            out.extend(codes[piece - 1].raw)
            continue
        for ch in piece:
            if ch == "\r":
                continue
            if ch == "\n":
                out.append(0x0A)
                continue
            if ch == "\t":
                out.append(0x09)
                continue
            cp = ord(ch)
            if 0x20 <= cp <= 0x7E:
                out.append(cp)
                continue
            mapped = CHAR_TO_BYTES.get(ch)
            if mapped is not None:
                out.extend(mapped)
                continue
            fb = _PUNCT_FALLBACK.get(ch)
            if fb is not None:
                out.extend(fb.encode("ascii"))
                continue
            raise FormatError(
                f"'{key}' çevirisinde P4G yazı tipinde olmayan karakter var: {ch!r} (U+{cp:04X}).",
                "Yalnızca ASCII, Türkçe (ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü) ve yerleşik Latin harfleri kullanılabilir.",
                key=key or None,
            )
    return bytes(out)
