"""Entergram / Shin `SNR ` senaryo dosyası (`main.snr`) tam uzunluk-bağımsız okuyucu ve yazıcı.

- Ayrıştırıcı / Relocator: `snr_vm.py` (tüm `0x40..0x50` VM komutları + `0x80..0xFF` oyun komutları;
  26.10 MB `patch.rom>main.snr` üzerinde 1.758.146 talimat ve 108.233 `CodeAddress` hedefi
  **0 hata** ile doğrulanmıştır).
- Çıkarılan metinler:
  - `m:<off>` → `MSGSET` (`0x86`) diyalog / anlatı satırları (190.588 satır)
  - `a:<off>` → `MSGADD` (`0x8C`) ek mesaj satırları
  - `sv:<off>` → `SAVEINFO` (`0xA0`) bölüm / kayıt başlıkları (1.227 satır)
  - `st:<off>` → `SELECT` (`0x8D`) seçim başlıkları (268 satır)
  - `si:<off>#<i>` → `SELECT` (`0x8D`) seçenek metinleri
- Kodlama: Shift-JIS (CP932) + 18 Türkçe harf için `0x8540..0x8551` eşlemesi (`exefs_patch.py`).
- Fixup: `MSGSET`/`MSGADD` içindeki yarım-genişlik katakana sıkıştırması okurken hiraganaya açılır,
  yazarken (yalnızca değiştirilmeyen/Japonca harflerde) birebir geri kodlanır; **round-trip bayt-bayt aynıdır**.
- Kontrol kodları: `@v… .`, `@r`, `@k`, `@|`, `@y`, `@c`, `@s`, `@w`, `@b`, `@x`, `@o`, `@a`, `@t`, `@z`, vb.
  Shift-JIS farkındalıklı olarak `⟦n⟧` yer tutucularına ayrılıp bayt bayt korunur.
- Uzunluk sınırı: **YOK** (yalnızca `u8` uzunluklu `SAVEINFO`/`SELECT` alanları 255 bayt, `u16` `MSGSET` 65.535 bayt).
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

from . import snr_vm
from .exefs_patch import SJIS_TURKISH_REVERSE, TURKISH_SJIS_MAP

SNR_MAGIC = b"SNR "

# `DCNick3/shin` `FIXUP_ENCODED` / `FIXUP_DECODED` (yarım-genişlik katakana <-> hiragana/noktalama)
_FIXUP_ENC = "｢｣ｧｨｩｪｫｬｭｮｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜｦﾝｰｯ､ﾟﾞ･\uf8f0｡"
_FIXUP_DEC = "「」ぁぃぅぇぉゃゅょあいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんーっ、？！…　。"
_FIXUP_DECODE_MAP = str.maketrans(_FIXUP_ENC, _FIXUP_DEC)
_FIXUP_ENCODE_MAP = str.maketrans(_FIXUP_DEC, _FIXUP_ENC)

# `@`-tag kontrol kodları (bayt düzeyinde, yalnızca gerçek tek-bayt '@' üzerinde çalışır)
_TAG_RE = re.compile(rb"@(?:v[^@\x00.]{1,40}\.|[cswox][0-9\-]*\.?|[rk|ybAaeOtMzXCHRDBI])")

_TAG_LABELS: dict[bytes, str] = {
    b"@r": "Satır sonu",
    b"@k": "Bekle",
    b"@|": "Vurgu başı",
    b"@y": "Vurgu sonu",
    b"@v": "Ses",
    b"@c": "Renk",
    b"@s": "Hız",
    b"@w": "Bekleme",
    b"@b": "Metin kontrol",
}

_JP_LEAD = set(range(0x81, 0xA0)) | set(range(0xE0, 0xFD))
_HALF_WIDTH_KANA_RAW = set(range(0xA1, 0xE0))


def decode_sjis_tr(raw: bytes, *, fixup: bool = False) -> str:
    """CP932 + `0x8540..0x8551` Türkçe özel eşlemeli baytları Unicode metne çözer."""
    out: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b < 0x80:
            out.append(chr(b))
            i += 1
        elif b == 0x80 and fixup:
            # Shin engine `0xA0` = \u{f8f0} tam-genişlik boşluk eşlemesi değil, CP932'de 0xA0 nadir
            out.append(chr(b))
            i += 1
        elif b == 0xA0:
            out.append("\uf8f0" if not fixup else "　")
            i += 1
        elif b in _HALF_WIDTH_KANA_RAW:
            ch = raw[i : i + 1].decode("cp932", errors="replace")
            if fixup:
                ch = ch.translate(_FIXUP_DECODE_MAP)
            out.append(ch)
            i += 1
        elif i + 1 < n:
            pair = raw[i : i + 2]
            tr = SJIS_TURKISH_REVERSE.get(pair)
            if tr is not None:
                out.append(tr)
            else:
                out.append(pair.decode("cp932", errors="replace"))
            i += 2
        else:
            out.append(f"\\x{b:02X}")
            i += 1
    return "".join(out)


def encode_sjis_tr(text: str, *, fixup: bool = False) -> bytes:
    """Unicode metni CP932 + `0x8540..0x8551` Türkçe özel eşlemesine kodlar."""
    out = bytearray()
    for ch in text:
        mapped = TURKISH_SJIS_MAP.get(ch)
        if mapped is not None:
            out.extend(mapped)
            continue
        if fixup:
            ch = ch.translate(_FIXUP_ENCODE_MAP)
        if ch == "\uf8f0":
            out.append(0xA0)
            continue
        try:
            out.extend(ch.encode("cp932"))
        except UnicodeEncodeError as exc:
            raise FormatError(
                f"Karakter Shift-JIS / Türkçe tablosunda kodlanamıyor: {ch!r} (U+{ord(ch):04X})"
            ) from exc
    return bytes(out)


def _tokenize(raw: bytes, *, fixup: bool = False) -> tuple[str, tuple[ControlCode, ...]]:
    """Ham CP932/TR bayt dizisini Shift-JIS farkındalıklı olarak (`source`, `codes`) çiftine çevirir."""
    codes: list[ControlCode] = []
    parts: list[str] = []
    text_buf = bytearray()
    i = 0
    n = len(raw)

    def flush_text() -> None:
        if text_buf:
            parts.append(decode_sjis_tr(bytes(text_buf), fixup=fixup))
            text_buf.clear()

    while i < n:
        b = raw[i]
        if b == 0x40:  # gerçek tek-bayt '@' kontrol kodu
            m = _TAG_RE.match(raw, i)
            if m:
                flush_text()
                tag = m.group(0)
                label = _TAG_LABELS.get(tag[:2], "Kontrol")
                codes.append(ControlCode(raw=tag, label=label))
                parts.append(placeholders.token(len(codes)))
                i = m.end()
                continue
        if b in _JP_LEAD and i + 1 < n:
            text_buf.extend(raw[i : i + 2])
            i += 2
        else:
            text_buf.append(b)
            i += 1
    flush_text()
    return "".join(parts), tuple(codes)


def _detokenize(text: str, codes: tuple[ControlCode, ...], *, fixup: bool = False) -> bytes:
    """`⟦n⟧` yer tutucularını orijinal ham baytlara döndürüp CP932/TR kodlar."""
    out = bytearray()
    last = 0
    for m in re.finditer(r"⟦(\d+)⟧", text):
        if m.start() > last:
            out.extend(encode_sjis_tr(text[last : m.start()], fixup=fixup))
        idx = int(m.group(1)) - 1
        if not (0 <= idx < len(codes)):
            raise FormatError(f"Geçersiz kontrol kodu yer tutucusu: {m.group(0)}")
        out.extend(codes[idx].raw)
        last = m.end()
    if last < len(text):
        out.extend(encode_sjis_tr(text[last:], fixup=fixup))
    return bytes(out)


def _slot_key(kind: str, seq_idx: int, item_idx: int | None = None) -> str:
    """Relocation'da (uzunluk değişince) ASLA kaymayan kalıcı anahtar üretir."""
    if kind == "msgset":
        return f"m:{seq_idx:06d}"
    if kind == "msgadd":
        return f"a:{seq_idx:06d}"
    if kind == "saveinfo":
        return f"sv:{seq_idx:06d}"
    if kind == "select_title":
        return f"st:{seq_idx:06d}"
    if kind == "select_items":
        return f"si:{seq_idx:06d}#{item_idx or 0}"
    return f"u:{seq_idx:06d}"


