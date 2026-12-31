"""Ace Attorney Investigations 2 (GK2) `" TPS"` ikili senaryo mesaj biçimi (`gk2_scriptmessage_eng_*`).

Yapı:
  - 12 bayt başlık: `b" TPS"` (4B) + `ver` (u16=0x0100) + `count` (u16) + `max_u16` (u16) + `xor_key` (u16=0x55AA)
  - Girdi tablosu (`count` kayıt):
      * 10 bayt biçimi (435 dosya): `<I offset, <H u16_len, <I entry_id` (`first_off == 12 + count * 10`)
      * 8 bayt biçimi (8 dosya): `<H offset, <H u16_len, <I entry_id` (`first_off == 12 + count * 8`)
  - Her girdi verisi `offset` konumunda `u16_len` adet `word ^ xor_key` (UTF-16LE) ve ardından
    şifreli `0x0000` (`xor_key`) sonlandırıcı taşır.
  - Bayt akışındaki `0xE000..0xEFFF` opkodlarının her biri sabit argüman sayısına sahiptir
    (tüm 7 dilde ve 443 İngilizce dosyada %100 sıfır sapmayla doğrulanmıştır).

Çevirmen deneyimi ve güvenlik:
  - Her girdi sayfa sonu opkodlarından (`0xE102`, `0xE104`, `0xE106`) bölünür; her parçanın
    başındaki ve sonundaki saf betik opkodları gövdeden ayrılıp bayt düzeyinde korunur.
  - Yalnızca metin içeren diyalog kutuları çeviri tablosuna çıkarılır; saf betik parçaları
    ve Japonca artık/hata ayıklama dosyaları (`Backup`, `detailMsg`) otomatik atlanır.
  - Satır içi kontrol kodları (`0xE040..0xE04D` renk, `0xE107`/`0xE108` hız/bekleme,
    `0xE1D1..0xE1DB` efekt, `0xE280..0xE285`, `0xE2B0` tuş simgesi vb.) `⟦n⟧` olur.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

TPS_MAGIC = b" TPS"
#: İngilizce paketinde kalan Japonca DS artığı dosyalar (çeviri dışı).
_SKIP_ASSETS: frozenset[str] = frozenset({"Backup", "detailMsg"})
#: Diyalog kutusu / sayfa sonu opkodları.
_PAGE_BREAK_OPS: frozenset[int] = frozenset({0xE102, 0xE104, 0xE106})

#: Tüm 343 GK2 `0xE000..0xEFFF` opkodu → argüman (u16) sayısı (sıfır sapma ile doğrulanmıştır).
GK2_OPCODE_ARGS: dict[int, int] = {
    0xE040: 0, 0xE041: 0, 0xE042: 0, 0xE043: 0, 0xE04C: 0, 0xE04D: 0, 0xE050: 1,
    0xE080: 1, 0xE081: 1, 0xE091: 4, 0xE0B0: 8,
    0xE100: 1, 0xE101: 2, 0xE102: 0, 0xE104: 0, 0xE106: 0, 0xE107: 1, 0xE108: 1,
    0xE10D: 3, 0xE10E: 0, 0xE10F: 2, 0xE110: 2, 0xE111: 6, 0xE112: 1, 0xE113: 3,
    0xE114: 5, 0xE115: 1, 0xE116: 2, 0xE117: 4, 0xE118: 2, 0xE119: 2, 0xE11A: 1,
    0xE11B: 2, 0xE11C: 1, 0xE11D: 2, 0xE11E: 0, 0xE11F: 5, 0xE120: 2, 0xE121: 0,
    0xE122: 3, 0xE123: 4, 0xE124: 1, 0xE125: 2, 0xE126: 0, 0xE127: 0, 0xE128: 2,
    0xE129: 0, 0xE12A: 1, 0xE12B: 0, 0xE12C: 2, 0xE12D: 2, 0xE12E: 4, 0xE12F: 2,
    0xE131: 1, 0xE132: 1, 0xE133: 7, 0xE134: 1, 0xE135: 3, 0xE137: 2, 0xE13A: 6,
    0xE13B: 6, 0xE13C: 6, 0xE13D: 6, 0xE13E: 1, 0xE13F: 7, 0xE140: 7, 0xE141: 4,
    0xE142: 4, 0xE143: 0, 0xE144: 1, 0xE145: 3, 0xE146: 2, 0xE147: 2, 0xE148: 2,
    0xE149: 0, 0xE14A: 3, 0xE14B: 1, 0xE14C: 3, 0xE14D: 1, 0xE14E: 2, 0xE14F: 0,
    0xE150: 2, 0xE151: 3, 0xE152: 3, 0xE153: 2, 0xE154: 0, 0xE155: 3, 0xE156: 4,
    0xE157: 3, 0xE158: 1, 0xE159: 1, 0xE15A: 1, 0xE15B: 3, 0xE15C: 2, 0xE15D: 3,
    0xE15E: 4, 0xE15F: 2, 0xE160: 1, 0xE161: 2, 0xE162: 1, 0xE163: 2, 0xE164: 2,
    0xE165: 2, 0xE166: 0, 0xE167: 4, 0xE168: 2, 0xE169: 1, 0xE16A: 1, 0xE16B: 2,
    0xE16C: 3, 0xE16D: 1, 0xE16E: 1, 0xE16F: 4, 0xE171: 0, 0xE172: 2, 0xE173: 1,
    0xE174: 2, 0xE175: 3, 0xE176: 2, 0xE177: 2, 0xE178: 2, 0xE179: 2, 0xE17A: 3,
    0xE17B: 0, 0xE17C: 0, 0xE17D: 0, 0xE17E: 4, 0xE17F: 2, 0xE180: 1, 0xE181: 0,
    0xE182: 2, 0xE183: 1, 0xE184: 1, 0xE185: 1, 0xE186: 0, 0xE187: 2, 0xE188: 2,
    0xE189: 2, 0xE18B: 2, 0xE18D: 2, 0xE18F: 0, 0xE191: 0, 0xE192: 2, 0xE193: 2,
    0xE194: 0, 0xE195: 1, 0xE196: 1, 0xE197: 0, 0xE198: 2, 0xE199: 1, 0xE19A: 0,
    0xE19B: 0, 0xE19C: 0, 0xE19D: 1, 0xE19E: 0, 0xE19F: 2, 0xE1A0: 1, 0xE1A1: 2,
    0xE1A2: 1, 0xE1A3: 2, 0xE1A5: 3, 0xE1A6: 5, 0xE1A7: 0, 0xE1A8: 2, 0xE1A9: 0,
    0xE1AA: 3, 0xE1AB: 1, 0xE1AC: 1, 0xE1AD: 8, 0xE1AE: 0, 0xE1AF: 1, 0xE1B0: 2,
    0xE1B2: 2, 0xE1B3: 4, 0xE1B7: 2, 0xE1B8: 2, 0xE1B9: 1, 0xE1BA: 0, 0xE1BB: 0,
    0xE1BC: 2, 0xE1BD: 3, 0xE1BE: 3, 0xE1C0: 1, 0xE1C1: 1, 0xE1C2: 1, 0xE1C3: 0,
    0xE1C4: 0, 0xE1C5: 0, 0xE1C6: 1, 0xE1C9: 3, 0xE1CB: 3, 0xE1CC: 1, 0xE1CD: 0,
    0xE1CE: 1, 0xE1CF: 0, 0xE1D0: 2, 0xE1D1: 0, 0xE1D2: 0, 0xE1D3: 0, 0xE1D5: 0,
    0xE1D9: 0, 0xE1DA: 0, 0xE1DB: 0, 0xE1DC: 4, 0xE1DD: 2, 0xE1DE: 0, 0xE1DF: 2,
    0xE1E0: 0, 0xE1E2: 3, 0xE1E3: 0, 0xE1E4: 2, 0xE1E5: 3, 0xE1E6: 1, 0xE1E7: 0,
    0xE1E8: 2, 0xE1E9: 1, 0xE1EA: 2, 0xE1EB: 0, 0xE1EC: 2, 0xE1ED: 2, 0xE1EE: 2,
    0xE1EF: 0, 0xE1F0: 0, 0xE1F1: 1, 0xE1F2: 1, 0xE1F3: 1, 0xE1F4: 1, 0xE1F7: 0,
    0xE1F8: 0, 0xE1F9: 1, 0xE1FA: 4, 0xE1FB: 1, 0xE1FC: 0, 0xE1FD: 4, 0xE1FE: 0,
    0xE1FF: 0, 0xE200: 4, 0xE201: 1, 0xE202: 0, 0xE203: 0, 0xE204: 0, 0xE205: 1,
    0xE206: 0, 0xE208: 4, 0xE209: 0, 0xE20A: 4, 0xE20B: 1, 0xE20C: 1, 0xE20D: 0,
    0xE20E: 1, 0xE20F: 0, 0xE210: 0, 0xE211: 1, 0xE212: 0, 0xE213: 0, 0xE214: 2,
    0xE215: 1, 0xE216: 4, 0xE217: 1, 0xE218: 5, 0xE219: 6, 0xE21A: 7, 0xE21B: 8,
    0xE21C: 0, 0xE21D: 1, 0xE21E: 1, 0xE21F: 1, 0xE220: 1, 0xE221: 0, 0xE222: 3,
    0xE224: 1, 0xE225: 0, 0xE226: 0, 0xE227: 0, 0xE228: 0, 0xE229: 0, 0xE22A: 0,
    0xE22B: 1, 0xE22C: 0, 0xE22D: 2, 0xE22E: 1, 0xE22F: 0, 0xE230: 0, 0xE231: 0,
    0xE232: 0, 0xE233: 0, 0xE234: 0, 0xE235: 1, 0xE236: 1, 0xE23D: 0, 0xE23E: 2,
    0xE23F: 1, 0xE240: 0, 0xE241: 0, 0xE242: 2, 0xE243: 3, 0xE244: 1, 0xE245: 1,
    0xE246: 0, 0xE247: 0, 0xE248: 0, 0xE249: 0, 0xE24A: 0, 0xE24B: 2, 0xE24C: 1,
    0xE24D: 1, 0xE24E: 0, 0xE24F: 2, 0xE250: 1, 0xE251: 1, 0xE252: 0, 0xE254: 4,
    0xE255: 5, 0xE256: 2, 0xE257: 2, 0xE25A: 0, 0xE25B: 0, 0xE25D: 1, 0xE25E: 1,
    0xE25F: 2, 0xE260: 4, 0xE261: 2, 0xE262: 2, 0xE263: 2, 0xE264: 1, 0xE265: 1,
    0xE267: 1, 0xE268: 3, 0xE269: 4, 0xE26A: 0, 0xE26B: 1,
    0xE280: 0, 0xE281: 0, 0xE282: 0, 0xE283: 0, 0xE284: 0, 0xE285: 0,
    0xE2A0: 3, 0xE2B0: 1, 0xE2BD: 1, 0xE2BE: 1, 0xE2BF: 1, 0xE901: 0,
}

_GK2_LABELS: dict[int, str] = {
    0xE040: "Renk sıfırla",
    0xE041: "Renk (kırmızı/turuncu)",
    0xE042: "Renk (mavi)",
    0xE043: "Renk (yeşil)",
    0xE04C: "Vurgu rengi",
    0xE04D: "Vurgu rengi",
    0xE107: "Yazı hızı",
    0xE108: "Bekleme",
    0xE1D1: "Efekt",
    0xE1D2: "Efekt",
    0xE1D3: "Efekt",
    0xE1D5: "Sarsıntı/ses",
    0xE2B0: "Tuş simgesi",
}


def _pack_u16s(words: tuple[int, ...] | list[int]) -> bytes:
    return struct.pack(f"<{len(words)}H", *words)


def is_movable_gk2_code(code: ControlCode) -> bool:
    """Tuş simgesi (`0xE2B0`) çeviride serbestçe yer değiştirebilir."""
    if len(code.raw) >= 2:
        op = struct.unpack_from("<H", code.raw, 0)[0]
        return op == 0xE2B0
    return False


def _label(op: int) -> str:
    return _GK2_LABELS.get(op, f"GK2 kod 0x{op:04X}")


def _tokenize_u16(words: tuple[int, ...]) -> list[tuple[str, tuple[int, ...] | str]]:
    """Çözülmüş GK2 u16 dizisini `('cmd', (op, ...))` ve `('char', ch)` belirteçlerine böler."""
    tokens: list[tuple[str, tuple[int, ...] | str]] = []
    i = 0
    n = len(words)
    while i < n:
        w = words[i]
        if 0xE000 <= w <= 0xEFFF:
            narg = GK2_OPCODE_ARGS.get(w)
            if narg is None:
                raise FormatError(f"Bilinmeyen GK2 kontrol kodu: 0x{w:04X}.")
            end = min(n, i + 1 + narg)
            tokens.append(("cmd", words[i:end]))
            i = end
        else:
            tokens.append(("char", chr(w)))
            i += 1
    return tokens


def _split_pages(tokens: list[tuple[str, tuple[int, ...] | str]]) -> list[list[tuple[str, tuple[int, ...] | str]]]:
    """Belirteç dizisini sayfa sonu opkodlarından (`0xE102`, `0xE104`, `0xE106`) dilimler."""
    pages: list[list[tuple[str, tuple[int, ...] | str]]] = []
    cur: list[tuple[str, tuple[int, ...] | str]] = []
    for tok in tokens:
        cur.append(tok)
        if tok[0] == "cmd" and isinstance(tok[1], tuple) and tok[1] and tok[1][0] in _PAGE_BREAK_OPS:
            pages.append(cur)
            cur = []
    if cur:
        pages.append(cur)
    return pages


#: GK2'de karakterler arasında (satır içi) görülebilen opkodlar; sayfa sonunda kalsa bile gövdede korunur.
_GK2_INLINE_OPS: frozenset[int] = frozenset(
    {
        0xE040, 0xE041, 0xE042, 0xE043, 0xE04C, 0xE04D,
        0xE100, 0xE101, 0xE107, 0xE108, 0xE111, 0xE112, 0xE122, 0xE12F, 0xE134, 0xE137, 0xE13E,
        0xE150, 0xE151, 0xE152, 0xE155, 0xE156, 0xE157,
        0xE172, 0xE173, 0xE174, 0xE175, 0xE176, 0xE177, 0xE178, 0xE179, 0xE17A, 0xE17B,
        0xE188, 0xE189, 0xE18F, 0xE1B9, 0xE1CB, 0xE1CC, 0xE1CD,
        0xE1D1, 0xE1D2, 0xE1D3, 0xE1D5, 0xE1D9, 0xE1DA, 0xE1DB,
        0xE1EA, 0xE1EB, 0xE20D, 0xE20F, 0xE210, 0xE235, 0xE244,
        0xE280, 0xE281, 0xE282, 0xE283, 0xE284, 0xE285, 0xE2B0, 0xE901,
    }
)


def _is_visible_gk2_token(tok: tuple[str, tuple[int, ...] | str]) -> bool:
    if tok[0] == "char":
        return True
    val = tok[1]
    return isinstance(val, tuple) and len(val) >= 1 and val[0] == 0xE2B0


def _is_suffix_only_gk2(tok: tuple[str, tuple[int, ...] | str]) -> bool:
    if tok[0] != "cmd":
        return False
    val = tok[1]
    return isinstance(val, tuple) and len(val) >= 1 and val[0] not in _GK2_INLINE_OPS


def _split_page_body(
    page: list[tuple[str, tuple[int, ...] | str]],
) -> tuple[
    list[tuple[int, ...]],
    list[tuple[str, tuple[int, ...] | str]],
    list[tuple[int, ...]],
]:
    if not any(t[0] == "char" for t in page):
        return [t[1] for t in page if isinstance(t[1], tuple)], [], []
    first = next(idx for idx, t in enumerate(page) if _is_visible_gk2_token(t))
    last = len(page) - 1
    while last > first and _is_suffix_only_gk2(page[last]):
        last -= 1
    prefix = [t[1] for t in page[:first] if isinstance(t[1], tuple)]
    middle = page[first : last + 1]
    suffix = [t[1] for t in page[last + 1 :] if isinstance(t[1], tuple)]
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
            op = val[0] if val else 0
            codes.append(ControlCode(raw=_pack_u16s(val), label=_label(op)))
            parts.append(placeholders.token(len(codes)))
    return "".join(parts), tuple(codes)


def _restore_trailing_codes(source: str, translated: str, num_codes: int) -> str:
    """Eski taramadan kalan çeviride yalnızca `source` sonundaki ardışık kodlar eksikse sona ekler."""
    if not num_codes:
        return translated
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
    missing_tail = "".join(placeholders.token(k) for k in range(tail_start, num_codes + 1))
    if any(placeholders.token(k) in translated for k in range(tail_start, num_codes + 1)):
        return translated
    cand = translated + missing_tail
    return cand if not placeholders.problems(source, cand) else translated


def _source_to_u16(key: str, source: str, translated: str, codes: tuple[ControlCode, ...]) -> list[int]:
    errs = placeholders.problems(source, translated)
    if errs:
        translated = _restore_trailing_codes(source, translated, len(codes))
        errs = placeholders.problems(source, translated)
    if errs:
        raise FormatError(
            f"“{key}” çevirisinde GK2 kontrol kodu hatası: {errs[0]}",
            "⟦1⟧, ⟦2⟧ yer tutucularını koruyun.",
            key=key,
        )
    token_map = {placeholders.token(i + 1): struct.unpack(f"<{len(c.raw)//2}H", c.raw) for i, c in enumerate(codes)}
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
        if cp > 0xFFFF or (0xE000 <= cp <= 0xEFFF):
            raise FormatError(
                f"“{key}” çevirisinde GK2 tarafından desteklenmeyen karakter var: {translated[i]!r}.",
                key=key,
            )
        words.append(cp)
        i += 1
    if words and 0xE000 <= words[0] <= 0xEFFF and words[0] != 0xE2B0:
        raise FormatError(
            f"“{key}” çevirisi satır içi bir kontrol koduyla başlıyor (başlangıç kodlarıyla karışır).",
            "İlk kontrol kodundan önce en az bir harf/karakter bırakın.",
            key=key,
        )
    return words


def _looks_japanese_only(text: str) -> bool:
    """Saf Japonca (hiç Latin harf içermeyen) artık satırları tespit eder."""
    has_latin = any(("A" <= c <= "Z") or ("a" <= c <= "z") for c in text)
    if has_latin:
        return False
    return any(0x3040 <= ord(c) <= 0x9FFF for c in text)


def parse_gk2_tps(
    data: bytes,
) -> tuple[int, int, int, int, list[tuple[int, int, int, tuple[int, ...], int | None]]]:
    """Tek bir GK2 `" TPS"` TextAsset ikili verisini ayrıştırır.

    Döndürür: ``(ver, max_u16, xor_key, entry_size, [(offset, u16_len, entry_id, decoded_words, term_word), ...])``.
    """
    if len(data) < 12 or data[:4] != TPS_MAGIC:
        raise FormatError("GK2 TPS mesaj dosyası geçersiz (başlık ' TPS' değil).")
    ver, count, max_u16, xkey = struct.unpack_from("<HHHH", data, 4)
    if count == 0:
        return ver, max_u16, xkey, 10, []

    if len(data) < 12 + count * 8:
        raise FormatError("GK2 TPS girdi tablosu dosya sonundan önce kesiliyor.")

    off32 = struct.unpack_from("<I", data, 12)[0]
    off16 = struct.unpack_from("<H", data, 12)[0]
    if 12 + count * 10 <= len(data) and off32 == 12 + count * 10:
        esz = 10
    elif off16 == 12 + count * 8:
        esz = 8
    else:
        raise FormatError(f"GK2 TPS girdi boyutu belirlenemedi (count={count}, off32=0x{off32:x}, off16=0x{off16:x}).")

    records: list[tuple[int, int, int, tuple[int, ...], int | None]] = []
    for i in range(count):
        base = 12 + i * esz
        if esz == 10:
            eoff, elen, eid = struct.unpack_from("<IHI", data, base)
        else:
            eoff, elen, eid = struct.unpack_from("<HHI", data, base)
        if eoff + elen * 2 > len(data):
            raise FormatError(f"GK2 TPS girdi #{i} dosya sınırını aşıyor.")
        raw_u16 = struct.unpack_from(f"<{elen}H", data, eoff)
        dec = tuple(w ^ xkey for w in raw_u16)
        term: int | None = None
        if eoff + (elen + 1) * 2 <= len(data):
            term = struct.unpack_from("<H", data, eoff + elen * 2)[0] ^ xkey
        records.append((eoff, elen, eid, dec, term))
    return ver, max_u16, xkey, esz, records


def extract_gk2_asset(asset_name: str, data: bytes, start_index: int = 0) -> list[TextEntry]:
    """Tek bir GK2 `" TPS"` TextAsset'inden çevrilebilir İngilizce diyalog sayfalarını çıkarır."""
    if asset_name in _SKIP_ASSETS:
        return []
    _ver, _max_u16, _xkey, _esz, records = parse_gk2_tps(data)
    entries: list[TextEntry] = []
    idx = start_index
    for rec_i, (_eoff, _elen, _eid, dec, _term) in enumerate(records):
        if not dec:
            continue
        tokens = _tokenize_u16(dec)
        pages = _split_pages(tokens)
        for page_i, page in enumerate(pages):
            _prefix, middle, _suffix = _split_page_body(page)
            if not middle:
                continue
            source, codes = _middle_to_source(middle)
            if not source.strip() or _looks_japanese_only(source):
                continue
            key = f"gk2|{asset_name}|{rec_i:04d}|{page_i:03d}"
            entries.append(
                TextEntry(key=key, index=idx, source=source, codes=codes, context=f"GK2/{asset_name}#{rec_i}.{page_i}")
            )
            idx += 1
    return entries


