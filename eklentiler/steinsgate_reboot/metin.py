"""STEINS;GATE RE:BOOT PSB v3 metin çıkarıcı ve yazıcı (`Psb.string_refs` + `psb.replace_strings`).

Desteklenen üyeler:
- `scenario_info.psb.m>*.ks`: `scenes[si].texts[ti][1][1][1]` (İngilizce diyalog; konuşmacı adı korunur)
- `config_info.psb.m>text`: 80 sistem/iletişim kutusu dizgisi (`[1]` İngilizce)
- `config_info.psb.m>flowdata`: `lang[i].labels[0]` ve `descs[0]` (akış şeması düğümleri)
- `config_info.psb.m>maildata`: `mid.subject[1]` ve `mid.body[1]` (e-postalar)
- `config_info.psb.m>maildoc`: `[i].text[1]` (RaiNet vb. e-posta belgeleri)
- `config_info.psb.m>mailex`: `debug_mails[i].body[1]` ve `subject[1]`
- `config_info.psb.m>phone_master`: `contacts_name_list[i].names[1]` ve `wallpapers[i].names[1]`
- `config_info.psb.m>tips`: `language[1].tips_list[i].{name,ruby,ctgr,note}`

PSB dizge tablosu tekilleştirilmiştir: her benzersiz dizge dizini bir kez çıkarılır ve
`psb.replace_strings` ile kök ağaca dokunmadan güncellenir. Metin dışı bir alanda (kimlik, Japonca
konuşmacı adı vb.) paylaşılan dizge indeksleri asla değiştirilmez.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from nxceviri.core.archives import psb
from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

_TIPS_RE = re.compile(r"(<tips,\d+,)([^<>]*)(>)")
_SCENARIO_SINGLE_RE = re.compile(r"%p")
_TEXT_CODE_RE = re.compile(r"%C|\$\{[A-Za-z0-9_]+\}")
_MAIL_CODE_RE = re.compile(r"</[de]>")

CONFIG_TEXT_MEMBERS: frozenset[str] = frozenset(
    {
        "text",
        "flowdata",
        "maildata",
        "maildoc",
        "mailex",
        "phone_master",
        "tips",
    }
)


def _encode_codes(text: str, mode: str) -> tuple[str, list[ControlCode]]:
    codes: list[ControlCode] = []

    def add_code(raw_str: str, label: str) -> str:
        codes.append(ControlCode(raw=raw_str.encode("utf-8"), label=label))
        return placeholders.token(len(codes))

    if mode == "scenario":
        out_parts: list[str] = []
        pos = 0
        for m in _TIPS_RE.finditer(text):
            before = text[pos : m.start()]
            out_parts.append(_SCENARIO_SINGLE_RE.sub(lambda sm: add_code(sm.group(0), "Duraklama"), before))
            open_tok = add_code(m.group(1), "TIPS bağlantısı (başlangıç)")
            inner = _SCENARIO_SINGLE_RE.sub(lambda sm: add_code(sm.group(0), "Duraklama"), m.group(2))
            close_tok = add_code(m.group(3), "TIPS bağlantısı (bitiş)")
            out_parts.append(f"{open_tok}{inner}{close_tok}")
            pos = m.end()
        tail = text[pos:]
        out_parts.append(_SCENARIO_SINGLE_RE.sub(lambda sm: add_code(sm.group(0), "Duraklama"), tail))
        return "".join(out_parts), codes

    if mode == "config_text":
        def repl_txt(m: re.Match[str]) -> str:
            s = m.group(0)
            label = "Ortalama hizalama" if s == "%C" else f"Değişken ({s})"
            return add_code(s, label)

        return _TEXT_CODE_RE.sub(repl_txt, text), codes

    if mode == "mail":
        def repl_mail(m: re.Match[str]) -> str:
            s = m.group(0)
            label = "E-posta bölme" if s == "</d>" else "E-posta silme"
            return add_code(s, label)

        return _MAIL_CODE_RE.sub(repl_mail, text), codes

    return text, codes


def _decode_codes(entry: TextEntry, translated: str) -> str:
    probs = placeholders.problems(entry.source, translated)
    if probs:
        raise FormatError(
            f"'{entry.key}' çevirisinde kontrol kodu hatası: {probs[0]}",
            key=entry.key,
        )
    if not entry.codes:
        return translated

    def repl(m: re.Match[str]) -> str:
        idx = int(m.group(1))
        if idx < 1 or idx > len(entry.codes):
            raise FormatError(f"'{entry.key}' çevirisinde geçersiz yer tutucu: {m.group(0)}", key=entry.key)
        return entry.codes[idx - 1].raw.decode("utf-8")

    return re.sub(r"⟦(\d+)⟧", repl, translated)


def classify_psb(root: Any, member_hint: str = "") -> str | None:
    low = member_hint.replace("\\", "/").rsplit(">", 1)[-1].rsplit("/", 1)[-1].lower()
    if low.endswith(".ks") or (isinstance(root, dict) and "scenes" in root and "languages" in root):
        return "scenario"
    if low == "text" or (
        isinstance(root, dict)
        and any(isinstance(k, str) and k.startswith(("DIALOG_", "YESNO_", "ERROR_")) for k in root)
    ):
        return "text"
    if low == "flowdata" or (isinstance(root, dict) and "lang" in root and "node" in root and "worldline" in root):
        return "flowdata"
    if low == "maildata" or (
        isinstance(root, dict)
        and root
        and isinstance(next(iter(root.values())), dict)
        and {"body", "id", "sender", "subject"} <= set(next(iter(root.values())).keys())
    ):
        return "maildata"
    if low == "maildoc" or (
        isinstance(root, list)
        and root
        and isinstance(root[0], dict)
        and {"key", "text"} <= set(root[0].keys())
    ):
        return "maildoc"
    if low == "mailex" or (isinstance(root, dict) and "debug_mails" in root and "attachments" in root):
        return "mailex"
    if low == "phone_master" or (isinstance(root, dict) and "contacts_name_list" in root and "wallpapers" in root):
        return "phone_master"
    if low == "tips" or (
        isinstance(root, dict)
        and isinstance(root.get("language"), list)
        and root["language"]
        and isinstance(root["language"][0], dict)
        and "tips_list" in root["language"][0]
    ):
        return "tips"
    return None


def _match_ref(kind: str, path: tuple[str | int, ...]) -> tuple[str, str, str] | None:
    """`path` İngilizce metin yuvasına denk geliyorsa `(key, code_mode, context)` döndürür."""
    if kind == "scenario":
        # ("scenes", si, "texts", ti, 1, 1, 1)
        if (
            len(path) == 7
            and path[0] == "scenes"
            and isinstance(path[1], int)
            and path[2] == "texts"
            and isinstance(path[3], int)
            and path[4] == 1
            and path[5] == 1
            and path[6] == 1
        ):
            return (f"s{path[1]}:{path[3]}", "scenario", f"Sahne {path[1]} #{path[3]}")
        return None

    if kind == "text":
        # (key, 1)
        if len(path) == 2 and isinstance(path[0], str) and path[1] == 1:
            return (f"text:{path[0]}", "config_text", path[0])
        return None

    if kind == "flowdata":
        # ("lang", i, "labels"|"descs", 0)
        if (
            len(path) == 4
            and path[0] == "lang"
            and isinstance(path[1], int)
            and path[2] in ("labels", "descs")
            and path[3] == 0
        ):
            tag = "label" if path[2] == "labels" else "desc"
            return (f"flow:{path[1]}:{tag}", "plain", f"Akış #{path[1]} ({tag})")
        return None

    if kind == "maildata":
        # (mid, "subject"|"body", 1)
        if len(path) == 3 and isinstance(path[0], str) and path[1] in ("subject", "body") and path[2] == 1:
            lbl = "E-posta konu" if path[1] == "subject" else "E-posta gövde"
            return (f"mail:{path[0]}:{path[1]}", "mail", f"{lbl} ({path[0]})")
        return None

    if kind == "maildoc":
        # (i, "text", 1)
        if len(path) == 3 and isinstance(path[0], int) and path[1] == "text" and path[2] == 1:
            return (f"maildoc:{path[0]}", "plain", f"E-posta belgesi #{path[0]}")
        return None

    if kind == "mailex":
        # ("debug_mails", i, "body"|"subject", 1)
        if (
            len(path) == 4
            and path[0] == "debug_mails"
            and isinstance(path[1], int)
            and path[2] in ("body", "subject")
            and path[3] == 1
        ):
            return (f"mailex:{path[1]}:{path[2]}", "mail", f"Ek e-posta #{path[1]} ({path[2]})")
        return None

    if kind == "phone_master":
        # ("contacts_name_list"|"wallpapers", i, "names", 1)
        if (
            len(path) == 4
            and path[0] in ("contacts_name_list", "wallpapers")
            and isinstance(path[1], int)
            and path[2] == "names"
            and path[3] == 1
        ):
            tag = "contact" if path[0] == "contacts_name_list" else "wallpaper"
            return (f"phone:{tag}:{path[1]}", "plain", f"Telefon {tag} #{path[1]}")
        return None

    if kind == "tips":
        # ("language", 1, "tips_list", i, "name"|"ruby"|"ctgr"|"note")
        if (
            len(path) == 5
            and path[0] == "language"
            and path[1] == 1
            and path[2] == "tips_list"
            and isinstance(path[3], int)
            and path[4] in ("name", "ruby", "ctgr", "note")
        ):
            return (f"tips:{path[3]}:{path[4]}", "plain", f"TIPS #{path[3]} ({path[4]})")
        return None

    return None


def _collect_entries_with_str_idx(data: bytes, member_hint: str = "") -> list[tuple[TextEntry, int, str]]:
    """`(TextEntry, str_index, orig_raw)` listesi döndürür."""
    if not psb.is_psb(data):
        raise FormatError("PSB imzası bulunamadı.")
    try:
        p = psb.Psb(data)
        root = p.root()
        refs = p.string_refs()
    except Exception as exc:
        raise FormatError(f"PSB okunamadı: {exc}") from exc

    kind = classify_psb(root, member_hint)
    if kind is None:
        return []

    # Metin dışı alanlarda kullanılan dizge indekslerini işaretle (bunları değiştirmek güvensizdir)
    non_text_indices: set[int] = set()
    matched_refs: list[tuple[tuple[str | int, ...], int, str, str, str]] = []
    for path, sidx in refs:
        m = _match_ref(kind, path)
        if m is None:
            non_text_indices.add(sidx)
        else:
            key, mode, ctx = m
            matched_refs.append((path, sidx, key, mode, ctx))

    seen_sidx: set[int] = set()
    out: list[tuple[TextEntry, int, str]] = []
    for _path, sidx, key, mode, ctx in matched_refs:
        if sidx in non_text_indices or sidx in seen_sidx:
            continue
        raw_text = p.strings[sidx]
        if not raw_text:
            continue
        seen_sidx.add(sidx)
        source, codes = _encode_codes(raw_text, mode)
        entry = TextEntry(key=key, index=len(out), source=source, codes=codes, context=ctx)
        out.append((entry, sidx, raw_text))
    return out


def extract_psb_entries(data: bytes, member_hint: str = "") -> list[TextEntry]:
    return [entry for entry, _sidx, _raw in _collect_entries_with_str_idx(data, member_hint)]


def inject_psb_translations(
    data: bytes,
    translations: Mapping[str, str],
    member_hint: str = "",
) -> bytes:
    if not translations:
        return data
    collected = _collect_entries_with_str_idx(data, member_hint)
    if not collected:
        raise FormatError("Bu PSB dosyası tanınan bir metin biçimi değil.")
    by_key = {entry.key: (entry, sidx, orig_raw) for entry, sidx, orig_raw in collected}

    unknown = [k for k in translations if k not in by_key]
    if unknown:
        raise FormatError(f"Bilinmeyen metin anahtarı: '{unknown[0]}'", key=unknown[0])

    replacements: dict[int, str] = {}
    for key, tr in translations.items():
        entry, sidx, orig_raw = by_key[key]
        new_raw = _decode_codes(entry, tr)
        if new_raw != orig_raw:
            replacements[sidx] = new_raw

    if not replacements:
        return data
    return psb.replace_strings(data, replacements)