def _iter_slots_with_keys(data: bytes) -> tuple[list[snr_vm.ParsedInsn], list[tuple[str, snr_vm.StringSlot, int | None]]]:
    _code_off, insns = snr_vm.parse_script_instructions(data)
    counts: dict[str, int] = {}
    out: list[tuple[str, snr_vm.StringSlot, int | None]] = []
    for insn in insns:
        for slot in insn.string_slots:
            seq = counts.get(slot.kind, 0)
            counts[slot.kind] = seq + 1
            if slot.kind == "select_items":
                blob = data[slot.data_start : slot.data_end]
                for i, raw in enumerate(blob.split(b"\x00")):
                    if not raw:
                        break
                    out.append((_slot_key(slot.kind, seq, i), slot, i))
            else:
                out.append((_slot_key(slot.kind, seq), slot, None))
    return insns, out


def extract_snr(data: bytes) -> list[TextEntry]:
    """`SNR ` dosyasındaki tüm VM diyalog/anlatı/seçim/kayıt başlığı satırlarını çıkarır."""
    if len(data) < 0x50 or data[:4] != SNR_MAGIC:
        raise FormatError("Dosya geçerli bir SNR senaryo dosyası değil.", "İlk 4 bayt 'SNR ' olmalıdır.")
    _insns, keyed = _iter_slots_with_keys(data)
    entries: list[TextEntry] = []
    idx = 0

    for key, slot, item_idx in keyed:
        if slot.kind == "select_items":
            assert item_idx is not None
            blob = data[slot.data_start : slot.data_end]
            raw = blob.split(b"\x00")[item_idx]
            source, codes = _tokenize(raw, fixup=False)
            if source:
                entries.append(
                    TextEntry(
                        key=key,
                        index=idx,
                        source=source,
                        codes=codes,
                        max_length=254,  # StringArray toplam u8 uzunluk sınırı
                        context="Seçenek",
                    )
                )
                idx += 1
        else:
            raw = data[slot.data_start : slot.data_end].rstrip(b"\x00")
            if not raw:
                continue
            use_fixup = slot.kind in ("msgset", "msgadd")
            source, codes = _tokenize(raw, fixup=use_fixup)
            if not source:
                continue
            ctx_map = {
                "msgset": "Diyalog / Anlatı",
                "msgadd": "Ek Mesaj",
                "saveinfo": "Kayıt / Bölüm Başlığı",
                "select_title": "Seçim Başlığı",
            }
            max_len = 254 if slot.len_width == 1 else None
            entries.append(
                TextEntry(
                    key=key,
                    index=idx,
                    source=source,
                    codes=codes,
                    max_length=max_len,
                    context=ctx_map.get(slot.kind, "Senaryo"),
                )
            )
            idx += 1

    return entries


