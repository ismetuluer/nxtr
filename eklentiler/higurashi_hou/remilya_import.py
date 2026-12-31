"""Remilya/Higurashi (`OutputLine`) Türkçe çeviri eşleştirme yardımcısı.

Bu araç, izinli olarak elde edilen `Remilya/Higurashi` (`ch1..ch10`, `output-scripts/`)
dosyalarındaki `OutputLine(NULL, "<Japonca>", NULL, "<Türkçe>", ...)` çiftlerini ayrıştırır
ve Higurashi Hou Switch `main.snr` içindeki Japonca `TextEntry` anahtarlarıyla eşleştirir.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from nxceviri.core.formats.base import TextEntry

_OUTPUT_LINE_RE = re.compile(
    r'OutputLine\(\s*NULL\s*,\s*"((?:\\.|[^"\\])*)"\s*,\s*NULL\s*,\s*"((?:\\.|[^"\\])*)"',
    re.S,
)
_TAG_SPLIT_RE = re.compile(r"((?:⟦\d+⟧)+)")
_SPEAKER_PREFIX_RE = re.compile(r"^([^⟦\s「『（(]{1,12})((?:⟦\d+⟧)+)(.+)$", re.S)
_INLINE_AT_PREFIX_RE = re.compile(r"^(@[A-Za-z0-9\-+<>\[\]\.]+)")
_PUNCT_STRIP_RE = re.compile(r"[\s\u3000「」『』（）()【】…\.\,、。，．！？!?\-ー―〜～・\"'’‘“”：:;；\uf8f0]+")


def _has_jp(text: str) -> bool:
    return any("\u3040" <= ch <= "\u9fff" or "\uff66" <= ch <= "\uff9f" for ch in text)


def normalize_jp_loose(text: str) -> str:
    """Eşleştirme için boşluk, çevreleyen tırnak ve baş/son üç noktayı temizler (!/? korunur)."""
    cleaned = re.sub(r"⟦\d+⟧", "", text)
    cleaned = cleaned.replace("\u2026", "...").replace("\u3000", "").replace(" ", "").replace("\t", "")
    cleaned = cleaned.replace("\r", "").replace("\n", "")
    cleaned = cleaned.strip("「」『』.、,・~〜")
    return cleaned


def normalize_jp_punct(text: str) -> str:
    """Noktalama, boşluk ve tilda farklarını yok sayan sadeleştirme (uzun cümle/birleşik eşleme için)."""
    cleaned = re.sub(r"⟦\d+⟧", "", text)
    out: list[str] = []
    for ch in cleaned:
        o = ord(ch)
        if 0xFF01 <= o <= 0xFF5E:
            out.append(chr(o - 0xFEE0))
        else:
            out.append(ch)
    return _PUNCT_STRIP_RE.sub("", "".join(out))


def build_jp_to_tr_indexes(script_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """`output-scripts/` altındaki tüm `.txt` dosyalarından `(exact_map, loose_map)` kurar."""
    exact, loose, _punct, _merged = build_remilya_indexes(script_root)
    return exact, loose


def build_remilya_indexes(
    script_root: Path,
    *,
    sanitize: object = None,
) -> tuple[dict[str, str], dict[str, str], dict[str, str], dict[str, str]]:
    """`output-scripts/` altındaki tüm `.txt` dosyalarından 4 katmanlı eşleme sözlüğü kurar.

    Dönüş: (`exact_map`, `loose_map`, `punct_map` [len>=6], `merged_map` [2..4 ardışık PC satırı]).
    """
    exact: dict[str, str] = {}
    loose: dict[str, str] = {}
    punct: dict[str, str] = {}
    merged: dict[str, str] = {}
    fn = sanitize if callable(sanitize) else (lambda s: s)

    for path in sorted(script_root.rglob("*.txt")):
        text = path.read_text(encoding="utf-8", errors="replace")
        pairs = parse_output_lines(text, path.name)
        pnorms = [normalize_jp_punct(pr.jp) for pr in pairs]
        trs = [str(fn(pr.tr)) for pr in pairs]
        for i, pr in enumerate(pairs):
            tr = trs[i]
            k1 = normalize_jp(pr.jp)
            if k1 and k1 not in exact:
                exact[k1] = tr
            k2 = normalize_jp_loose(pr.jp)
            if k2 and len(k2) >= 2 and k2 not in loose:
                loose[k2] = tr
            k3 = pnorms[i]
            if len(k3) >= 6 and k3 not in punct:
                punct[k3] = tr
            # Ardışık 2, 3, 4 PC satırının birleşik anahtarları (Switch tek satırda birleştirdiyse)
            for span, min_len in ((2, 8), (3, 12), (4, 16)):
                if i + span <= len(pairs) and all(pnorms[i : i + span]):
                    km = "".join(pnorms[i : i + span])
                    if len(km) >= min_len and km not in merged:
                        merged[km] = " ".join(t.strip() for t in trs[i : i + span] if t.strip())
    return exact, loose, punct, merged


def _lookup(
    seg: str,
    exact: Mapping[str, str],
    loose: Mapping[str, str] | None,
    punct: Mapping[str, str] | None = None,
    merged: Mapping[str, str] | None = None,
) -> str | None:
    # Parça başında `⟦n⟧` dışında kalan `@-` gibi ham motor kodunu koru
    at_prefix = ""
    am = _INLINE_AT_PREFIX_RE.match(seg)
    body = seg
    if am is not None:
        at_prefix = am.group(1)
        body = seg[len(at_prefix) :]
        if not _has_jp(body):
            return None

    k1 = normalize_jp(body)
    if k1 in exact:
        return at_prefix + exact[k1]
    if loose is not None:
        k2 = normalize_jp_loose(body)
        if k2 and len(k2) >= 2 and k2 in loose:
            return at_prefix + loose[k2]
    if punct is not None or merged is not None:
        k3 = normalize_jp_punct(body)
        if punct is not None and len(k3) >= 6 and k3 in punct:
            return at_prefix + punct[k3]
        if merged is not None and len(k3) >= 8 and k3 in merged:
            return at_prefix + merged[k3]
    return None


def _translate_segments(
    text: str,
    exact: Mapping[str, str],
    loose: Mapping[str, str] | None,
    punct: Mapping[str, str] | None = None,
    merged: Mapping[str, str] | None = None,
) -> str | None:
    """`⟦n⟧` yer tutucularını birebir koruyarak tüm Japonca parçaları çevirir.

    Tek bir Japonca parça bile eşleşmezse `None` döner (yarım çeviri üretilmez).
    """
    parts = _TAG_SPLIT_RE.split(text)
    jp_count = 0
    out: list[str] = []
    for part in parts:
        if not part or _TAG_SPLIT_RE.fullmatch(part) or not _has_jp(part):
            out.append(part)
            continue
        jp_count += 1
        tr = _lookup(part, exact, loose, punct, merged)
        if tr is None:
            return None
        out.append(tr)
    return "".join(out) if jp_count > 0 else None


def match_entries(
    entries: Iterable[TextEntry],
    jp_to_tr: Mapping[str, str],
    *,
    loose_map: Mapping[str, str] | None = None,
    punct_map: Mapping[str, str] | None = None,
    merged_map: Mapping[str, str] | None = None,
    speaker_map: Mapping[str, str] | None = None,
    allow_multi_segment: bool = True,
    allow_speaker_prefix: bool = True,
) -> tuple[dict[str, str], int, int]:
    """Switch `TextEntry` listesini `jp_to_tr` sözlüğüyle eşler.

    Dönüş: (`{entry_key: yeni_tr_metin}`, eşleşen_sayısı, toplam_sayısı).
    Tüm `⟦n⟧` yer tutucuları ve `@-` gibi ham motor kodları birebir korunur.
    """
    matched: dict[str, str] = {}
    total = 0
    for entry in entries:
        total += 1
        src = entry.source
        if not _has_jp(src):
            continue

        # Seçim/kayıt metinlerinde (sv/st/si) yalnızca güvenli birebir eşleşme kullan;
        # diyalogdan gelen virgülle biten kısa eşleşmeleri (ör. `レナ` -> `Rena,`) reddet.
        if entry.key.startswith(("sv:", "st:", "si:")):
            norm = normalize_jp(src)
            tr = jp_to_tr.get(norm)
            if tr and not tr.rstrip().endswith(",") and not re.search(r"⟦\d+⟧", src):
                matched[entry.key] = tr
            continue

        # 1) Birebir (baştaki/sondaki yer tutucular korunarak)
        lead_match = re.match(r"^(?:⟦\d+⟧)+", src)
        trail_match = re.search(r"(?:⟦\d+⟧)+$", src)
        lead = lead_match.group(0) if lead_match else ""
        trail = trail_match.group(0) if trail_match else ""
        mid = src[len(lead) : len(src) - len(trail) if trail else len(src)]
        if mid and not re.search(r"⟦\d+⟧", mid):
            tr = _lookup(mid, jp_to_tr, loose_map, punct_map, merged_map)
            if tr is not None:
                matched[entry.key] = f"{lead}{tr}{trail}"
                continue

        # 2) Konuşmacı öneki: `圭一⟦1⟧⟦2⟧「...」` (yalnızca gövdeyi çevir; öneki ve kodları koru)
        if allow_speaker_prefix:
            sm = _SPEAKER_PREFIX_RE.match(src)
            if sm is not None:
                spk, sep, rest = sm.group(1), sm.group(2), sm.group(3)
                if not re.search(r"⟦\d+⟧", rest):
                    tr_rest = _lookup(rest, jp_to_tr, loose_map, punct_map, merged_map)
                    if tr_rest is not None:
                        out_spk = speaker_map.get(spk, spk) if speaker_map else spk
                        matched[entry.key] = f"{out_spk}{sep}{tr_rest}"
                        continue
                elif allow_multi_segment:
                    tr_multi = _translate_segments(rest, jp_to_tr, loose_map, punct_map, merged_map)
                    if tr_multi is not None:
                        out_spk = speaker_map.get(spk, spk) if speaker_map else spk
                        matched[entry.key] = f"{out_spk}{sep}{tr_multi}"
                        continue

        # 3) Anlatım çok parçalı eşleşme (her `⟦n⟧` yerinde kalır; %100 parça eşleşmesi şart)
        if allow_multi_segment and re.search(r"⟦\d+⟧", mid):
            tr_multi = _translate_segments(src, jp_to_tr, loose_map, punct_map, merged_map)
            if tr_multi is not None:
                matched[entry.key] = tr_multi

    return matched, len(matched), total


@dataclass(frozen=True)
class RemilyaPair:
    source_file: str
    jp: str
    tr: str


def _unescape_script_str(s: str) -> str:
    return (
        s.replace('\\"', '"')
        .replace("\\n", "\n")
        .replace("\\r", "\r")
        .replace("\\\\", "\\")
    )


def normalize_jp(text: str) -> str:
    """Eşleştirme için Japonca metindeki baştaki/sondaki tam-genişlik boşluk ve kontrol etiketlerini temizler."""
    # `⟦n⟧` yer tutucularını çıkar
    cleaned = re.sub(r"⟦\d+⟧", "", text)
    return cleaned.strip(" \t\r\n\u3000")


def parse_output_lines(script_text: str, source_file: str = "") -> list[RemilyaPair]:
    """Bir `07th-mod` senaryo metninden tüm `(jp, tr)` çiftlerini çıkarır."""
    out: list[RemilyaPair] = []
    for jp_raw, tr_raw in _OUTPUT_LINE_RE.findall(script_text):
        jp = _unescape_script_str(jp_raw).strip("\r\n")
        tr = _unescape_script_str(tr_raw).strip("\r\n")
        if jp and tr:
            out.append(RemilyaPair(source_file=source_file, jp=jp, tr=tr))
    return out


def build_jp_to_tr_index(script_root: Path) -> dict[str, str]:
    """`output-scripts/` altındaki tüm `.txt` dosyalarından `norm_jp -> tr` sözlüğü kurar."""
    index: dict[str, str] = {}
    for path in sorted(script_root.rglob("*.txt")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for pair in parse_output_lines(text, path.name):
            key = normalize_jp(pair.jp)
            if key and key not in index:
                index[key] = pair.tr
    return index
