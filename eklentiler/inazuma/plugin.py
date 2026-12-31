"""INAZUMA ELEVEN: Victory Road (Level-5 T2B `.cfg.bin` + CPK/`cpk_list.cfg.bin`) NXTR eklentisi.

- Tüm metinler `data/packs/ef8937b0b455c4978123aab7acccdf13.cpk` içindedir (`arsiv.py`).
- İngilizce dosyalar `data/common/text/en/**/*.cfg.bin` yolundadır (4.068 dosya, 95.838 satır).
- Oyunun ana yazı tipi (`font_ja`, 1.462 stil) tüm Türkçe harfleri (`ç ğ ı İ ö ş ü` ve büyükleri)
  yerleşik olarak içerir; harf dönüştürme veya ek font yaması gerekmez.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.formats.base import ArchiveFormat, Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase
from nxceviri.core.translate import placeholders

from . import arsiv, resim, t2b

#: Metin içindeki kontrol kodları:
#: - ``\n`` (ters bölü + n): satır sonu
#: - ``<...>``: ad, değişken, tuş ve ``<PASSIVE_COLOR>`` etiketleri
#: - ``[$...]``: simge (gaiji) kodları
#: - ``[C]`` / ``[C...]``: renk açılış/kapanış etiketleri
#: Düz İngilizce köşeli parantezler (``[Substitute Player]``, ``[MF]``) ve Japonca furigana eşleşmez.
_CODE_RE = re.compile(r"\\n|<[^<>]+>|\[\$[^\[\]]+\]|\[C[A-Z0-9_]*\]")

#: Yol içindeki dil klasörü: `data/common/text/<dil>/...`
_LANG_PATH_RE = re.compile(r"(?:^|[/>])text/([a-z]{2}(?:_[a-z]{4})?)/", re.IGNORECASE)
_LANG_MAP = {
    "zh_hans": "zh-hans",
    "zh_hant": "zh-hant",
}


def _code_label(code: str) -> str:
    if code == "\\n":
        return "Satır sonu"
    if code == "[C]":
        return "Renk sonu"
    if code == "<PASSIVE_COLOR>" or (code.startswith("[C") and code.endswith("]")):
        return f"Renk {code}"
    if code.startswith("[$"):
        return f"Simge {code}"
    return f"Değişken {code}"


def tokenize(raw: bytes) -> tuple[str, tuple[ControlCode, ...]]:
    """Ham UTF-8 metni `⟦n⟧` yer tutuculu gösterime çevirir."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise FormatError("Metin geçerli UTF-8 değil.", "Dosya bozuk olabilir.") from None
    out: list[str] = []
    codes: list[ControlCode] = []
    pos = 0
    for match in _CODE_RE.finditer(text):
        out.append(text[pos : match.start()])
        token_text = match.group(0)
        codes.append(ControlCode(token_text.encode("utf-8"), _code_label(token_text)))
        out.append(placeholders.token(len(codes)))
        pos = match.end()
    out.append(text[pos:])
    return "".join(out), tuple(codes)


def _restore(translation: str, codes: tuple[ControlCode, ...], key: str) -> bytes:
    """`⟦n⟧` yer tutuculu çeviriyi ham UTF-8 baytlarına çevirir."""
    if "\n" in translation or "\r" in translation:
        raise FormatError(
            f"'{key}' çevirisinde gerçek satır sonu var; bu biçimde satır sonu yalnızca \\n koduyla yazılır.",
            key=key,
        )
    parts: list[bytes] = []
    for piece in placeholders.split(translation):
        if isinstance(piece, int):
            if piece < 1 or piece > len(codes):
                raise FormatError(f"'{key}' çevirisinde geçersiz yer tutucu: ⟦{piece}⟧.", key=key)
            parts.append(codes[piece - 1].raw)
        else:
            parts.append(piece.encode("utf-8"))
    return b"".join(parts)


class InazumaPlugin(FormatPluginBase):
    name = "inazuma"
    label = "Inazuma Eleven Victory Road (.cfg.bin)"
    candidates_only = False
    path_suffixes = (".cfg.bin",)
    unsupported_letters = ""
    font_support = (
        "Oyunun ana yazı tipi (font_ja, 1.462 stil) tüm Türkçe harfleri (ç ğ ı İ ö ş ü ve büyükleri) "
        "yerleşik olarak içerir; ek font yaması gerekmez (yalnızca jenerik font_ja_endroll ve yedek "
        "font_def'te ğ/ı/İ/ş yoktur)."
    )
    graphics = GraphicsSupport(resim.FOLDER, resim.export)

    def archive_formats(self) -> tuple[ArchiveFormat, ...]:
        return (arsiv.InazumaCpkFormat(),)

    def derived_files(self, read: Callable[[str], bytes], files: Collection[str], game_dir: Path | None) -> Derived:
        return resim.apply(read, files, game_dir)

    def path_language(self, path: str) -> str | None:
        m = _LANG_PATH_RE.search(path.replace("\\", "/"))
        if not m:
            return None
        code = m.group(1).lower()
        return _LANG_MAP.get(code, code)

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/").lower()
        leaf = norm.rsplit(">", 1)[-1]
        if not leaf.endswith(".cfg.bin"):
            return False
        if "/text/en/" not in leaf and not leaf.startswith("data/common/text/en/"):
            return False
        return t2b.looks_like_t2b_header(head)

    def movable_code(self, code: ControlCode) -> bool:
        raw = code.raw
        if raw == b"<PASSIVE_COLOR>":
            return False
        return (raw.startswith(b"<") and raw.endswith(b">")) or (raw.startswith(b"[$") and raw.endswith(b"]"))

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        raw = code.raw
        if raw == b"[C]":
            return ("color", "close")
        if raw == b"<PASSIVE_COLOR>" or (raw.startswith(b"[C") and raw.endswith(b"]")):
            return ("color", "open")
        return None

    def forbids_newline(self, key: str) -> bool:
        return True

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        parsed = t2b.parse_text_file(data)
        entries: list[TextEntry] = []
        for idx, slot in enumerate(parsed.slots):
            source, codes = tokenize(slot.raw_bytes)
            ctx = f"{slot.tag} {slot.crc_id:08x}"
            entries.append(TextEntry(key=slot.key, index=idx, source=source, codes=codes, context=ctx))
        return entries

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        parsed = t2b.parse_text_file(data)
        if not translations:
            return data
        slot_map = {slot.key: slot for slot in parsed.slots}
        unknown = [k for k in translations if k not in slot_map]
        if unknown:
            raise FormatError(f"Dosyada bulunmayan anahtar için çeviri verildi: '{unknown[0]}'.")

        updates: dict[int, bytes] = {}
        for key, new_text in translations.items():
            slot = slot_map[key]
            source, codes = tokenize(slot.raw_bytes)
            if new_text == source:
                continue
            issues = placeholders.problems(source, new_text)
            if issues:
                raise FormatError(f"'{key}' çevirisinde kontrol kodu hatası: {'; '.join(issues)}", key=key)
            updates[slot.param_pos] = _restore(new_text, codes, key)
        return t2b.rebuild_text_file(data, parsed, updates)


PLUGIN = InazumaPlugin()
