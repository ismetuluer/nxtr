"""Well Dweller (Nintendo Switch — GameMaker / Scribble) biçim eklentisi.

- Metin: RomFS `translations.ini` (10 dil bölümü; varsayılan yalnızca `[english]` — 1.493 satır)
- Kontrol kodları: Scribble etiketleri (`[delay]`, `[shake]`/`[/shake]`, `[wave]`/`[/wave]`,
  `[c_*]`, `[s_*]`, `[change_skel,...]`, `[snd_*]`, vb.), dinamik yer tutucular (`$`, `@`)
  ve satır/paragraf sonu (`~`, `~~`)
- Font: `game.win` içindeki 5 Latin font (`fnt_default`, `fnt_default2`, `fnt_default3`,
  `fnt_title`, `scribble_fallback_font`) eksik Türkçe ve şapkalı harflerle (`ğ Ğ ı İ ş Ş Î Û`;
  yedek fontta 18 harfin tamamı) dışa aktarmada yamalanır
- Grafik: `game.win` içindeki 13 yazılı sprite (`s_lang0`, kitap kapakları, posterler, pankart,
  logo) `grafik_temizleme/orijinal/` <-> `turkce/` akışıyla dışa aktarılır ve geri gömülür
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from nxceviri.core.formats.base import SOURCE_LANGUAGE, Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase
from nxceviri.core.translate import placeholders

from . import font, gmwin, resim

#: INI bölüm adı -> NXTR dil kodu eşlemesi.
_SECTION_TO_LANG: dict[str, str] = {
    "english": "en",
    "japanese": "ja",
    "german": "de",
    "french": "fr",
    "spanish": "es",
    "russian": "ru",
    "portuguese": "pt",
    "korean": "ko",
    "chinese": "zh-Hans",
    "tchinese": "zh-Hant",
}
_LANG_TO_SECTION: dict[str, str] = {v: k for k, v in _SECTION_TO_LANG.items()}

#: Kontrol kodu deseni: Scribble [etiket], paragraf sonu ~~, satır sonu ~, dinamik değişken $ ve @.
_CODE_RE = re.compile(r"\[[^\]]+\]|~~|~|\$|@")

#: Serbest taşınabilir simge etiketleri (satır içi sprite simgeleri).
_MOVABLE_SPRITE_TAGS = frozenset({"[s_currency_spark]", "[s_down_arrow]", "[s_up_arrow]"})


def _label_for_code(raw_text: str) -> str:
    if raw_text == "$":
        return "Değişken ($)"
    if raw_text == "@":
        return "Değişken (@)"
    if raw_text == "~~":
        return "Paragraf sonu"
    if raw_text == "~":
        return "Satır sonu"
    if raw_text == "[delay]":
        return "Duraklama"
    if raw_text in ("[shake]", "[/shake]"):
        return "Titreme"
    if raw_text in ("[wave]", "[/wave]"):
        return "Dalga"
    if raw_text == "[pulse]":
        return "Nabız"
    if raw_text.startswith("[c_"):
        return f"Renk ({raw_text[3:-1]})"
    if raw_text.startswith("[s_"):
        return f"Simge ({raw_text[1:-1]})"
    return f"Etiket ({raw_text[1:-1]})"


def _tokenize(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    codes: list[ControlCode] = []

    def repl(m: re.Match[str]) -> str:
        raw_str = m.group(0)
        codes.append(ControlCode(raw=raw_str.encode("utf-8"), label=_label_for_code(raw_str)))
        return placeholders.token(len(codes))

    masked = _CODE_RE.sub(repl, text)
    return masked, tuple(codes)


def _decode_ini(data: bytes) -> tuple[bool, list[str]]:
    if not data:
        raise FormatError("translations.ini dosyası boş.")
    bom = data.startswith(b"\xef\xbb\xbf")
    try:
        text = data[3:].decode("utf-8") if bom else data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FormatError("translations.ini UTF-8 olarak çözülemedi.") from exc
    return bom, text.splitlines(keepends=True)


def _parse_sections(lines: list[str]) -> dict[str, list[tuple[int, str, str, str]]]:
    """Bölüm adı -> [(satır_indeksi, benzersiz_anahtar, ham_değer, satır_sonu)]."""
    sections: dict[str, list[tuple[int, str, str, str]]] = {}
    cur_sec: str | None = None
    seen_in_sec: dict[str, int] = {}
    for idx, raw_line in enumerate(lines):
        stripped = raw_line.rstrip("\r\n")
        nl = raw_line[len(stripped) :]
        s = stripped.strip()
        if s.startswith("[") and s.endswith("]") and "=" not in s:
            cur_sec = s[1:-1].strip().lower()
            sections.setdefault(cur_sec, [])
            seen_in_sec = {}
            continue
        if cur_sec is not None and "=" in stripped:
            raw_key, val = stripped.split("=", 1)
            count = seen_in_sec.get(raw_key, 0) + 1
            seen_in_sec[raw_key] = count
            unique_key = raw_key if count == 1 else f"{raw_key}#{count}"
            sections[cur_sec].append((idx, unique_key, val, nl))
    return sections


def _target_section_for_context(context: Context | None) -> str:
    if context and SOURCE_LANGUAGE in context:
        lang = str(context[SOURCE_LANGUAGE])
        if lang in _LANG_TO_SECTION:
            return _LANG_TO_SECTION[lang]
        low = lang.lower()
        if low in _SECTION_TO_LANG:
            return low
    return "english"


class Eklenti(FormatPluginBase):
    name = "well_dweller"
    label = "Well Dweller metinleri (translations.ini)"
    candidates_only = False
    path_suffixes = (".ini",)
    unsupported_letters = ""
    font_support = (
        "game.win içindeki 5 Latin fonta (fnt_default, fnt_default2, fnt_default3, fnt_title, "
        "scribble_fallback_font) eksik Türkçe ve şapkalı harfleri (ğ Ğ ı İ ş Ş Î Û; yedek fonta "
        "18 harfin tamamı) kendi gliflerinden türeterek dışa aktarmada ekler; ç ö ü Ç Ö Ü â î û Â yerleşiktir."
    )
    graphics = GraphicsSupport(folder_name="grafik_temizleme", export=resim.export_originals)

    def detect(self, path: str, head: bytes) -> bool:
        base = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
        if base != "translations.ini":
            return False
        sample = head[3:] if head.startswith(b"\xef\xbb\xbf") else head
        return sample.lstrip().startswith(b"[english]")

    def languages(self, data: bytes) -> list[str]:
        try:
            _, lines = _decode_ini(data)
        except FormatError:
            return []
        sections = _parse_sections(lines)
        return [_SECTION_TO_LANG[s] for s in sections if s in _SECTION_TO_LANG]

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        _, lines = _decode_ini(data)
        sections = _parse_sections(lines)
        if "english" not in sections:
            raise FormatError("translations.ini içinde [english] bölümü bulunamadı.")
        sec_name = _target_section_for_context(context)
        if sec_name not in sections:
            return []
        entries: list[TextEntry] = []
        for idx, (_line_idx, key, val, _nl) in enumerate(sections[sec_name]):
            masked, codes = _tokenize(val)
            entries.append(
                TextEntry(
                    key=key,
                    index=idx,
                    source=masked,
                    codes=codes,
                    context=f"[{sec_name}]",
                )
            )
        return entries

    def movable_code(self, code: ControlCode) -> bool:
        raw = code.raw.decode("utf-8", errors="ignore")
        return raw in ("$", "@") or raw in _MOVABLE_SPRITE_TAGS

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        raw = code.raw.decode("utf-8", errors="ignore")
        if raw == "[shake]":
            return ("shake", "open")
        if raw == "[/shake]":
            return ("shake", "close")
        if raw == "[wave]":
            return ("wave", "open")
        if raw == "[/wave]":
            return ("wave", "close")
        return None

    def forbids_newline(self, key: str) -> bool:
        return True

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if not translations:
            return data
        bom, lines = _decode_ini(data)
        sections = _parse_sections(lines)
        if "english" not in sections:
            raise FormatError("translations.ini içinde [english] bölümü bulunamadı.")
        items = sections["english"]
        by_key: dict[str, tuple[int, str, str, TextEntry]] = {}
        for idx, (line_idx, key, val, nl) in enumerate(items):
            masked, codes = _tokenize(val)
            entry = TextEntry(key=key, index=idx, source=masked, codes=codes)
            by_key[key] = (line_idx, key.split("#", 1)[0], nl, entry)

        changed = False
        for key, new_text in translations.items():
            rec = by_key.get(key)
            if rec is None:
                raise FormatError(f"Bilinmeyen metin anahtarı: '{key}'", key=key)
            line_idx, raw_key, nl, entry = rec
            if "\n" in new_text or "\r" in new_text:
                raise FormatError(
                    f"'{key}' çevirisi ham satır sonu içeriyor; bu biçimde satır sonu için '~' kullanılır.",
                    key=key,
                )
            issues = placeholders.problems(entry.source, new_text)
            if issues:
                raise FormatError(f"'{key}' kontrol kodları bozuk: {issues[0]}", key=key)
            if new_text == entry.source:
                continue
            parts: list[str] = []
            for part in placeholders.split(new_text):
                if isinstance(part, int):
                    parts.append(entry.codes[part - 1].raw.decode("utf-8"))
                else:
                    parts.append(part)
            restored = "".join(parts)
            lines[line_idx] = f"{raw_key}={restored}{nl}"
            changed = True

        if not changed:
            return data
        out_bytes = "".join(lines).encode("utf-8")
        return (b"\xef\xbb\xbf" + out_bytes) if bom else out_bytes

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Iterable[str],
        game_dir: Path | None,
    ) -> Derived:
        """`game.win` içindeki 5 Latin fontu Türkçe harflerle yamar ve varsa `turkce/` görsellerini gömer."""
        gm_path: str | None = None
        for f in files:
            if f.replace("\\", "/").rsplit("/", 1)[-1].lower() == "game.win":
                gm_path = f
                break
        if gm_path is None:
            return Derived()

        gm_data = read(gm_path)
        parsed = gmwin.parse_game_win(gm_data)
        updated_fonts, tex_cache, font_notes = font.patch_latin_fonts(gm_data, parsed)
        applied_gfx, warnings = resim.apply_turkish_graphics(gm_data, parsed, tex_cache, game_dir)

        if not font_notes and not applied_gfx:
            return Derived(warnings=warnings)

        replaced_pngs = {tid: font.encode_png(im) for tid, im in tex_cache.items()}
        patched_gm = gmwin.rebuild_game_win(
            gm_data,
            parsed,
            updated_fonts=updated_fonts if font_notes else None,
            replaced_pngs=replaced_pngs,
        )

        # Yazılan game.win dosyasını yeniden açıp tüm eklenen harflerin varlığını doğrula
        verify_parsed = gmwin.parse_game_win(patched_gm)
        verify_fonts = {f.name: f for f in gmwin.read_fonts(patched_gm, verify_parsed)}
        expected = set(font.TARGET_CHARS)
        for fname in font.LATIN_FONT_NAMES:
            vf = verify_fonts.get(fname)
            if vf is not None:
                present = {chr(g.code) for g in vf.glyphs}
                missing = expected - present
                if missing:
                    raise FormatError(
                        f"Font doğrulaması başarısız: {fname} içinde eksik harf kaldı: {''.join(sorted(missing))}"
                    )

        notes: list[str] = []
        if applied_gfx:
            notes.append(f"game.win yazılı görselleri gömüldü ({len(applied_gfx)}): {', '.join(applied_gfx)}")

        return Derived(
            files={gm_path: patched_gm},
            font_notes=font_notes,
            notes=notes,
            warnings=warnings,
        )


PLUGIN = Eklenti()
