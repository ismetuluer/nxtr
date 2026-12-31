"""Unity Localization StringTable (`localization-string-tables-english(en)_*`) ve
`Data/resources.assets` `English` sistem diyalog TextAsset'i okuyucu/yazıcısı.

- `FontTable_en` (7 font varlık adı) bilerek dışlanır: çevrilirse oyunun tüm yazı tipleri bozulur.
- `SharedTableData` (`localization-assets-shared_*`) `collect_context` ile toplanarak okunur
  anahtar adları sağlanır.
- TextMeshPro etiketleri (`<color=…>`, `<b>`, `<align=…>`, `<sprite …>`) ve `{0}` değişkenleri
  `nxceviri.core.translate.markup` ile `⟦n⟧` yer tutucularına çevrilir; serbest ve eşli kodlar bildirilir.
- `Data/resources.assets` içindeki `English` TextAsset'i (`SYS_DLG_*`, `DIALOG_*`, `APP_QUIT_DIALOG_MSG`,
  20 sistem diyalog satırı) `\r\n` satır sonlarını ve düz `\n` kodlarını bayt düzeyinde koruyarak çevrilir.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from nxceviri.core.formats.base import Context, ControlCode, FormatError, TextEntry
from nxceviri.core.translate import markup, placeholders

_TAG_RE = re.compile(r"</?[A-Za-z#][^<>\n]{0,200}>")
_MOVABLE_RE = re.compile(r"<sprite[\s=>]|\{[A-Za-z0-9_]", re.IGNORECASE)
_SINGLE_TAGS = frozenset({"sprite", "br", "page"})
_SKIP_TABLES = frozenset({"FontTable_en", "FontTable"})
_SHARED_KEY = "aai_shared_tables"
_LITERAL_NL = "\\n"

_SIMPLE_TAGS = {
    "b": "Kalın",
    "i": "İtalik",
    "u": "Altı çizili",
    "s": "Üstü çizili",
    "color": "Renk",
    "size": "Yazı boyutu",
    "font": "Yazı tipi",
    "align": "Hizalama",
    "mark": "Vurgu",
    "style": "Stil",
}


def _tag_label(tag: str) -> str:
    if tag == _LITERAL_NL:
        return "Satır sonu"
    if tag.startswith("{"):
        return f"Değişken {tag}" if len(tag) <= 40 else "Değişken"
    m = re.match(r"<(/?)([A-Za-z#]+)", tag)
    if not m:
        return f"Etiket {tag}"
    closing, name = m.group(1) == "/", m.group(2).lower()
    if name == "sprite":
        return "Simge (sprite)"
    if name == "br":
        return "Satır sonu"
    base = _SIMPLE_TAGS.get(name)
    if base is None:
        return f"Etiket <{'/' if closing else ''}{name}>"
    return f"{base} sonu" if closing else f"{base} başı"


def is_movable_loc_code(code: ControlCode) -> bool:
    text = code.raw.decode("utf-8", errors="ignore")
    return _MOVABLE_RE.match(text) is not None


def paired_loc_code(code: ControlCode) -> tuple[str, str] | None:
    return markup.tag_pair(code.raw, single=_SINGLE_TAGS)


def collect_shared_context(env: Any) -> dict[object, object]:
    """`SharedTableData` MonoBehaviour'larından `{tablo_adi: {m_Id: m_Key}}` sözlüğü toplar."""
    shared: dict[str, dict[int, str]] = {}
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        if not getattr(obj.assets_file, "_enable_type_tree", True):
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if not isinstance(tree, dict):
            continue
        col = tree.get("m_TableCollectionName")
        entries = tree.get("m_Entries")
        if isinstance(col, str) and isinstance(entries, list):
            shared[col] = {
                int(e["m_Id"]): str(e["m_Key"])
                for e in entries
                if isinstance(e, dict) and "m_Id" in e and "m_Key" in e
            }
    return {_SHARED_KEY: shared} if shared else {}


def _is_string_table(tree: dict[str, Any]) -> bool:
    data = tree.get("m_TableData")
    loc = tree.get("m_LocaleId")
    return (
        isinstance(data, list)
        and isinstance(loc, dict)
        and isinstance(tree.get("m_Name"), str)
        and all(isinstance(e, dict) and "m_Id" in e and isinstance(e.get("m_Localized"), str) for e in data)
    )


def extract_string_tables(env: Any, context: Context | None = None) -> list[TextEntry]:
    """Bir Unity Localization bundle'ındaki çevrilebilir İngilizce StringTable satırlarını çıkarır."""
    shared_map: Mapping[str, Mapping[int, str]] = {}
    if context and isinstance(context.get(_SHARED_KEY), Mapping):
        shared_map = context[_SHARED_KEY]  # type: ignore[assignment]

    tables: list[tuple[str, int, dict[str, Any]]] = []
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        if not getattr(obj.assets_file, "_enable_type_tree", True):
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if not isinstance(tree, dict) or not _is_string_table(tree):
            continue
        tname = str(tree["m_Name"])
        if tname in _SKIP_TABLES:
            continue
        tables.append((tname, int(obj.path_id), tree))
    tables.sort(key=lambda item: (item[0], item[1]))

    entries: list[TextEntry] = []
    idx = 0
    for tname, path_id, tree in tables:
        col_name = tname[:-3] if tname.endswith("_en") else tname
        key_lookup = shared_map.get(col_name, {})
        for row in tree["m_TableData"]:
            val = str(row["m_Localized"])
            if not val:
                continue
            row_id = int(row["m_Id"])
            key = f"loc|{tname}|{row_id}"
            human = key_lookup.get(row_id, str(row_id))
            src, codes = markup.tokenize(val, _TAG_RE, _tag_label, plural=False)
            entries.append(TextEntry(key=key, index=idx, source=src, codes=codes, context=f"{col_name}/{human}"))
            idx += 1
    return entries