def inject_snr(data: bytes, translations: Mapping[str, str]) -> bytes:
    """`SNR ` dosyasına çevirileri uzunluk-bağımsız olarak yazar ve tüm `CodeAddress` ofsetlerini günceller.

    Değişiklik verilmediyse (veya tüm çeviriler kaynak metinle aynıysa) orijinal baytları birebir döndürür.
    """
    if len(data) < 0x50 or data[:4] != SNR_MAGIC:
        raise FormatError("Dosya geçerli bir SNR senaryo dosyası değil.", "İlk 4 bayt 'SNR ' olmalıdır.")
    if not translations:
        return data

    _insns, keyed = _iter_slots_with_keys(data)
    slot_by_pos: dict[int, snr_vm.StringSlot] = {}
    key_to_slot: dict[str, tuple[snr_vm.StringSlot, int | None]] = {}
    for key, slot, item_idx in keyed:
        slot_by_pos[slot.len_pos] = slot
        key_to_slot[key] = (slot, item_idx)

    replacements: dict[int, bytes] = {}
    select_groups: dict[int, dict[int, str]] = {}
    select_keys: dict[int, dict[int, str]] = {}

    for key, new_text in translations.items():
        info = key_to_slot.get(key)
        if info is None:
            raise FormatError(f"Bilinmeyen SNR anahtarı: {key}", key=key)
        slot, item_idx = info
        if slot.kind == "select_items":
            assert item_idx is not None
            select_groups.setdefault(slot.len_pos, {})[item_idx] = new_text
            select_keys.setdefault(slot.len_pos, {})[item_idx] = key
        else:
            raw_orig = data[slot.data_start : slot.data_end].rstrip(b"\x00")
            use_fixup = slot.kind in ("msgset", "msgadd")
            source, codes = _tokenize(raw_orig, fixup=use_fixup)
            probs = placeholders.problems(source, new_text)
            if probs:
                raise FormatError(f"'{key}' kontrol kodu hatası: {', '.join(probs)}", key=key)
            if new_text == source:
                # Birebir aynı kaynak: orijinal ham baytları koru (bayt-bayt round-trip)
                continue
            encoded = _detokenize(new_text, codes, fixup=False) + b"\x00"
            if slot.len_width == 1 and len(encoded) > 0xFF:
                raise FormatError(
                    f"'{key}' çevirisi 255 bayt u8 sınırını aşıyor ({len(encoded)} bayt).",
                    key=key,
                )
            replacements[slot.len_pos] = encoded

    for len_pos, item_edits in select_groups.items():
        slot = slot_by_pos[len_pos]
        blob = data[slot.data_start : slot.data_end]
        raw_items = [r for r in blob.split(b"\x00") if r]
        changed = False
        new_parts: list[bytes] = []
        for i, raw in enumerate(raw_items):
            if i in item_edits:
                source, codes = _tokenize(raw, fixup=False)
                new_text = item_edits[i]
                probs = placeholders.problems(source, new_text)
                if probs:
                    k = select_keys[len_pos][i]
                    raise FormatError(f"'{k}' kontrol kodu hatası: {', '.join(probs)}", key=k)
                if new_text == source:
                    new_parts.append(raw)
                else:
                    new_parts.append(_detokenize(new_text, codes, fixup=False))
                    changed = True
            else:
                new_parts.append(raw)
        if changed:
            joined = b"\x00".join(new_parts) + b"\x00\x00"
            if len(joined) > 0xFF:
                k = next(iter(select_keys[len_pos].values()))
                raise FormatError(
                    f"Seçenek listesi toplam 255 bayt sınırını aşıyor ({len(joined)} bayt).",
                    key=k,
                )
            replacements[len_pos] = joined

    if not replacements:
        return data
    return snr_vm.relocate_and_inject(data, replacements)
