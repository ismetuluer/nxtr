"""Ace Attorney Investigations 1 (GK1) ikili senaryo mesaj biçimi (`gk1_scriptmessage_eng_*`).

Yapı (küçük uçlu `u32` akışı):
  - `u32 count`
  - `count` × 16 baytlık girdi başlığı: `(u32 f0, u32 f1, u32 f2, u32 word_len)`
  - Ardından her girdi için `word_len` adet `u32`:
      * Normal karakterler: Unicode kod noktası (`0x0A` = satır sonu, `0x20..0xFFFE`).
      * Kontrol kodları: `0x00FFFFFF`, ardından `opcode` (`u32`) ve `GK1_OPCODE_ARGS[opcode]` adet argüman (`u32`).

Çevirmen deneyimini temiz ve güvenli tutmak için her girdide metnin başındaki ve sonundaki
yalnızca kontrol kodu dizileri gövdeden ayrılıp ham biçimde saklanır; yalnızca metnin içindeki
satır içi kodlar `⟦1⟧`, `⟦2⟧`… yer tutucusu olarak sunulur ve geri yazılırken aynen korunur.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

CMD_MARKER = 0x00FFFFFF
#: GK1 0x00FFFFFF opkodları → argüman (u32) sayısı (tüm 294 dosyada %100 doğrulanmıştır).
GK1_OPCODE_ARGS: dict[int, int] = {
    0x02: 1,  # Renk (0=beyaz, 1=kırmızı, 2=mavi, 3=yeşil)
    0x03: 1,  # Mesaj/sayfa sonu
    0x04: 1,  # Otomatik ilerleme / son
    0x05: 1,  # Bekleme (kare)
    0x07: 1,  # Hizalama / ortalama
    0x08: 2,  # Konuşmacı / animasyon
    0x09: 2,  # Konuşma efekti / sarsıntı
    0x0A: 1,  # Metin hızı
    0x0B: 1,  # Ses / duraklama
    0x0E: 4,  # Ekran / ses olayı
    0x0F: 9,  # Özel sahne komutu
    0x10: 3,  # Ses efekti / müzik
    0x11: 14,  # Özel radyo / anons efekti
    0x14: 1,  # Sahne olayı
    0x15: 1,  # Sahne olayı
    0x16: 1,  # Sarsıntı / hız
    0x17: 4,  # Kamera / efekt
    0x18: 3,  # Özel efekt
    0x19: 1,  # Vurgu
    0x1B: 0,  # Kapatma / temizleme
    0x1D: 1,  # Özel işaretçi / kaydırma
    0x1F: 1,  # Ses / efekt
    0x20: 1,  # Duraklama / ses
    0x21: 2,  # Telsiz / ses filtresi başı
    0x22: 2,  # Telsiz / ses filtresi sonu
    0x25: 3,  # Efekt
    0x26: 1,  # Bayrak / olay
    0x27: 1,  # Bayrak / olay
    0x29: 1,  # Tuş simgesi (serbest taşınabilir)
}

_GK1_LABELS: dict[int, str] = {
    0x02: "Renk",
    0x03: "Mesaj sonu",
    0x04: "Otomatik geçiş",
    0x05: "Bekleme",
    0x07: "Hizalama",
    0x08: "Karakter/ifade",
    0x09: "Efekt",
    0x0A: "Yazı hızı",
    0x0B: "Ses/duraklama",
    0x21: "Filtre başı",
    0x22: "Filtre sonu",
    0x29: "Tuş simgesi",
}


def _pack_u32s(words: tuple[int, ...] | list[int]) -> bytes:
    return struct.pack(f"<{len(words)}I", *words)


def _code_label(op: int) -> str:
    return _GK1_LABELS.get(op, f"GK1 kod 0x{op:02X}")


def is_movable_gk1_code(code: ControlCode) -> bool:
    """Tuş simgesi (`0x29`) çeviride serbestçe yer değiştirebilir."""
    if len(code.raw) >= 8:
        marker, op = struct.unpack_from("<II", code.raw, 0)
        return marker == CMD_MARKER and op == 0x29
    return False


def _tokenize_entry(words: tuple[int, ...]) -> list[tuple[str, tuple[int, ...] | str]]:
    """u32 dizisini `('cmd', (0xFFFFFF, op, ...))` ve `('char', ch)` belirteçlerine böler."""
    tokens: list[tuple[str, tuple[int, ...] | str]] = []
    i = 0
    n = len(words)
    while i < n:
        v = words[i]
        if v == CMD_MARKER:
            if i + 1 >= n:
                tokens.append(("cmd", (v,)))
                break
            op = words[i + 1]
            narg = GK1_OPCODE_ARGS.get(op)
            if narg is None:
                raise FormatError(f"Bilinmeyen GK1 kontrol kodu: 0x{op:02X}.")
            end = min(n, i + 2 + narg)
            tokens.append(("cmd", words[i:end]))
            i = end
        else:
            if v > 0x10FFFF:
                raise FormatError(f"Geçersiz GK1 karakter değeri: 0x{v:X}.")
            tokens.append(("char", chr(v)))
            i += 1
    return tokens


#: Yalnızca mesaj sonunda duran ve metin gövdesinin içinde hiç geçmeyen sonlandırıcı opkodlar.
_GK1_SUFFIX_ONLY_OPS: frozenset[int] = frozenset({0x03, 0x04, 0x14})


def _is_visible_gk1_token(tok: tuple[str, tuple[int, ...] | str]) -> bool:
    if tok[0] == "char":
        return True
    val = tok[1]
    return isinstance(val, tuple) and len(val) >= 2 and val[0] == CMD_MARKER and val[1] == 0x29


def _is_suffix_only_gk1(tok: tuple[str, tuple[int, ...] | str]) -> bool:
    if tok[0] != "cmd":
        return False
    val = tok[1]
    return isinstance(val, tuple) and len(val) >= 2 and val[0] == CMD_MARKER and val[1] in _GK1_SUFFIX_ONLY_OPS


def _split_body(tokens: list[tuple[str, tuple[int, ...] | str]]) -> tuple[
    list[tuple[int, ...]],
    list[tuple[str, tuple[int, ...] | str]],
    list[tuple[int, ...]],
]:
    """Baştaki görünmez kodları ve sondaki saf mesaj sonu kodlarını ayırır; gövdeyi döndürür.

    Tuş simgeleri (`0x29`) baştan kırpılmaz; metin içinde de geçebilen satır içi kodlar
    (renk, bekleme, efekt vb.) sondan kırpılmaz ki çeviri veya doğrulama sonunda kalsalar da
    bire bir geri okunabilsinler.
    """
    if not any(t[0] == "char" for t in tokens):
        return [t[1] for t in tokens if isinstance(t[1], tuple)], [], []
    first = next(idx for idx, t in enumerate(tokens) if _is_visible_gk1_token(t))
    last = len(tokens) - 1
    while last > first and _is_suffix_only_gk1(tokens[last]):
        last -= 1
    prefix = [t[1] for t in tokens[:first] if isinstance(t[1], tuple)]
    middle = tokens[first : last + 1]
    suffix = [t[1] for t in tokens[last + 1 :] if isinstance(t[1], tuple)]
    return prefix, middle, suffix


def _middle_to_source(middle: list[tuple[str, tuple[int, ...] | str]]) -> tuple[str, tuple[ControlCode, ...]]:
    parts: list[str] = []
    codes: list[ControlCode] = []
    for kind, val in middle:
        if kind == "char":
            assert isinstance(val, str)
            parts.append(val)
        else:
            assert isinstance(val, tuple)
            op = val[1] if len(val) >= 2 else 0
            codes.append(ControlCode(raw=_pack_u32s(val), label=_code_label(op)))
            parts.append(placeholders.token(len(codes)))
    return "".join(parts), tuple(codes)


def _restore_trailing_codes(source: str, translated: str, num_codes: int) -> str:
    """Eski taramadan kalan çeviride yalnızca `source` sonundaki ardışık kodlar eksikse sona ekler."""
    if not num_codes:
        return translated
    # source'un en sonundaki ardışık yer tutucu bloğunu bul (ör. ⟦3⟧⟦4⟧)
    tail_start = num_codes + 1
    rem = source
    for k in range(num_codes, 0, -1):
        tok = placeholders.token(k)
        if rem.endswith(tok):
            rem = rem[: -len(tok)]
            tail_start = k
        else:
            break
    if tail_start > num_codes:
        return translated
    # translated içinde tail_start..num_codes yoksa ve baştaki 1..tail_start-1 tamamsa sona ekle
    missing_tail = "".join(placeholders.token(k) for k in range(tail_start, num_codes + 1))
    if any(placeholders.token(k) in translated for k in range(tail_start, num_codes + 1)):
        return translated
    cand = translated + missing_tail
    return cand if not placeholders.problems(source, cand) else translated


def _source_to_words(key: str, source: str, translated: str, codes: tuple[ControlCode, ...]) -> list[int]:
    errs = placeholders.problems(source, translated)
    if errs:
        translated = _restore_trailing_codes(source, translated, len(codes))
        errs = placeholders.problems(source, translated)
    if errs:
        raise FormatError(
            f"“{key}” çevirisinde GK1 kontrol kodu hatası: {errs[0]}",
            "⟦1⟧, ⟦2⟧ yer tutucularını koruyun.",
            key=key,
        )
    # Yer tutucuları sırasıyla çöz (serbest yer değiştirme dahil)
    token_map = {placeholders.token(i + 1): struct.unpack(f"<{len(c.raw)//4}I", c.raw) for i, c in enumerate(codes)}
    words: list[int] = []
    i = 0
    n = len(translated)
    while i < n:
        if translated[i] == "⟦":
            end = translated.find("⟧", i + 1)
            if end != -1:
                tok = translated[i : end + 1]
                if tok in token_map:
                    words.extend(token_map[tok])
                    i = end + 1
                    continue
        cp = ord(translated[i])
        if cp == CMD_MARKER or cp > 0xFFFF:
            raise FormatError(
                f"“{key}” çevirisinde GK1 tarafından desteklenmeyen karakter var: {translated[i]!r}.",
                key=key,
            )
        words.append(cp)
        i += 1
    if words and words[0] == CMD_MARKER and (len(words) < 2 or words[1] != 0x29):
        raise FormatError(
            f"“{key}” çevirisi satır içi bir kontrol koduyla başlıyor (başlangıç kodlarıyla karışır).",
            "İlk kontrol kodundan önce en az bir harf/karakter bırakın.",
            key=key,
        )
    return words


def parse_gk1_binary(data: bytes) -> tuple[list[tuple[int, int, int, int]], list[tuple[int, ...]]]:
    """Tek bir GK1 TextAsset ikili verisini ayrıştırır."""
    if len(data) < 4 or len(data) % 4 != 0:
        raise FormatError("GK1 mesaj dosyası 4 bayt hizalı değil veya çok kısa.")
    u32s = struct.unpack(f"<{len(data)//4}I", data)
    count = u32s[0]
    header_words = 1 + count * 4
    if len(u32s) < header_words:
        raise FormatError("GK1 mesaj dosyası başlığı eksik.")
    metas: list[tuple[int, int, int, int]] = []
    chunks: list[tuple[int, ...]] = []
    cur = header_words
    for i in range(count):
        f0, f1, f2, wlen = u32s[1 + i * 4 : 1 + (i + 1) * 4]
        if cur + wlen > len(u32s):
            raise FormatError(f"GK1 girdi #{i} dosya sınırını aşıyor.")
        metas.append((f0, f1, f2, wlen))
        chunks.append(u32s[cur : cur + wlen])
        cur += wlen
    if cur != len(u32s):
        raise FormatError("GK1 mesaj dosyasında beklenmeyen artakalan bayt var.")
    return metas, chunks


def extract_gk1_asset(asset_name: str, data: bytes, start_index: int = 0) -> list[TextEntry]:
    """Tek bir GK1 TextAsset'inden çevrilebilir metin girdilerini çıkarır."""
    metas, chunks = parse_gk1_binary(data)
    entries: list[TextEntry] = []
    idx = start_index
    for i, (_meta, words) in enumerate(zip(metas, chunks, strict=True)):
        tokens = _tokenize_entry(words)
        _prefix, middle, _suffix = _split_body(tokens)
        if not middle:
            continue
        source, codes = _middle_to_source(middle)
        if not source.strip():
            continue
        key = f"gk1|{asset_name}|{i:04d}"
        entries.append(TextEntry(key=key, index=idx, source=source, codes=codes, context=f"GK1/{asset_name}#{i}"))
        idx += 1
    return entries