def inject_string_tables(env: Any, translations: Mapping[str, str]) -> bool:
    """Unity Localization bundle'ındaki StringTable satırlarını günceller; değişiklik varsa True."""
    if not translations:
        return False

    known_tables: dict[str, tuple[Any, dict[str, Any]]] = {}
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        if not getattr(obj.assets_file, "_enable_type_tree", True):
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if not isinstance(tree, dict) or not _is_string_table(tree):
            continue
        tname = str(tree["m_Name"])
        if tname in _SKIP_TABLES:
            continue
        known_tables[tname] = (obj, tree)

    # Bilinmeyen anahtar kontrolü
    valid_keys: set[str] = set()
    for tname, (_obj, tree) in known_tables.items():
        for row in tree["m_TableData"]:
            if row["m_Localized"]:
                valid_keys.add(f"loc|{tname}|{int(row['m_Id'])}")
    for k in translations:
        if k not in valid_keys:
            raise FormatError(f"Bilinmeyen yerelleştirme anahtarı: “{k}”.", key=k)

    any_changed = False
    for tname, (obj, tree) in known_tables.items():
        table_changed = False
        for row in tree["m_TableData"]:
            val = str(row["m_Localized"])
            if not val:
                continue
            key = f"loc|{tname}|{int(row['m_Id'])}"
            if key not in translations:
                continue
            src, codes = markup.tokenize(val, _TAG_RE, _tag_label, plural=False)
            new_disp = translations[key]
            errs = placeholders.problems(src, new_disp)
            if errs:
                raise FormatError(
                    f"“{key}” çevirisinde kontrol kodu hatası: {errs[0]}",
                    "⟦1⟧, ⟦2⟧ yer tutucularını koruyun.",
                    key=key,
                )
            restored = markup.detokenize(new_disp, codes)
            if restored != val:
                row["m_Localized"] = restored
                table_changed = True
        if table_changed:
            obj.save_typetree(tree)
            any_changed = True
    return any_changed


# --- Data/resources.assets -> `English` TextAsset (KEY=VALUE sistem diyalogları) ---


def extract_resources_english(env: Any) -> list[TextEntry]:
    """`Data/resources.assets` içindeki `English` sistem diyalog TextAsset'ini çıkarır."""
    entries: list[TextEntry] = []
    idx = 0
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        if getattr(d, "m_Name", "") != "English":
            continue
        raw = d.m_Script
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "surrogateescape")
        text = raw.decode("utf-8")
        for line in text.splitlines():
            k, sep, val = line.partition("=")
            if not sep or not k or not val:
                continue
            key = f"res|English|{k}"
            src, codes = markup.tokenize(val, _TAG_RE, _tag_label, literals=(_LITERAL_NL,), plural=False)
            entries.append(TextEntry(key=key, index=idx, source=src, codes=codes, context=f"resources/English/{k}"))
            idx += 1
        break
    return entries


def inject_resources_english(env: Any, translations: Mapping[str, str]) -> bool:
    """`Data/resources.assets` içindeki `English` TextAsset'ine çevirileri yazar."""
    if not translations:
        return False
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        if getattr(d, "m_Name", "") != "English":
            continue
        raw = d.m_Script
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "surrogateescape")
        text = raw.decode("utf-8")
        eol = "\r\n" if "\r\n" in text else "\n"
        trailing_eol = text.endswith(eol)
        lines = text.splitlines()
        valid_keys = {f"res|English|{line.partition('=')[0]}" for line in lines if "=" in line}
        for k in translations:
            if k not in valid_keys:
                raise FormatError(f"Bilinmeyen resources/English anahtarı: “{k}”.", key=k)

        changed = False
        new_lines: list[str] = []
        for line in lines:
            k, sep, val = line.partition("=")
            key = f"res|English|{k}"
            if not sep or key not in translations:
                new_lines.append(line)
                continue
            src, codes = markup.tokenize(val, _TAG_RE, _tag_label, literals=(_LITERAL_NL,), plural=False)
            new_disp = translations[key]
            if "\n" in new_disp or "\r" in new_disp:
                raise FormatError(
                    f"“{key}” satırında gerçek satır sonu kullanılamaz; satır sonu için ⟦n⟧ belirtecini kullanın.",
                    key=key,
                )
            errs = placeholders.problems(src, new_disp)
            if errs:
                raise FormatError(
                    f"“{key}” çevirisinde kontrol kodu hatası: {errs[0]}",
                    "⟦1⟧, ⟦2⟧ yer tutucularını koruyun.",
                    key=key,
                )
            restored = markup.detokenize(new_disp, codes)
            if restored != val:
                changed = True
            new_lines.append(f"{k}={restored}")

        if not changed:
            return False
        out_text = eol.join(new_lines) + (eol if trailing_eol else "")
        d.m_Script = out_text
        d.save()
        return True
    raise FormatError("Data/resources.assets içinde 'English' metin varlığı bulunamadı.")
