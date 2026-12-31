"""FINAL FANTASY IX (.mes, loc_name.mes, warning, Localization.txt) metin okuyucu ve yazıcısı."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

# FF9 köşeli parantez kontrol kodları ([STRT=93,2], [WAIT=20], [ZDNE], [A85038], [HSHD]...)
# ve Localization.txt içindeki süslü parantez yer tutucuları ({0}, {1}...).
_CODE_RE = re.compile(r"\[[A-Za-z0-9_]+(?:=[^\]]*)?\]|\{[0-9]+\}")

# Konumu çeviride serbestçe değişebilen kod adları (karakter adları, değişkenler, tuş/ikon simgeleri)
_MOVABLE_TAGS = frozenset(
    {
        "ZDNE",
        "DGGR",
        "VIVI",
        "STNR",
        "FRYA",
        "QUIN",
        "EIKO",
        "AMRT",
        "NUMB",
        "ITEM",
        "ICON",
        "DBTN",
        "CBTN",
        "TEXT",
    }
)

# Localization.txt içinde çevrilmemesi gereken teknik/dil anahtarları
_LOC_SKIP_KEYS = frozenset({"KEY", "Symbol", "Symbol_Language", "Name"})

# loc_name.mes satır kalıbı: "100:[STRT=22,1]Alexandria/Main Street[ENDN]\r\n"
_LOC_LINE_RE = re.compile(r"^(\d+):(.*?)(\[ENDN\])(\r?\n?)$", re.DOTALL)


def _label_for_tag(raw_tag: str) -> str:
    if raw_tag.startswith("{"):
        return f"Değişken {raw_tag}"
    inner = raw_tag[1:-1]
    name = inner.split("=", 1)[0]
    labels = {
        "STRT": "Pencere",
        "ENDN": "Son",
        "WAIT": "Bekle",
        "SPED": "Hız",
        "WDTH": "Genişlik",
        "TBLE": "Tablo",
        "TAIL": "Balon",
        "MOVE": "Konum",
        "IMME": "Anında",
        "TIME": "Süre",
        "CENT": "Ortala",
        "CHOO": "Seçim",
        "OFFT": "Ofset",
        "PCHC": "Seçenek",
        "ICON": "Simge",
        "DBTN": "Yön tuşu",
        "CBTN": "Tuş",
        "HSHD": "Gölge",
        "LOADMES": "Yükle",
        "ZDNE": "Zidane",
        "DGGR": "Dagger",
        "VIVI": "Vivi",
        "STNR": "Steiner",
        "FRYA": "Freya",
        "QUIN": "Quina",
        "EIKO": "Eiko",
        "AMRT": "Amarant",
        "NUMB": "Sayı",
        "ITEM": "Eşya",
    }
    if name in labels:
        return labels[name]
    if len(name) == 6 and all(c in "0123456789ABCDEFabcdef" for c in name):
        return f"Renk #{name}"
    return name


def is_movable_code(code: ControlCode) -> bool:
    raw = code.raw.decode("utf-8", errors="ignore")
    if raw.startswith("{") and raw.endswith("}"):
        return True
    if raw.startswith("[") and raw.endswith("]"):
        name = raw[1:-1].split("=", 1)[0]
        return name in _MOVABLE_TAGS
    return False


def encode_codes(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    """Metindeki FF9 kontrol kodlarını `⟦1⟧`, `⟦2⟧`... yer tutucularına çevirir."""
    codes: list[ControlCode] = []

    def _repl(match: re.Match[str]) -> str:
        raw_str = match.group(0)
        codes.append(ControlCode(raw=raw_str.encode("utf-8"), label=_label_for_tag(raw_str)))
        return placeholders.token(len(codes))

    masked = _CODE_RE.sub(_repl, text)
    return masked, tuple(codes)


def decode_codes(
    key: str,
    source: str,
    translation: str,
    codes: tuple[ControlCode, ...],
) -> str:
    """Yer tutucuları doğrulayıp orijinal FF9 kontrol kodlarını geri yerleştirir."""
    probs = placeholders.problems(source, translation)
    if probs:
        raise FormatError(f"'{key}' çevirisinde kontrol kodu hatası: {'; '.join(probs)}", key=key)

    def _repl(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        if idx < 1 or idx > len(codes):
            raise FormatError(f"'{key}' çevirisinde geçersiz yer tutucu: {match.group(0)}", key=key)
        return codes[idx - 1].raw.decode("utf-8")

    return re.sub(r"⟦(\d+)⟧", _repl, translation)


def _has_visible_text(masked: str) -> bool:
    stripped = re.sub(r"⟦\d+⟧", "", masked).strip()
    return bool(stripped)


# --- 1. Standart .mes ([ENDN] ayraçlı) ---


def extract_mes(rel_path: str, raw: bytes) -> list[TextEntry]:
    text = raw.decode("utf-8")
    parts = text.split("[ENDN]")
    # Sondaki [ENDN] sonrası boş parça varsa atla; boş değilse (ör. field/30.mes) onu da dahil et
    has_trailing_empty = bool(parts and parts[-1] == "")
    usable = parts[:-1] if has_trailing_empty else parts

    entries: list[TextEntry] = []
    for idx, chunk in enumerate(usable):
        masked, codes = encode_codes(chunk)
        if not _has_visible_text(masked):
            continue
        entries.append(
            TextEntry(
                key=f"{rel_path}#{idx}",
                index=idx,
                source=masked,
                codes=codes,
                context=rel_path,
            )
        )
    return entries


def inject_mes(rel_path: str, raw: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return raw
    text = raw.decode("utf-8")
    parts = text.split("[ENDN]")
    has_trailing_empty = bool(parts and parts[-1] == "")
    usable = parts[:-1] if has_trailing_empty else list(parts)

    changed = False
    new_parts = list(usable)
    prefix = f"{rel_path}#"
    relevant = {k: v for k, v in translations.items() if k.startswith(prefix)}
    if not relevant:
        return raw

    for key, tr in relevant.items():
        idx_str = key[len(prefix) :]
        if not idx_str.isdigit():
            raise FormatError(f"Bilinmeyen anahtar: {key}", key=key)
        idx = int(idx_str)
        if idx < 0 or idx >= len(usable):
            raise FormatError(f"Geçersiz satır dizini: {key}", key=key)
        orig_chunk = usable[idx]
        masked, codes = encode_codes(orig_chunk)
        if tr == masked:
            continue
        restored = decode_codes(key, masked, tr, codes)
        if restored != orig_chunk:
            new_parts[idx] = restored
            changed = True

    if not changed:
        return raw
    if has_trailing_empty:
        new_parts.append("")
    return "[ENDN]".join(new_parts).encode("utf-8")


# --- 2. location/loc_name.mes ---


def extract_loc_name(rel_path: str, raw: bytes) -> list[TextEntry]:
    text = raw.decode("utf-8")
    entries: list[TextEntry] = []
    for idx, line in enumerate(text.splitlines(keepends=True)):
        if not line.strip():
            continue
        m = _LOC_LINE_RE.match(line)
        if not m:
            continue
        loc_id, body, _endn, _nl = m.groups()
        masked, codes = encode_codes(body)
        if not _has_visible_text(masked):
            continue
        entries.append(
            TextEntry(
                key=f"{rel_path}#{loc_id}",
                index=idx,
                source=masked,
                codes=codes,
                context=f"{rel_path} ({loc_id})",
            )
        )
    return entries


def inject_loc_name(rel_path: str, raw: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return raw
    prefix = f"{rel_path}#"
    relevant = {k[len(prefix) :]: (k, v) for k, v in translations.items() if k.startswith(prefix)}
    if not relevant:
        return raw

    text = raw.decode("utf-8")
    lines = text.splitlines(keepends=True)
    changed = False
    out_lines: list[str] = []
    seen_ids: set[str] = set()

    for line in lines:
        out_line = line
        m = _LOC_LINE_RE.match(line)
        if m:
            loc_id, body, endn, nl = m.groups()
            if loc_id in relevant:
                seen_ids.add(loc_id)
                full_key, tr = relevant[loc_id]
                masked, codes = encode_codes(body)
                if tr != masked:
                    restored = decode_codes(full_key, masked, tr, codes)
                    if restored != body:
                        out_line = f"{loc_id}:{restored}{endn}{nl}"
                        changed = True
        out_lines.append(out_line)

    unknown = set(relevant) - seen_ids
    if unknown:
        u = sorted(unknown)[0]
        raise FormatError(f"Bilinmeyen konum anahtarı: {prefix}{u}", key=f"{prefix}{u}")

    if not changed:
        return raw
    return "".join(out_lines).encode("utf-8")


# --- 3. title/warning ---


def extract_warning(rel_path: str, raw: bytes) -> list[TextEntry]:
    text = raw.decode("utf-8")
    masked, codes = encode_codes(text)
    if not _has_visible_text(masked):
        return []
    return [TextEntry(key=f"{rel_path}#0", index=0, source=masked, codes=codes, context=rel_path)]


def inject_warning(rel_path: str, raw: bytes, translations: Mapping[str, str]) -> bytes:
    key = f"{rel_path}#0"
    if key not in translations:
        return raw
    text = raw.decode("utf-8")
    masked, codes = encode_codes(text)
    tr = translations[key]
    if tr == masked:
        return raw
    restored = decode_codes(key, masked, tr, codes)
    return restored.encode("utf-8")


# --- 4. embeddedasset/manifest/text/localization.txt (7 dilli CSV) ---


def _is_sprite_name(val: str) -> bool:
    """`pause_us_uk_jp_fr_gr`, `title_menu_newgame` gibi doku/sprite adlarını metinden ayırır."""
    s = val.strip()
    if not s:
        return True
    return " " not in s and "_" in s and "\\n" not in s and "\n" not in s


def _format_csv_field(val: str) -> str:
    if any(ch in val for ch in (",", '"', "\n", "\r")):
        return '"' + val.replace('"', '""') + '"'
    return val


def _split_csv_physical_records(text: str) -> list[str]:
    """CSV metnini satır sonlarını bayt-bayt koruyarak kayıt satırlarına böler."""
    records: list[str] = []
    buf: list[str] = []
    in_quotes = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch == '"':
            if in_quotes and i + 1 < n and text[i + 1] == '"':
                buf.append('"')
                i += 2
                continue
            in_quotes = not in_quotes
        elif ch == "\n" and not in_quotes:
            records.append("".join(buf))
            buf = []
        i += 1
    if buf:
        records.append("".join(buf))
    return records


def extract_localization(raw: bytes) -> list[TextEntry]:
    text = raw.decode("utf-8")
    entries: list[TextEntry] = []
    seen_keys: dict[str, int] = {}
    records = _split_csv_physical_records(text)
    for idx, rec in enumerate(records[1:], start=1):
        parsed = next(csv.reader(io.StringIO(rec)), None)
        if not parsed or len(parsed) < 2:
            continue
        row_key = parsed[0].strip()
        if not row_key or row_key in _LOC_SKIP_KEYS:
            continue
        us_val = parsed[1]
        if _is_sprite_name(us_val):
            continue
        masked, codes = encode_codes(us_val)
        if not _has_visible_text(masked):
            continue
        count = seen_keys.get(row_key, 0)
        seen_keys[row_key] = count + 1
        full_key = f"localization.txt#{row_key}" if count == 0 else f"localization.txt#{row_key}#{count}"
        entries.append(
            TextEntry(
                key=full_key,
                index=idx,
                source=masked,
                codes=codes,
                context=f"Localization.txt ({row_key})",
            )
        )
    return entries


def inject_localization(raw: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return raw
    prefix = "localization.txt#"
    relevant = {k: v for k, v in translations.items() if k.startswith(prefix)}
    if not relevant:
        return raw

    text = raw.decode("utf-8")
    records = _split_csv_physical_records(text)
    if not records:
        return raw

    changed = False
    out_records = [records[0]]
    seen_keys: dict[str, int] = {}
    used_keys: set[str] = set()

    for rec in records[1:]:
        parsed = next(csv.reader(io.StringIO(rec)), None)
        if not parsed or len(parsed) < 2:
            out_records.append(rec)
            continue
        row_key = parsed[0].strip()
        if not row_key or row_key in _LOC_SKIP_KEYS or _is_sprite_name(parsed[1]):
            out_records.append(rec)
            continue
        count = seen_keys.get(row_key, 0)
        seen_keys[row_key] = count + 1
        full_key = f"localization.txt#{row_key}" if count == 0 else f"localization.txt#{row_key}#{count}"

        if full_key not in relevant:
            out_records.append(rec)
            continue

        used_keys.add(full_key)
        orig_us = parsed[1]
        masked, codes = encode_codes(orig_us)
        tr = relevant[full_key]
        if tr == masked:
            out_records.append(rec)
            continue

        restored = decode_codes(full_key, masked, tr, codes)
        if restored == orig_us:
            out_records.append(rec)
            continue

        # Hem English(US) hem English(UK) sütunlarını güncelle; diğer sütunları koru
        nl = "\r\n" if rec.endswith("\r\n") else ("\n" if rec.endswith("\n") else "")
        parsed[1] = restored
        if len(parsed) > 2:
            parsed[2] = restored
        out_records.append(",".join(_format_csv_field(c) for c in parsed) + nl)
        changed = True

    unknown = set(relevant) - used_keys
    if unknown:
        u = sorted(unknown)[0]
        raise FormatError(f"Bilinmeyen Localization.txt anahtarı: {u}", key=u)

    if not changed:
        return raw
    return "".join(out_records).encode("utf-8")