def inject_gk1_asset(asset_name: str, data: bytes, translations: Mapping[str, str]) -> bytes:
    """Tek bir GK1 TextAsset'ine çevirileri geri yazar; değişmeyenler bayt bayt aynı kalır."""
    metas, chunks = parse_gk1_binary(data)
    new_metas: list[tuple[int, int, int, int]] = []
    new_chunks: list[tuple[int, ...]] = []
    changed = False

    for i, (meta, words) in enumerate(zip(metas, chunks, strict=True)):
        key = f"gk1|{asset_name}|{i:04d}"
        if key not in translations:
            new_metas.append(meta)
            new_chunks.append(words)
            continue
        tokens = _tokenize_entry(words)
        prefix, middle, suffix = _split_body(tokens)
        if not middle:
            raise FormatError(f"“{key}” boş GK1 girdisine çeviri verilemez.", key=key)
        source, codes = _middle_to_source(middle)
        new_text = translations[key]
        if new_text == source:
            new_metas.append(meta)
            new_chunks.append(words)
            continue
        mid_words = _source_to_words(key, source, new_text, codes)
        rebuilt: list[int] = []
        for cmd in prefix:
            rebuilt.extend(cmd)
        rebuilt.extend(mid_words)
        for cmd in suffix:
            rebuilt.extend(cmd)
        f0, f1, f2, _old_len = meta
        new_metas.append((f0, f1, f2, len(rebuilt)))
        new_chunks.append(tuple(rebuilt))
        changed = True

    if not changed:
        return data

    out_words: list[int] = [len(new_metas)]
    for f0, f1, f2, wlen in new_metas:
        out_words.extend((f0, f1, f2, wlen))
    for chunk in new_chunks:
        out_words.extend(chunk)
    return _pack_u32s(out_words)