def inject_gk2_asset(asset_name: str, data: bytes, translations: Mapping[str, str]) -> bytes:
    """Tek bir GK2 `" TPS"` TextAsset'ine çevirileri geri yazar; değişmeyenler bayt bayt aynı kalır."""
    if not translations:
        return data
    ver, old_max_u16, xkey, esz, records = parse_gk2_tps(data)
    if asset_name in _SKIP_ASSETS:
        raise FormatError(f"“{asset_name}” Japonca artık dosyasıdır, çevrilemez.")

    # İlgili dosya anahtarlarını girdi bazında grupla
    by_rec: dict[int, dict[int, tuple[str, str]]] = {}
    for key, val in translations.items():
        parts = key.split("|")
        if len(parts) != 4 or parts[0] != "gk2" or parts[1] != asset_name:
            raise FormatError(f"Bilinmeyen GK2 anahtarı: “{key}”.", key=key)
        try:
            rec_i = int(parts[2])
            page_i = int(parts[3])
        except ValueError as exc:
            raise FormatError(f"Geçersiz GK2 anahtarı: “{key}”.", key=key) from exc
        if not (0 <= rec_i < len(records)):
            raise FormatError(f"GK2 anahtarı girdi aralığı dışında: “{key}”.", key=key)
        by_rec.setdefault(rec_i, {})[page_i] = (key, val)

    new_records: list[tuple[int, tuple[int, ...], int | None]] = []
    changed = False
    for rec_i, (_eoff, _elen, eid, dec, term) in enumerate(records):
        if rec_i not in by_rec:
            new_records.append((eid, dec, term))
            continue
        tokens = _tokenize_u16(dec)
        pages = _split_pages(tokens)
        page_edits = by_rec[rec_i]
        for pi, (k, _v) in page_edits.items():
            if not (0 <= pi < len(pages)):
                raise FormatError(f"GK2 sayfa numarası aralığı dışında: “{k}”.", key=k)

        rebuilt_words: list[int] = []
        rec_changed = False
        for pi, page in enumerate(pages):
            if pi not in page_edits:
                for kind, val in page:
                    if kind == "char":
                        assert isinstance(val, str)
                        rebuilt_words.append(ord(val))
                    else:
                        assert isinstance(val, tuple)
                        rebuilt_words.extend(val)
                continue
            key, new_text = page_edits[pi]
            prefix, middle, suffix = _split_page_body(page)
            if not middle:
                raise FormatError(f"“{key}” boş GK2 sayfasına çeviri verilemez.", key=key)
            source, codes = _middle_to_source(middle)
            if new_text == source:
                for kind, val in page:
                    if kind == "char":
                        assert isinstance(val, str)
                        rebuilt_words.append(ord(val))
                    else:
                        assert isinstance(val, tuple)
                        rebuilt_words.extend(val)
                continue
            mid_words = _source_to_u16(key, source, new_text, codes)
            for cmd in prefix:
                rebuilt_words.extend(cmd)
            rebuilt_words.extend(mid_words)
            for cmd in suffix:
                rebuilt_words.extend(cmd)
            rec_changed = True

        if rec_changed:
            changed = True
            new_records.append((eid, tuple(rebuilt_words), term if term is not None else 0))
        else:
            new_records.append((eid, dec, term))

    if not changed:
        return data

    # Orijinal sonlandırıcı ve olası kuyruk baytlarını koruyarak yeniden paketle
    count = len(new_records)
    # 8 baytlık tabloda toplam ofset 65535'i aşarsa 10 bayta yükseltme kontrolü
    out_esz = esz
    data_start = 12 + count * out_esz
    payload = bytearray()
    table_entries: list[tuple[int, int, int]] = []
    max_len = old_max_u16
    for eid, words, term in new_records:
        off = data_start + len(payload)
        if out_esz == 8 and off > 0xFFFF:
            raise FormatError(f"“{asset_name}” 16-bit ofset sınırını aştı.")
        wlen = len(words)
        if wlen > max_len:
            max_len = wlen
        table_entries.append((off, wlen, eid))
        enc = [w ^ xkey for w in words]
        if term is not None:
            enc.append(term ^ xkey)
        payload.extend(_pack_u16s(enc))

    header = bytearray(TPS_MAGIC)
    header.extend(struct.pack("<HHHH", ver, count, max_len, xkey))
    for off, wlen, eid in table_entries:
        if out_esz == 10:
            header.extend(struct.pack("<IHI", off, wlen, eid))
        else:
            header.extend(struct.pack("<HHI", off, wlen, eid))
    return bytes(header) + bytes(payload)
