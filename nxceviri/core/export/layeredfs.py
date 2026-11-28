"""LayeredFS mod klasörü üretimi (CLAUDE.md §4.6).

- **Atmosphère (Switch):** `atmosphere/contents/<TitleID>/romfs/<yol>` — SD kartın köküne kopyalanır.
- **Emülatör:** `<TitleID>/<Mod Adı>/romfs/<yol>` — Ryujinx'te `mods/contents/`, Yuzu türevlerinde
  `load/` klasörüne kopyalanır.

Yalnızca değişen dosyalar yazılır. Çeviriler "Onaylandı", "Makine" veya "Redakte" durumundaki satırlardan
alınır; "Hatalı" satırlar yazılmaz (oyunda orijinal metin kalır). Yalnızca serbest kodlarının (simge, adlı
değişken) yeri değişmiş satırlar hatalı değildir: sıra denetimi gevşetilerek yazılır; biçim eklentisi reddederse o
satır orijinal kalır ve bilgi dosyasında bildirilir. Eklentinin reddettiği her satır için aynısı geçerlidir (ör. eski
kod düzeniyle saklanmış satır): yalnızca o satır orijinal kalır, dosyanın geri kalanı yazılır. Her dosya önce bellekte
üretilir,
yeniden açılıp her metnin beklenen değerde olduğu doğrulanır, sonra geçici klasöre yazılır; iş bitince
geçici klasör tek hamlede hedefe taşınır. Hata veya iptalde hedefte hiçbir şey kalmaz. Oyunun orijinal
dosyaları yalnızca okunur.
"""

from __future__ import annotations

import difflib
import logging
import os
import re
import shutil
import uuid
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from nxceviri import __version__
from nxceviri.core.archives import cpk, nested, nni, psb_archive, wad
from nxceviri.core.archives.access import (
    MemberReader,
    OverlayFiles,
    RomFsFiles,
    is_cpk_path,
    is_nni_path,
    is_pak_path,
    is_psb_archive_path,
    is_wad_path,
)
from nxceviri.core.archives.pak import PakFile, build_patch_pak, relative_to_mount
from nxceviri.core.container.storage import MemoryStorage
from nxceviri.core.container.view import ContentTree, safe_relative_path
from nxceviri.core.errors import ContainerError, NxError, OperationCancelled
from nxceviri.core.export import extras
from nxceviri.core.export.addressables import CatalogError, patch_catalog_crc
from nxceviri.core.fontpatch import sources as mark_sources
from nxceviri.core.fontpatch import switchfont
from nxceviri.core.fontpatch.unity import FALLBACK_REASON, patch_fonts
from nxceviri.core.formats import legacy
from nxceviri.core.formats.base import ArchiveFormat, FormatError, FormatPlugin, GameFiles, MemberArchive
from nxceviri.core.formats.registry import forbids_newline, member_reader, plugin_for_kind
from nxceviri.core.pipeline import Inputs, opened_view
from nxceviri.core.progress import TaskContext
from nxceviri.core.project import TranslationRow, row_group
from nxceviri.core.qa import transliterate
from nxceviri.core.qa.fonts import (
    is_language_specific,
    is_language_specific_switch_font,
    is_patchable_font_bundle,
    is_switch_font_path,
    switch_font_chars,
)
from nxceviri.core.translate import placeholders
from nxceviri.core.translate.status import Status
from nxceviri.core.translate.uppercase import UppercaseRules, dotted_capitals

LAYOUT_ATMOSPHERE = "atmosphere"
LAYOUT_EMULATOR = "emulator"
LAYOUT_LABELS = {
    LAYOUT_ATMOSPHERE: "Atmosphère (Switch, SD kart)",
    LAYOUT_EMULATOR: "Emülatör (Ryujinx / Yuzu türevleri)",
}
log = logging.getLogger(__name__)

INFO_FILE = "NXTR - Bilgi.txt"
_EXPORTABLE = (Status.APPROVED, Status.MACHINE, Status.REDACTED)
#: Font yamasının, harfi türetebileceği temel harf fontta olmadığında verdiği neden öneki.
_NO_BASE_LETTER = "kaynak harf yok"


class ExportError(NxError):
    """Mod üretilemedi."""


def _backup_path(dest: Path) -> Path:
    """Üzerine yazılan eski modun geçici yedek klasörünün yolu (`_recover_leftover_backups` aynı kalıbı arar)."""
    return dest.parent / f".{dest.name}.{uuid.uuid4().hex[:8]}.eski"


def _recover_leftover_backups(dest: Path) -> None:
    """Yarıda kesilen bir üzerine yazmadan kalan `.eski` yedeklerini onarır.

    Yalnızca adı bu `dest` için üretilen kalıba uyan ve içinde `INFO_FILE` bulunan klasörlere dokunulur.
    Hedef yoksa (ya da boşsa) en yeni yedek hedefe geri konur; hedef doluysa yedekler artıktır ve silinir.
    """
    pattern = re.compile(rf"\.{re.escape(dest.name)}\.[0-9a-f]{{8}}\.eski")
    try:
        found = [p for p in dest.parent.iterdir() if pattern.fullmatch(p.name) and (p / INFO_FILE).is_file()]
        found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    except FileNotFoundError:
        return  # üst klasör yoksa kalıntı da yoktur; olağan durum
    except OSError as exc:
        log.warning("Eski mod yedekleri taranamadı (%s): %s", dest.parent, exc)
        return
    if not found:
        return
    try:
        dest_empty = not dest.exists() or (dest.is_dir() and not any(dest.iterdir()))
    except OSError as exc:
        log.warning("Hedef klasör denetlenemedi (%s): %s", dest, exc)
        return
    if dest_empty:
        try:
            if dest.is_dir():
                dest.rmdir()
            os.replace(found[0], dest)
        except OSError as exc:
            log.warning("Eski mod yedeği geri konamadı (%s → %s): %s", found[0], dest, exc)
        return
    for stale in found:
        try:
            shutil.rmtree(stale)
        except OSError as exc:
            log.warning("Eski mod yedeği silinemedi (%s): %s", stale, exc)


@dataclass(frozen=True)
class TextFileRef:
    path: str  # tarama yolu (iç arşiv yolu olabilir)
    title_id: str
    format: str

    def __post_init__(self) -> None:
        # Eski sürümün biçim kimliği bugünküne çözülür: aynı biçimin dosyaları tek biçim olarak gruplanır.
        object.__setattr__(self, "format", legacy.format_id(self.format))


def _discard_backup(backup: Path, dest: Path, discard: Callable[[Path], bool], result: ExportResult) -> None:
    """Yerine yenisi konan eski modu “<ad> (eski)” adına çevirip `discard`'a verir (gizli yedek adı kutuda anlaşılmaz
    ve bir sonraki dışa aktarma o kalıptaki klasörü siler). Atılamazsa eski mod bu adla yerinde kalır, uyarılır."""
    kept = dest.parent / f"{dest.name} (eski)"
    number = 2
    while kept.exists():
        kept = dest.parent / f"{dest.name} (eski {number})"
        number += 1
    try:
        os.replace(backup, kept)
    except OSError as exc:
        log.warning("Eski mod yeniden adlandırılamadı (%s → %s): %s", backup, kept, exc)
        kept = backup
    try:
        discarded = discard(kept)
    except OSError as exc:
        log.warning("Eski mod atılamadı (%s): %s", kept, exc)
        discarded = False
    if not discarded:
        result.warnings.append(f"Eski mod Geri Dönüşüm Kutusu'na taşınamadı; “{kept.name}” klasöründe duruyor.")


@dataclass(frozen=True)
class ExportOptions:
    layout: str
    dest: Path
    mod_name: str
    transliterate_letters: str = ""
    patch_fonts: bool = False  # TMP fontlarına eksik Türkçe harfleri ekle (M8)
    #: Adında "font" geçmese de yamalanacak fontları içeren dosyalar (Kontrol Et → Fontları Tara bulur). Switch
    #: sistem fontları kanonik yollarıyla durur; arşiv içindekiler "arşiv>iç/yol.bfttf.zs" biçimindedir.
    font_files: frozenset[str] = frozenset()
    uppercase: UppercaseRules = field(default_factory=UppercaseRules)  # büyük harfle çizilen satırlar: i → İ
    #: Ürün sahibinin bilinçli istisnası (CLAUDE.md §4.3): "Hatalı" satırlar da çevirileriyle yazılır; biçim
    #: eklentisi bir satırı reddederse o satır orijinal kalır. Yalnızca kullanıcı açıkça seçerse True olur.
    include_errors: bool = False
    #: Hedef doluysa eski modun yerine yaz (yalnızca NXTR'nin ürettiği, bilgi dosyası olan bir mod klasörüyse).
    overwrite: bool = False
    #: Moda olduğu gibi eklenecek dosyalar: TitleID (16 hane) → {RomFS yolu: içerik} (ör. elle düzenlenmiş font).
    extra_files: Mapping[str, Mapping[str, bytes]] = field(default_factory=dict)


@dataclass(frozen=True)
class ExportInfo:
    game_name: str
    title_id: str
    base_version: int | None
    update_version: int | None


@dataclass
class ExportResult:
    dest: Path
    files: list[str] = field(default_factory=list)  # yazılan dosyaların mod köküne göre yolları
    rows_written: int = 0
    rows_error: int = 0
    rows_error_written: int = 0  # include_errors açıkken çevirisiyle yazılan hatalı satır sayısı
    rows_error_kept: int = 0  # include_errors açıkken orijinal bırakılan hatalı satır (reddedilen veya çevirisiz)
    #: Hatalı olduğu için modda orijinal kalan satırların kimlikleri (arayüz hangi satırlar olduğunu gösterir).
    error_kept_ids: list[int] = field(default_factory=list)
    rows_untranslated: int = 0
    rows_uppercase: int = 0  # i → İ dönüşümü uygulanan satır sayısı
    unchanged_files: int = 0
    warnings: list[str] = field(default_factory=list)
    font_patches: list[str] = field(default_factory=list)  # "Font: eklenen harfler" satırları
    font_notes: list[str] = field(default_factory=list)  # harf eklenemeyen/atlanan fontların nedenleri
    extra_notes: list[str] = field(default_factory=list)  # eklentilerin ek dosyaları (ör. grafik çevirisi) satırları
    catalog_crc_fixes: list[int] = field(default_factory=list)  # CRC'si sıfırlanan paketlerin boyutları
    #: Dosya yolu → reddedilirse orijinal bırakılacak anahtarlar: serbest kod sırası farklı satırlar ve
    #: (include_errors açıkken) hatalı satırlar
    soft_keys: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)
    #: Dosya yolu → biçim eklentisinin reddettiği, orijinal bırakılan hatalı anahtarlar
    dropped_keys: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)
    #: Dosya yolu → yalnızca serbest kodlarının sırası farklı olan, sıra denetimi gevşetilerek yazılacak anahtarlar
    reordered_keys: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)
    #: Dosya yolu → dışa aktarma sırasında gerçekten denenen hatalı anahtarlar (işlenmeyen dosyalar burada olmaz)
    attempted_keys: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)
    #: Serbest kod sırası farklı olduğu için eklentinin reddettiği, modda orijinal kalan (hatalı olmayan) satırlar
    reorder_dropped_ids: list[int] = field(default_factory=list)
    #: Biçim eklentisinin reddettiği, modda orijinal kalan (hatalı olmayan, kod sırası farkı da olmayan) satırlar
    rejected_ids: list[int] = field(default_factory=list)
    #: Aynı satırlar (dosya yolu, anahtar) olarak; bilgi dosyasında listelenir
    rejected_rows: list[tuple[str, str]] = field(default_factory=list)
    #: Dosya yolu → {anahtar → eklentinin ret iletisi} (satır tek tek sınandığında)
    reject_reasons: dict[str, dict[str, str]] = field(default_factory=dict, repr=False)
    #: Dosya yolu → {anahtar → projede saklı kaynak metin}: yalnızca yazılacak (çevirisi olan) satırlar
    expected_sources: dict[str, dict[str, str]] = field(default_factory=dict, repr=False)
    #: Dosya yolu → yazımdan önce okunan orijinal dosyanın anahtarları (geri okuma denetimi yeniden ayrıştırmaz)
    original_keys: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)
    #: İptal denetimi (`TaskContext.check`); uzun ikili bölme döngüsü bunu çağırır.
    cancel_check: Callable[[], None] = field(default=lambda: None, repr=False)


def safe_mod_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip().rstrip(".")
    return cleaned or "Turkce Ceviri"


def _mod_root(layout: str, title_id: str, mod_name: str) -> Path:
    if layout == LAYOUT_ATMOSPHERE:
        return Path("atmosphere", "contents", title_id, "romfs")
    if layout == LAYOUT_EMULATOR:
        return Path(title_id, safe_mod_name(mod_name), "romfs")
    raise ExportError(f"Bilinmeyen mod yapısı: {layout}")


def collect_translations(
    rows: list[TranslationRow],
    letters: str,
    uppercase: UppercaseRules | None = None,
    *,
    include_errors: bool = False,
    soft: dict[str, set[str]] | None = None,
    reordered: dict[str, set[str]] | None = None,
) -> tuple[dict[str, dict[str, str]], int, int, int]:
    """Dosya → {anahtar → yazılacak metin}; ayrıca (yazılacak, hatalı, çevrilmemiş) satır sayıları.

    `include_errors` kapalıyken (varsayılan) hatalı satırlar yazılmaz. Açıkken çevirisi olan hatalı satırlar
    da metin tablosuna girer ama "yazılacak" sayısına katılmaz; anahtarları `soft` sözlüğüne (dosya → anahtarlar)
    eklenir ki dışa aktarma bunları reddedilirse orijinale döndürebilsin. "Hatalı" sayısı her iki durumda
    da tüm hatalı satırlardır.

    Kontrol kodu sorunu olan hatalı satırlar (eksik, fazla, kodun sayısı farklı) biçim eklentisi zaten reddedeceği
    için hiç denenmez; tabloya girmez, orijinal kalır. Tek farkı kod sırası olan satır, yalnızca serbest kodların
    (biçim eklentisinin bildirdiği simge, adlı değişken; `TranslationRow.free_codes`) ya da bütün olarak taşınan
    aç/kapa çiftlerinin yeri değiştiyse denenir;
    konumsal kodlar (`%s`) asla. Bu satırların anahtarı `reordered` sözlüğüne yazılır. Durumu iyi olan (varsayılan
    ayarda yazılan) serbest sıra farklı satırlar da `soft` ve `reordered` sözlüklerine girer: reddedilirlerse
    orijinal kalırlar.
    """
    uppercase = uppercase or UppercaseRules()
    by_file: dict[str, dict[str, str]] = {}
    written = errors = untranslated = 0
    for r in rows:
        if r.status in _EXPORTABLE and r.translation:
            text = dotted_capitals(r.translation) if uppercase.applies(r.file, r.key, row_group(r)) else r.translation
            by_file.setdefault(r.file, {})[r.key] = transliterate.apply(text, letters)
            written += 1
            if _free_reorder(r):
                if soft is not None:
                    soft.setdefault(r.file, set()).add(r.key)
                if reordered is not None:
                    reordered.setdefault(r.file, set()).add(r.key)
        elif r.status == Status.ERROR:
            errors += 1
            if include_errors and r.translation:
                reorder = False
                if placeholders.problems(r.source, r.translation):
                    if not _free_reorder(r):
                        continue
                    reorder = True
                text = (
                    dotted_capitals(r.translation) if uppercase.applies(r.file, r.key, row_group(r)) else r.translation
                )
                by_file.setdefault(r.file, {})[r.key] = transliterate.apply(text, letters)
                if soft is not None:
                    soft.setdefault(r.file, set()).add(r.key)
                if reorder and reordered is not None:
                    reordered.setdefault(r.file, set()).add(r.key)
        elif r.source.strip():
            untranslated += 1
    return by_file, written, errors, untranslated


def _free_reorder(row: TranslationRow) -> bool:
    """Çevirinin tek kod sorunu izin verilen bir sıra farkı mı: serbest kodlar ya da bütün olarak taşınan aç/kapa
    çiftleri (`row.free_codes`; karar `placeholders.check`)?"""
    return bool(placeholders.check(row.source, row.translation, row.free_codes).warnings)


def fold_unsupported_letters(translations: dict[str, dict[str, str]], files: list[TextFileRef]) -> str:
    """Biçim eklentisinin fontunda olmayan Türkçe harfleri (ör. ğ ş ı İ) o dosyalarda dönüştürür.

    Kullanıcının seçtiği harf dönüştürmesine ek olarak çalışır; yalnızca eklentinin bildirdiği harfler
    değişir. Dönüştürülen harflerin birleşimini döndürür (rapor için)."""
    folded = ""
    for ref in files:
        plugin = plugin_for_kind(ref.format, ref.title_id)
        if ref.path not in translations:
            continue
        normalize = getattr(plugin, "normalize_text", None)
        if normalize is not None:
            translations[ref.path] = {k: normalize(v) for k, v in translations[ref.path].items()}
        letters = getattr(plugin, "unsupported_letters", "")
        if not letters:
            continue
        translations[ref.path] = {k: transliterate.apply(v, letters) for k, v in translations[ref.path].items()}
        folded += "".join(c for c in letters if c not in folded)
    return folded


#: Saklı kaynağı oyun dosyasının bugünkü okumasıyla uyuşmayan satırın bilgi dosyasındaki nedeni.
STALE_SOURCE_REASON = "kaynak değişmiş — Metinleri Tara ile yeniden tarayın"
#: Satır sonu yasak biçimde çevirisinde satır sonu olan satırın bilgi dosyasındaki nedeni.
NEWLINE_FORBIDDEN_REASON = "çeviride satır sonu var; bu dosya biçimi satır sonu kabul etmiyor"


def drop_forbidden_newlines(
    translations: dict[str, dict[str, str]], files: list[TextFileRef], result: ExportResult
) -> None:
    """Biçim eklentisinin satır sonu yasakladığı (`forbids_newline`) satırlardan çevirisinde gerçek satır sonu
    olanları yazılacaklardan çıkarır: orijinal kalır, eklentinin reddettiği satırlar gibi bildirilir (TECH_DEBT 91).

    Eklentinin `inject`i bu satırı kabul etse de yazılmaz: oyunun okuyucusu bizimkinden katı olabilir."""
    for ref in files:
        texts = translations.get(ref.path)
        if not texts:
            continue
        bad = {
            key
            for key, text in texts.items()
            if ("\n" in text or "\r" in text) and forbids_newline(ref.format, key, ref.title_id)
        }
        for key in bad:
            del texts[key]
        _drop_rows(result, ref.path, bad, NEWLINE_FORBIDDEN_REASON)


def _drop_rows(result: ExportResult, path: str, keys: set[str], reason: str) -> None:
    """Yazılmadan orijinal bırakılan satırları kaydeder (eklentinin reddettikleriyle aynı bildirim, `settle_rows`)."""
    if not keys:
        return
    result.dropped_keys[path] = result.dropped_keys.get(path, frozenset()) | keys
    result.reject_reasons.setdefault(path, {}).update(dict.fromkeys(keys, reason))
    if path in result.reordered_keys:
        result.reordered_keys[path] = result.reordered_keys[path] - keys


def _stale_keys(
    plugin: FormatPlugin, data: bytes, translations: Mapping[str, str], path: str, result: ExportResult
) -> set[str]:
    """Saklı kaynağı oyun dosyasının bugünkü okumasıyla (`extract`) uyuşmayan yazılacak satırlar.

    Proje taramadan bu yana eklenti satırı başka okuyorsa (kod düzeni değişti: ör. ek ayrıştırması) ya da dosya başka
    bir sürümdense eski çeviri yeni kodlarla yanlış yazılabilir; eklentinin yazım denetimi bunu her zaman görmez
    (kod sayısı aynı kalabilir). Ölçüt yeniden taramayla aynıdır: kaynak metin (kodlar `⟦n⟧`) aynen eşit olmalı.
    Bugünkü okumada bulunmayan anahtar burada değerlendirilmez (eklenti bilinmeyen anahtarı zaten reddeder).
    Okunan anahtarlar geri okuma denetimi için saklanır."""
    fresh = {e.key: e.source for e in plugin.extract(data)}
    result.original_keys[path] = frozenset(fresh)
    expected = result.expected_sources.get(path, {})
    return {k for k in translations if k in fresh and k in expected and fresh[k] != expected[k]}


def support_files(files: list[TextFileRef], layout: str, mod_name: str) -> list[tuple[Path, bytes]]:
    """Biçim eklentilerinin moda eklediği dosyalar (ör. `.fsd`/`.msg` biçimli oyunun Türkçe harfli yazı dokusu)."""
    out: list[tuple[Path, bytes]] = []
    seen: set[tuple[str, str]] = set()
    for ref in files:
        plugin = plugin_for_kind(ref.format, ref.title_id)
        provider = getattr(plugin, "support_files", None)
        if provider is None or (ref.title_id, ref.format) in seen:
            continue
        seen.add((ref.title_id, ref.format))
        root = _mod_root(layout, ref.title_id, mod_name)
        out.extend((root / safe_relative_path(rel), data) for rel, data in provider().items())
    return out


def game_file_patches(files: list[TextFileRef]) -> dict[tuple[str, str], Callable[[bytes], bytes]]:
    """Biçim eklentilerinin metinden bağımsız değiştirdiği oyun dosyaları ((TitleID, yol) → dönüştürücü).

    Ör. `.fsd`/`.msg` biçimli oyunun menü başlığı resimleri; dosya metin de içeriyorsa dönüştürücü çeviriler yazıldıktan
    sonra uygulanır.
    """
    out: dict[tuple[str, str], Callable[[bytes], bytes]] = {}
    for ref in files:
        provider = getattr(plugin_for_kind(ref.format, ref.title_id), "game_file_patches", None)
        if provider is not None:
            out.update({(ref.title_id, path): patch for path, patch in provider().items()})
    return out


#: Nintendo `mesg/US/USen/…` düzeni: bölge klasörü + bölge önekli dil klasörü.
_REGION_LANG = re.compile(r"(?:^|/)([A-Z]{2})/\1([a-z]{2})/")


def region_twins(top: str, files: Mapping[str, object]) -> list[str]:
    """Aynı dilin başka bölge klasöründeki kopyaları (ör. `US/USen/a.msbt` → `EU/EUen/a.msbt`).

    Switch oyunu dil klasörünü konsolun dilinden seçer: "English (UK)" seçili konsol `EUen`'i okur.
    Mod yalnızca kaynak dilin klasörünü değiştirirse o konsolda oyun İngilizce açılır.
    """
    m = _REGION_LANG.search(top)
    if m is None:
        return []
    head, lang, tail = top[: m.start(1)], m.group(2), top[m.end() :]
    pattern = re.compile(re.escape(head) + r"([A-Z]{2})/\1" + re.escape(lang) + "/" + re.escape(tail))
    return sorted(p for p in files if p != top and pattern.fullmatch(p))


def _twin_keys_match(original: bytes, group: list[TextFileRef], translations: Mapping[str, Mapping[str, str]]) -> bool:
    """İkiz dosya, çevirisi yazılacak her etiketi içeriyor mu?"""
    for ref in group:
        plugin = plugin_for_kind(ref.format, ref.title_id)
        if plugin is None:
            return False
        try:
            keys = {e.key for e in plugin.extract(nested.open_inner(original, nested.split(ref.path)[1:]))}
        except NxError:
            return False
        if not set(translations[ref.path]) <= keys:
            return False
    return True


def _adapt_to_twin(translation: str, source: str, twin_source: str) -> str:
    """Kaynağı ikizinkinden farklı satırın çevirisini ikizin sözcüklerine uyarlar.

    İki kaynak arasında tek sözcüğün başka sözcükle değiştiği yerler (ör. `Heaven` → `Paradise`, `Soccer` →
    `Football`) çeviride aynen geçiyorsa değiştirilir; geçmiyorsa (çeviri o sözcüğü başka söylüyor) çeviri olduğu gibi
    kalır. Böylece bölge adı farkı yüzünden satır çevrilmemiş kalmaz."""
    tokens = (re.findall(r"\S+|\s+", source), re.findall(r"\S+|\s+", twin_source))
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, *tokens, autojunk=False).get_opcodes():
        if op != "replace" or i2 - i1 != 1 or j2 - j1 != 1:
            continue
        old, new = tokens[0][i1].strip(".,!?;:\"'"), tokens[1][j1].strip(".,!?;:\"'")
        if old and new and old in translation:
            translation = translation.replace(old, new)
    return translation


def _add_region_twins(
    groups: dict[tuple[str, str], list[TextFileRef]],
    trees: Mapping[str, ContentTree],
    translations: dict[str, dict[str, str]],
    result: ExportResult,
) -> set[tuple[str, str]]:
    """Çevrilen dosyaların başka bölge klasöründeki ikizlerini `groups`a ekler; eklenenlerin anahtarlarını döndürür.

    İkiz kendi orijinali üzerine yazılır. Kaynağı projedekinden farklı satırlar (ör. `Rhythm Heaven` yerine `Rhythm
    Paradise`) da çevrilir: çeviri ikizin sözcüklerine uyarlanır ve bilgi dosyasına sayısı yazılır. Projede kendi
    çevirisi olan dil klasörüne dokunulmaz."""
    added: set[tuple[str, str]] = set()
    adapted: dict[str, int] = {}
    for (title_id, top), group in list(groups.items()):
        tree = trees.get(title_id)
        if tree is None or any(is_psb_archive_path(ref.path) or is_pak_path(top) for ref in group):
            continue
        for twin in region_twins(top, tree.view.files):
            if (title_id, twin) in groups or any(nested.split(p)[0] == twin for p in translations):
                continue
            twin_refs = []
            for ref in group:
                twin_path = twin + ref.path[len(top) :]
                twin_translations = dict(translations[ref.path])
                if ref.path in result.soft_keys:
                    result.soft_keys[twin_path] = result.soft_keys[ref.path]
                if ref.path in result.reordered_keys:
                    result.reordered_keys[twin_path] = result.reordered_keys[ref.path]
                expected = result.expected_sources.get(ref.path)
                if expected is not None:
                    twin_expected = dict(expected)
                    count = _adapt_twin_rows(tree, ref, twin_path, twin_translations, twin_expected)
                    result.expected_sources[twin_path] = twin_expected
                    if count:
                        adapted[twin] = adapted.get(twin, 0) + count
                translations[twin_path] = twin_translations
                twin_refs.append(TextFileRef(twin_path, ref.title_id, ref.format))
            groups[(title_id, twin)] = twin_refs
            added.add((title_id, twin))
    for twin, count in sorted(adapted.items()):
        result.extra_notes.append(
            f"{twin}: kaynak metni ABD klasöründekinden farklı {count} satır, çevirisi uyarlanarak yazıldı."
        )
    return added


def _adapt_twin_rows(
    tree: ContentTree,
    ref: TextFileRef,
    twin_path: str,
    twin_translations: dict[str, str],
    twin_expected: dict[str, str],
) -> int:
    """İkizin kendi kaynağı projedekinden farklı satırların çevirisini uyarlar; uyarlanan satır sayısı."""
    plugin = plugin_for_kind(ref.format, ref.title_id)
    if plugin is None or nested.SEPARATOR in ref.path or twin_path not in tree.view.files:
        return 0
    try:
        fresh = {e.key: e.source for e in plugin.extract(tree.view.open(twin_path).read_all())}
    except NxError:
        return 0
    count = 0
    for key in list(twin_translations):
        known, own = twin_expected.get(key), fresh.get(key)
        if known is None or own is None or own == known:
            continue
        twin_translations[key] = _adapt_to_twin(twin_translations[key], known, own)
        twin_expected[key] = own
        count += 1
    return count


def exefs_patch_path(layout: str, title_id: str, mod_name: str, build_id: str) -> Path:
    """Program yamasının (IPS) mod içindeki yeri: Atmosphère `exefs_patches`, emülatör `exefs` klasörü."""
    if layout == LAYOUT_ATMOSPHERE:
        return Path("atmosphere", "exefs_patches", safe_mod_name(mod_name), f"{build_id}.ips")
    return Path(title_id, safe_mod_name(mod_name), "exefs", f"{build_id}.ips")


def _info_text(info: ExportInfo, options: ExportOptions, result: ExportResult) -> str:
    versions = f"ana oyun v{info.base_version}" if info.base_version is not None else "ana oyun yok"
    if info.update_version is not None:
        versions += f", güncelleme v{info.update_version}"
    if options.layout == LAYOUT_ATMOSPHERE:
        howto = (
            "Kurulum (Switch, Atmosphère): bu klasördeki 'atmosphere' klasörünü SD kartın köküne kopyalayın\n"
            "(var olan 'atmosphere' klasörüyle birleştirin). Oyunu kapatıp yeniden açın."
        )
    else:
        howto = (
            f"Kurulum (emülatör): '{info.title_id}' klasörünü emülatörün mod klasörüne kopyalayın.\n"
            "Ryujinx: oyuna sağ tık → 'Open Mods Directory' (mods/contents/<TitleID>/ içine).\n"
            "Yuzu türevleri: oyuna sağ tık → 'Open Mod Data Location' (load/<TitleID>/ içine)."
        )
    if any(f.endswith(psb_archive.INDEX_SUFFIX) for f in result.files):
        howto += (
            "\nPSB arşivi (mdf): oyunun arşiv dizini ('alldata.psb.m', değişen dosyaların kaydı çıkarılmış) ve "
            "değişen dosyaların kendisi verilir; 8 GB'lık 'alldata.bin' değiştirilmez."
        )
    if any(f.endswith(".ips") for f in result.files):
        howto += (
            "\nProgram yaması: oyun kodundaki metinler (ör. düşman açıklamaları) '.ips' yamasıyla değiştirilir; "
            "Atmosphère'de 'atmosphere/exefs_patches', emülatörde modun 'exefs' klasörü. Yama yalnızca bu oyun "
            "sürümünde çalışır."
        )
    if any(f.endswith("_NXCeviri_P.pak") for f in result.files):
        howto += (
            "\nUnreal: çeviriler orijinal pak'ın yanına konan '..._NXCeviri_P.pak' yama pak'ındadır; orijinal "
            "pak'a dokunulmaz. Oyun pak'ları imzalıysa yama yok sayılabilir."
        )
    letters = options.transliterate_letters
    conversion = f"{' '.join(letters)} → {' '.join(transliterate.apply(letters, letters))}" if letters else "yok"
    return (
        f"NXTR {__version__} ile üretildi — {datetime.now():%Y-%m-%d %H:%M}\n\n"
        f"Oyun: {info.game_name}\nOyun kimliği (TitleID): {info.title_id}\nÜretildiği sürüm: {versions}\n"
        "Bu mod yalnızca bu sürümle kullanılmalıdır; oyun güncellenirse modu yeniden üretin.\n\n"
        f"Yazılan çeviri satırı: {result.rows_written}\n"
        + (
            f"Hatalı olduğu hâlde çevirisiyle yazılan satır (oyun çökebilir): {result.rows_error_written}\n"
            f"Hatalı olduğu için orijinal bırakılan satır: {result.rows_error_kept}\n"
            if options.include_errors
            else f"Hatalı olduğu için yazılmayan satır: {result.rows_error}\n"
        )
        + (
            f"Kod sırası oyun dosyasına yazılamadığı için orijinal bırakılan satır: {len(result.reorder_dropped_ids)}\n"
            if result.reorder_dropped_ids
            else ""
        )
        + _rejected_text(result)
        + f"Çevrilmemiş (orijinal kalan) satır: {result.rows_untranslated}\n"
        f"Harf dönüştürme: {conversion}\n"
        + (f"Büyük harfle gösterilen satır (i → İ yazıldı): {result.rows_uppercase}\n" if result.rows_uppercase else "")
        + (
            "Font yaması (eklenen harfler):\n" + "".join(f"  {line}\n" for line in result.font_patches)
            if result.font_patches
            else ""
        )
        + (
            "Font yaması (eklenemeyen / atlanan fontlar):\n" + "".join(f"  {line}\n" for line in result.font_notes)
            if result.font_notes
            else ""
        )
        + "".join(f"{line}\n" for line in result.extra_notes)
        + (
            "Addressables katalog CRC düzeltmesi: "
            f"{len(result.catalog_crc_fixes)} paket ("
            + ", ".join(str(size) for size in result.catalog_crc_fixes)
            + " bayt) — değiştirilen paketlerin CRC denetimi kapatıldı.\n"
            if result.catalog_crc_fixes
            else ""
        )
        + f"Değiştirilen dosya sayısı: {len(result.files)}\n\n{howto}\n"
    )


#: Bilgi dosyasında adıyla listelenen en çok reddedilen satır (geri kalanı sayıyla söylenir).
REJECTED_LISTED = 200


def _rejected_text(result: ExportResult) -> str:
    """Eklentinin reddettiği satırların bilgi dosyası bölümü: sayı, sonra dosya, anahtar ve neden (oyun metni yok)."""
    if not result.rejected_rows:
        return ""
    lines = [f"Oyun dosyasına yazılamadığı için orijinal bırakılan satır: {len(result.rejected_rows)}\n"]
    for path, key in result.rejected_rows[:REJECTED_LISTED]:
        reason = result.reject_reasons.get(path, {}).get(key, "")
        lines.append(f"  {path} : {key}" + (f" — {reason}" if reason else "") + "\n")
    rest = len(result.rejected_rows) - REJECTED_LISTED
    if rest > 0:
        lines.append(f"  … ve {rest} satır daha\n")
    return "".join(lines)


def export_mod(
    inputs: Inputs,
    files: list[TextFileRef],
    rows: list[TranslationRow],
    *,
    options: ExportOptions,
    info: ExportInfo,
    ctx: TaskContext | None = None,
    discard_old: Callable[[Path], bool] | None = None,
) -> ExportResult:
    """Modu üretir. Hedefteki eski NXTR modu yenisiyle değişince `discard_old` verilmişse eski mod okunur bir adla
    ona verilir (arayüz Geri Dönüşüm Kutusu'na gönderir; False dönerse eski mod yerinde kalır ve uyarılır); verilmezse
    silinir."""
    ctx = ctx or TaskContext()
    dest = options.dest
    _recover_leftover_backups(dest)
    replace_old = False
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        if not options.overwrite:
            raise ExportError(
                f"Hedef klasör boş değil: {dest}",
                "Modu yeni veya boş bir klasöre üretin ya da eski modun üzerine yazmayı seçin.",
            )
        if not (dest / INFO_FILE).is_file():
            raise ExportError(
                f"Bu klasör NXTR'nin ürettiği bir mod değil: {dest}",
                "Güvenlik için silinmez. Boş ya da yeni bir klasör seçin.",
            )
        replace_old = True
    soft: dict[str, set[str]] = {}
    reordered: dict[str, set[str]] = {}
    translations, written, errors, untranslated = collect_translations(
        rows,
        options.transliterate_letters,
        options.uppercase,
        include_errors=options.include_errors,
        soft=soft,
        reordered=reordered,
    )
    result = ExportResult(dest, rows_written=written, rows_error=errors, rows_untranslated=untranslated)
    result.cancel_check = ctx.check
    result.soft_keys = {path: frozenset(keys) for path, keys in soft.items()}
    result.reordered_keys = {path: frozenset(keys) for path, keys in reordered.items()}
    for r in rows:
        if r.key in translations.get(r.file, {}):
            result.expected_sources.setdefault(r.file, {})[r.key] = r.source
    folded = fold_unsupported_letters(translations, files)
    drop_forbidden_newlines(translations, files, result)
    if folded:
        result.warnings.append(
            f"Bu oyunun fontunda olmayan harfler dönüştürüldü: {' '.join(folded)} → "
            f"{' '.join(transliterate.apply(folded, folded))}."
        )
    result.rows_uppercase = sum(
        1
        for r in rows
        if r.status in _EXPORTABLE and r.translation and options.uppercase.applies(r.file, r.key, row_group(r))
    )
    if not translations:
        raise ExportError(
            "Dışa aktarılacak çeviri yok.",
            "Önce “Çevir” adımında metinleri çevirin (elle veya makine çevirisiyle).",
        )
    refs = {f.path: f for f in files if f.path in translations}
    groups: dict[tuple[str, str], list[TextFileRef]] = {}
    for ref in refs.values():
        groups.setdefault((ref.title_id, nested.split(ref.path)[0]), []).append(ref)
    title_ids = {ref.title_id for ref in refs.values()}

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{dest.name}.{uuid.uuid4().hex[:8]}.gecici"
    tmp.mkdir()
    try:
        with opened_view(inputs, ctx) as view:
            trees = {t.title_id: t for t in view.trees}
            groups = _merge_update_groups(groups, trees)
            twin_groups = _add_region_twins(groups, trees, translations, result)
            title_ids = {title_id for title_id, _top in groups}
            extra_patches = game_file_patches(list(refs.values()))
            for title_id, path in extra_patches:
                tree = trees.get(title_id)
                if tree is not None and path in tree.view.files:
                    groups.setdefault((title_id, path), [])
            # Arşiv içindeki Switch fontları: üst arşiv → iç fontlar (genel arşiv yolunda yamalanır).
            nested_fonts: dict[str, list[str]] = {}
            if options.patch_fonts:
                for path in sorted(options.font_files):
                    if nested.SEPARATOR in path and is_switch_font_path(path):
                        nested_fonts.setdefault(nested.split(path)[0], []).append(path)
                for title_id in title_ids:
                    tree = trees.get(title_id)
                    for path in tree.view.files if tree is not None else []:
                        if is_patchable_font_bundle(path) or path in options.font_files or path in nested_fonts:
                            groups.setdefault((title_id, path), [])
            pending_fonts = {font for fonts in nested_fonts.values() for font in fonts}
            derived = extras.collect(
                {(r.title_id, r.format) for r in refs.values()}, trees, inputs.paths[0].parent if inputs.paths else None
            )
            extra_members: dict[tuple[str, str], dict[str, bytes]] = {}
            for title_id, found in derived.items():
                result.font_patches += found.font_notes
                result.extra_notes += found.notes
                result.warnings += found.warnings
                for top, members in extras.split_members(found).items():
                    extra_members[(title_id, top)] = members
                    groups.setdefault((title_id, top), [])
            changed_sizes: set[int] = set()
            addressables_changed = False
            readers: dict[str, MemberReader] = {}
            plugin_batches: dict[tuple[str, str], list[tuple[str, list[TextFileRef]]]] = {}
            plain: list[tuple[tuple[str, str], list[TextFileRef]]] = []
            for (title_id, top), group in sorted(groups.items()):
                tree = trees.get(title_id)
                archive_format = None
                if tree is not None and top in tree.view.files:
                    reader = readers.get(title_id)
                    if reader is None:
                        reader = readers[title_id] = member_reader(tree)
                    archive_format = reader.plugin_format(top)
                if archive_format is None:
                    plain.append(((title_id, top), group))
                else:
                    plugin_batches.setdefault((title_id, archive_format.name), []).append((top, group))
            for (title_id, _format_name), batch in sorted(plugin_batches.items()):
                ctx.report(0, len(groups), f"Yazılıyor: {batch[0][0]}")
                reader = readers[title_id]
                archive_format = reader.plugin_format(batch[0][0])
                assert archive_format is not None
                for rel, data in _export_plugin_archives(
                    trees[title_id],
                    reader,
                    archive_format,
                    batch,
                    translations=translations,
                    root=_mod_root(options.layout, title_id, options.mod_name),
                    result=result,
                    extra={top: extra_members.get((title_id, top), {}) for top, _group in batch},
                ):
                    if rel.as_posix() in result.files:
                        raise ExportError(
                            f"'{rel.as_posix()}' iki kez yazılacaktı ({archive_format.label} ve başka bir dosya).",
                            "Eklentinin arşiv biçimi başka bir arşivin dosyasını da yeniden kuruyor; eklentinin "
                            "yazarına bildirin.",
                        )
                    _write_output(tmp, rel, data, result)
            for i, ((title_id, top), group) in enumerate(plain):
                ctx.report(len(groups) - len(plain) + i, len(groups), f"Yazılıyor: {top}")
                tree = trees.get(title_id)
                if tree is None or top not in tree.view.files:
                    raise ExportError(
                        f"Oyunda bulunamadı: {top}",
                        "Projedeki metinler başka bir oyun sürümünden aktarılmış olabilir. "
                        "Metinleri yeniden tarayıp aktarın.",
                    )
                root = _mod_root(options.layout, title_id, options.mod_name)
                outputs: list[tuple[Path, bytes]]
                if is_pak_path(top):
                    patch = _export_pak(tree, top, group, translations=translations, root=root, result=result)
                    outputs = [patch] if patch is not None else []
                elif any(is_psb_archive_path(ref.path) for ref in group):
                    outputs = _export_psb_archive(tree, top, group, translations=translations, root=root, result=result)
                elif (
                    any(is_nni_path(ref.path) or is_cpk_path(ref.path) or is_wad_path(ref.path) for ref in group)
                    or (title_id, top) in extra_members
                ):
                    outputs = _export_member_archive(
                        tree,
                        top,
                        group,
                        translations=translations,
                        root=root,
                        result=result,
                        extra=extra_members.get((title_id, top), {}),
                    )
                else:
                    original = tree.view.open(top).read_all()
                    if (title_id, top) in twin_groups and not _twin_keys_match(original, group, translations):
                        result.warnings.append(
                            f"'{top}' kaynak dildeki dosyayla aynı metinleri içermediği için Türkçeye çevrilmedi; "
                            "konsol bu dil klasörünü okursa bu dosyanın metinleri orijinal kalır."
                        )
                        continue
                    data = _apply_group(original, group, translations, skip=1, result=result)
                    if group:
                        _verify_group(data, group, translations, skip=1, result=result, original=original)
                    if options.patch_fonts and is_switch_font_path(top) and top in options.font_files:
                        data = _patch_switch_font(data, top, result)
                    elif options.patch_fonts and (is_patchable_font_bundle(top) or top in options.font_files):
                        data = _patch_font_file(data, top, result)
                    for font in nested_fonts.get(top, []):
                        data = _patch_nested_switch_font(data, font, result)
                        pending_fonts.discard(font)
                    extra = extra_patches.get((title_id, top))
                    if extra is not None:
                        try:
                            data = extra(data)
                        except NxError as exc:
                            raise ExportError(f"'{top}' değiştirilemedi: {exc.message}", exc.hint) from None
                    if data == original:
                        result.unchanged_files += 1
                        continue
                    changed_sizes.add(len(original))
                    if "/aa/" in f"/{top}":
                        addressables_changed = True
                    outputs = [(root / safe_relative_path(top), data)]
                for rel, data in outputs:
                    _write_output(tmp, rel, data, result)
            for font in sorted(pending_fonts):
                result.warnings.append(
                    f"{font}: font yamalanmadı; bu arşiv türünün içindeki Switch fontları henüz yamalanamıyor "
                    "(oyunda Türkçe harfler kutu görünebilir; harf dönüştürmeyi kullanın)."
                )
            for title_id, found in derived.items():
                for path, data in found.files.items():
                    rel = _mod_root(options.layout, title_id, options.mod_name) / safe_relative_path(path)
                    target = tmp / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                    result.files.append(rel.as_posix())
            _patch_catalogs(
                trees,
                changed_sizes,
                addressables_changed=addressables_changed,
                options=options,
                tmp=tmp,
                result=result,
            )
            for ref in {(r.title_id, r.format): r for r in refs.values()}.values():
                provider = getattr(plugin_for_kind(ref.format, ref.title_id), "exefs_patches", None)
                tree = trees.get(ref.title_id)
                if provider is None or tree is None or tree.code is None:
                    continue
                code = tree.code()
                if code is None:
                    continue
                try:
                    patches = provider(code)
                except NxError as exc:
                    result.warnings.append(f"Program yaması üretilemedi: {exc.message}")
                    continue
                for build_id, data in patches.items():
                    rel = exefs_patch_path(options.layout, ref.title_id, options.mod_name, build_id)
                    target = tmp / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                    result.files.append(rel.as_posix())
        for title_id, added in sorted(options.extra_files.items()):
            root = _mod_root(options.layout, title_id, options.mod_name)
            for path, data in sorted(added.items()):
                rel = root / safe_relative_path(path)
                target = tmp / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                if rel.as_posix() not in result.files:
                    result.files.append(rel.as_posix())
        for rel, data in support_files(list(refs.values()), options.layout, options.mod_name):
            target = tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            result.files.append(rel.as_posix())
        dropped = sorted((path, key) for path, keys in result.dropped_keys.items() for key in keys)
        if not result.files and dropped:
            listed = ", ".join(key for _path, key in dropped[:5]) + (" …" if len(dropped) > 5 else "")
            raise ExportError(
                f"Hiçbir dosya değişmedi: yazılacak {len(dropped)} satırın hepsi oyun dosyasına yazılamadı ({listed}).",
                "Bu satırlar biçim kuralına uymuyor (ör. eski sürümde taranmış kod düzeni, satır sonu). Metinleri "
                "yeniden tarayıp Kontrol Et'ten geçirin.",
            )
        if not result.files:
            raise ExportError(
                "Hiçbir dosya değişmedi; çeviriler orijinal metinlerle aynı.",
                "Çeviri tablosunda gerçekten çevrilmiş satır olduğundan emin olun.",
            )
        settle_rows(result, rows, include_errors=options.include_errors)
        (tmp / INFO_FILE).write_text(_info_text(info, options, result), encoding="utf-8")
        ctx.check()
        if replace_old:
            # Eski mod önce yedeğe taşınır; yeni yerine konamazsa geri gelir, konunca silinir (kalıntı karışmaz).
            backup = _backup_path(dest)
            os.replace(dest, backup)
            try:
                os.replace(tmp, dest)
            except BaseException:
                os.replace(backup, dest)
                raise
            if discard_old is None:
                shutil.rmtree(backup, ignore_errors=True)  # kalırsa bir sonraki dışa aktarma artığı temizler
            else:
                _discard_backup(backup, dest, discard_old, result)
        else:
            if dest.exists():
                dest.rmdir()
            os.replace(tmp, dest)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    ctx.report(len(groups), len(groups), "Mod oluşturuldu")
    return result


def _merge_update_groups(
    groups: dict[tuple[str, str], list[TextFileRef]], trees: Mapping[str, ContentTree]
) -> dict[tuple[str, str], list[TextFileRef]]:
    """Güncelleme paketinin TitleID'siyle (…800) kayıtlı dosyaları ana oyunun ağacına taşır.

    Birleşik görünümde güncelleme ana oyunun ağacına bindirilir (ayrı ağacı yoktur); eski sürümlerin projelerinde
    güncellemeden aktarılan dosya güncellemenin TitleID'siyle kayıtlı olabilir. Mod ana oyunun klasörüne yazılır."""
    merged: dict[tuple[str, str], list[TextFileRef]] = {}
    for (title_id, top), group in groups.items():
        base = f"{title_id[:-3]}000"
        owner = base if title_id not in trees and title_id.upper().endswith("800") and base in trees else title_id
        merged.setdefault((owner, top), []).extend(group)
    return merged


def _write_output(tmp: Path, rel: Path, data: bytes, result: ExportResult) -> None:
    """Mod dosyasını geçici klasöre yazar ve geri okuyarak doğrular."""
    target = tmp / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    if target.read_bytes() != data:
        raise ExportError(f"'{rel.as_posix()}' diske doğru yazılamadı; disk dolu veya arızalı olabilir.")
    result.files.append(rel.as_posix())


def settle_rows(result: ExportResult, rows: list[TranslationRow], *, include_errors: bool) -> None:
    """Yazımdan sonra satır sayılarını kesinleştirir: eklentinin reddettiği satırlar orijinal kalmıştır.

    Reddedilen hatalı satırlar hatalı sayılarına; reddedilen, serbest kod sırası farklı (hatalı olmayan) satırlar
    `reorder_dropped_ids`e, öteki reddedilen satırlar `rejected_ids`e ve uyarıya yazılır, "yazılan" sayısından
    düşülür."""
    errors = {(r.file, r.key) for r in rows if r.status == Status.ERROR}
    dropped = {(path, key) for path, keys in result.dropped_keys.items() for key in keys}
    reordered = {(path, key) for path, keys in result.reordered_keys.items() for key in keys}
    good_dropped = dropped - errors
    reorder_dropped = good_dropped & reordered
    rejected = good_dropped - reordered
    if reorder_dropped:
        result.reorder_dropped_ids = [r.id for r in rows if (r.file, r.key) in reorder_dropped]
        result.rows_written -= len(result.reorder_dropped_ids)
        result.warnings.append(
            f"{len(result.reorder_dropped_ids)} satırda kod sırası oyun dosyasına yazılamadı; bu satırlar orijinal "
            "kaldı. Kodları orijinaldeki sıraya dizip yeniden dışa aktarın."
        )
    if rejected:
        found = [r for r in rows if (r.file, r.key) in rejected]
        result.rejected_ids = [r.id for r in found]
        result.rejected_rows = sorted((r.file, r.key) for r in found)
        result.rows_written -= len(found)
        result.warnings.append(
            f"{len(found)} satır oyun dosyasına yazılamadı (biçim kuralına uymuyor ya da kaynağı değişmiş); bu "
            "satırlar orijinal kaldı, dosyanın geri kalanı yazıldı. Hangi satırlar olduğu bilgi dosyasında; "
            "metinleri yeniden tarayıp Kontrol Et'ten geçirin."
        )
    if include_errors:
        attempted = {(path, key) for path, keys in result.attempted_keys.items() for key in keys} & errors
        written_keys = attempted - dropped
        result.rows_error_written = len(written_keys)
        result.rows_error_kept = result.rows_error - result.rows_error_written
        result.error_kept_ids = [r.id for r in rows if r.status == Status.ERROR and (r.file, r.key) not in written_keys]
    else:
        result.error_kept_ids = [r.id for r in rows if r.status == Status.ERROR]


def _patch_catalogs(
    trees: Mapping[str, ContentTree],
    sizes: set[int],
    *,
    addressables_changed: bool,
    options: ExportOptions,
    tmp: Path,
    result: ExportResult,
) -> None:
    """Değiştirilen Addressables paketlerinin CRC'sini katalogda sıfırlar; kataloğu moda ekler."""
    found = False
    for title_id, tree in trees.items():
        for path in tree.view.files:
            if path.rsplit("/", 1)[-1] != "catalog.json":
                continue
            try:
                data = tree.view.open(path).read_all()
            except NxError as exc:
                result.warnings.append(f"Addressables kataloğu okunamadı: {exc.message}")
                continue
            if b'"m_ExtraDataString"' not in data:
                continue
            found = True
            try:
                patched, fixed = patch_catalog_crc(data, sizes)
                if not fixed:
                    continue
                # Yazmadan önce doğrula: aynı boyutlarla tekrar uygulanınca değişiklik kalmamalı.
                _check, again = patch_catalog_crc(patched, sizes)
                if again:
                    raise CatalogError("Addressables kataloğu doğrulanamadı.")
            except NxError as exc:
                result.warnings.append(
                    f"Addressables kataloğu düzeltilemedi: {exc.message} "
                    "Değiştirilen paketler CRC denetimi nedeniyle oyunda yüklenmeyebilir."
                )
                continue
            rel = _mod_root(options.layout, title_id, options.mod_name) / safe_relative_path(path)
            target = tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(patched)
            result.files.append(rel.as_posix())
            result.catalog_crc_fixes.extend(fixed)
    if not found and addressables_changed:
        result.warnings.append(
            "Addressables kataloğu (catalog.json) bulunamadı. Değiştirilen paketlerde CRC denetimi "
            "varsa oyun çeviriyi yüklemeyebilir."
        )


def _patch_font_file(data: bytes, path: str, result: ExportResult) -> bytes:
    """Bundle'daki TMP fontlarına eksik Türkçe harfleri ekler; sonucu rapora yazar."""
    try:
        out, patches = patch_fonts(data, skip=is_language_specific)
    except NxError as exc:
        raise ExportError(f"'{path}' fontları yamalanamadı: {exc.message}", exc.hint) from None
    _report_font_patches(
        [FontReport(p.font, p.added, p.skipped, p.sources, p.notes) for p in patches], path.rsplit("/", 1)[-1], result
    )
    return out


@dataclass(frozen=True)
class FontReport:
    """Bir fontun yama sonucu: eklenen harfler, eklenemeyenler → neden, işaret kaynakları, kısa notlar."""

    font: str
    added: str
    skipped: Mapping[str, str]
    sources: Mapping[str, str] = field(default_factory=dict)
    notes: tuple[str, ...] = ()


def _report_font_patches(patches: list[FontReport], name: str, result: ExportResult) -> None:
    """Font yamasının sonucunu rapora ve bilgi dosyasına yazar.

    Satır: `font (dosya): ı İ ş — ş: ç'nin çengeli, … — eklenemeyen: … — notlar`.
    """
    partial = []
    for report in patches:
        font, added, skipped = report.font, report.added, report.skipped
        missed = {c: why for c, why in skipped.items() if not why.startswith(("dinamik", FALLBACK_REASON))}
        detail = "; ".join(f"{c} ({why})" for c, why in missed.items())
        if added:
            line = f"{font} ({name}): {' '.join(added)}"
            labels = {c: report.sources[c] for c in added if c in report.sources}
            if labels:
                line += " — " + mark_sources.describe(labels)
            if missed:
                line += " — eklenemeyen: " + detail
            if report.notes:
                line += " — " + "; ".join(report.notes)
            result.font_patches.append(line)
        elif missed and all(why.startswith(_NO_BASE_LETTER) for why in missed.values()):
            # Harflerin türetileceği temel harfler (i, s, g …) fontta hiç yok: metin çizmeyen bir
            # yer tutucu/simge fontudur; uyarı verilmez, yalnızca bilgi dosyasına not düşülür.
            result.font_notes.append(f"{font} ({name}): temel Latin harfleri yok, metin fontu değil; atlandı")
            continue
        elif missed:
            result.font_notes.append(f"{font} ({name}): harf eklenemedi — {detail}")
        if missed:
            partial.append(f"{font} ({' '.join(missed)})")
    if partial:
        result.warnings.append(
            f"{name}: bazı fontlara bazı harfler eklenemedi: {', '.join(partial)}. Ayrıntı bilgi dosyasında."
        )


_SWITCH_FONT_HINT = (
    "Font dosyası beklenen Switch biçiminde değil ya da yama doğrulanamadı. Font yamasını kapatıp harf dönüştürmeyle "
    "dışa aktarabilirsiniz; sorunu bildirirken bilgi dosyasını ekleyin."
)


def _patch_switch_font(data: bytes, path: str, result: ExportResult) -> bytes:
    """Switch sistem fontuna (`.bfttf`/`.bfotf`, `.zs`) eksik Türkçe harfleri ekler; dile özgü font atlanır.

    Yamalanan font yeniden açılıp eklenen harflerin cmap'te olduğu doğrulanır (`switchfont`); doğrulama ya da
    kapsayıcı çözülemezse dışa aktarma hatayla durur (bozuk font moda konmaz).
    """
    file_name = nested.split(path)[-1].rsplit("/", 1)[-1]
    font = file_name[:-3] if file_name.lower().endswith(".zs") else file_name
    try:
        if is_language_specific_switch_font(font, switch_font_chars(data)):
            result.font_notes.append(f"{font} ({file_name}): dile özgü font; atlandı")
            return data
        patched = switchfont.patch_font(data)
    except ValueError as exc:
        raise ExportError(f"'{path}' fontu yamalanamadı: {exc}", _SWITCH_FONT_HINT) from None
    _report_font_patches(
        [FontReport(font, patched.added, patched.skipped, patched.sources, patched.notes)], file_name, result
    )
    return patched.data


def _patch_nested_switch_font(data: bytes, path: str, result: ExportResult) -> bytes:
    """Arşivdeki (ör. SARC) Switch fontunu yamalar; üst arşivler yeniden kurulur, diğer üyeler aynı kalır."""
    try:
        return nested.replace_inner(data, nested.split(path)[1:], lambda inner: _patch_switch_font(inner, path, result))
    except ExportError:
        raise
    except NxError as exc:
        raise ExportError(f"'{path}' fontu yamalanamadı: {exc.message}", exc.hint) from None


def _accept_soft(
    plugin: FormatPlugin,
    data: bytes,
    accepted: dict[str, str],
    pending: list[tuple[str, str]],
    check: Callable[[], None],
    *,
    reasons: dict[str, str] | None = None,
) -> dict[str, str]:
    """`accepted` çevirilerine eklenebilen en çok satırı bulur (ikili bölme); reddedilenler dışarıda kalır.

    `reasons` verilirse tek başına reddedilen satırın anahtarına eklentinin hata iletisi yazılır."""
    if not pending:
        return accepted
    check()
    trial = {**accepted, **dict(pending)}
    try:
        plugin.inject(data, trial)
    except NxError as exc:
        if len(pending) == 1:
            if reasons is not None:
                reasons[pending[0][0]] = exc.message
            return accepted
        mid = len(pending) // 2
        accepted = _accept_soft(plugin, data, accepted, pending[:mid], check, reasons=reasons)
        return _accept_soft(plugin, data, accepted, pending[mid:], check, reasons=reasons)
    return trial


def _inject_tolerant(
    plugin: FormatPlugin, data: bytes, translations: Mapping[str, str], path: str, result: ExportResult
) -> bytes:
    """`inject`; eklentinin reddettiği satırlar orijinal bırakılır, dosyanın geri kalanı yazılır.

    Önce yalnızca "yumuşak" satırlar (serbest kod sırası farklı ya da dışa aktarılan hatalı satırlar) ayıklanır;
    bunlar dışındakiler de yazılamıyorsa her satır tek tek sınanır (eski kod düzeniyle saklanmış ya da eklentinin
    yazım denetimine takılan satır bütün dosyayı düşürmez). Çevirisiz yazım bile başarısızsa sorun satırlarda
    değildir; hata olduğu gibi çıkar. Kaynağı değişmiş satırlar (`_stale_keys`) hiç denenmez."""
    stale = _stale_keys(plugin, data, translations, path, result)
    if stale:
        _drop_rows(result, path, stale, STALE_SOURCE_REASON)
        translations = {k: v for k, v in translations.items() if k not in stale}
    soft = result.soft_keys.get(path, frozenset())
    result.attempted_keys[path] = frozenset(k for k in translations if k in soft)
    # Yalnızca kod sırası farklı satırlar varken eklentinin sıra denetimi gevşetilir; sayı/tür farkı olan satırlar
    # zaten ayıklanmıştır, gevşetme başka bir şeyi geçirmez.
    relaxed = placeholders.tolerate_reorder() if result.reordered_keys.get(path) else nullcontext()
    with relaxed:
        try:
            return plugin.inject(data, translations)
        except NxError as failure:
            first = failure
        result.cancel_check()
        pending = [(k, v) for k, v in translations.items() if k in soft]
        base = {k: v for k, v in translations.items() if k not in soft}
        if pending and _injects(plugin, data, base):
            accepted = _accept_soft(plugin, data, base, pending, result.cancel_check)
        else:
            # Satır düzeyinde ayıklama: önce tek başına reddedilen satırlar bulunur (alt kümeler kendi başına sınanır;
            # eklentinin işi yazılan satır sayısıyla büyüdüğü için birikimli bölmeden çok daha ucuzdur). Kalanlar
            # birlikte yine yazılamıyorsa (ör. toplam boyut sınırı) birikimli ikili bölmeye geçilir; yumuşak olmayan
            # satırlar önce denenir.
            if not _injects(plugin, data, {}):
                raise first
            reasons: dict[str, str] = {}
            items = [*base.items(), *pending]
            bad = _find_rejected(plugin, data, items, result.cancel_check, reasons)
            accepted = {k: v for k, v in items if k not in bad}
            if not _injects(plugin, data, accepted):
                accepted = _accept_soft(plugin, data, {}, list(accepted.items()), result.cancel_check, reasons=reasons)
            result.reject_reasons.setdefault(path, {}).update(
                {k: reasons[k] for k in translations if k not in accepted and k in reasons}
            )
        result.dropped_keys[path] = result.dropped_keys.get(path, frozenset()) | {
            k for k in translations if k not in accepted
        }
        return plugin.inject(data, accepted)


def _find_rejected(
    plugin: FormatPlugin,
    data: bytes,
    items: list[tuple[str, str]],
    check: Callable[[], None],
    reasons: dict[str, str],
) -> set[str]:
    """Eklentinin reddettiği satırların anahtarları; alt kümeler birbirinden bağımsız sınanır.

    Ret hangi satırdan geldiğini söylüyorsa (`FormatError.key`) o satır doğrudan ayıklanır; söylemiyorsa küme ikiye
    bölünür. Her `inject` dosyayı baştan ayrıştırdığından çağrı sayısı süreyi belirler; adlı ret bunu reddedilen satır
    başına yaklaşık bir çağrıya indirir. Reddedilen satırın iletisi `reasons`a yazılır."""
    bad: set[str] = set()
    stack = [items]
    while stack:
        part = stack.pop()
        while part:
            check()
            try:
                plugin.inject(data, dict(part))
            except NxError as exc:
                named = exc.key if isinstance(exc, FormatError) else None
                if named is not None and any(k == named for k, _v in part):
                    reasons[named] = exc.message
                    bad.add(named)
                    part = [(k, v) for k, v in part if k != named]
                elif len(part) == 1:
                    reasons[part[0][0]] = exc.message
                    bad.add(part[0][0])
                    break
                # Kalan yine ikiye bölünür: sonraki çağrılar küçülür (eklentinin işi yazılan satır sayısıyla büyür).
                if len(part) <= 1:
                    continue
                mid = len(part) // 2
                stack.append(part[mid:])
                part = part[:mid]
                continue
            break
    return bad


def _injects(plugin: FormatPlugin, data: bytes, translations: Mapping[str, str]) -> bool:
    """Eklenti bu çevirilerle dosyayı yazabiliyor mu (reddi `False`)?"""
    try:
        plugin.inject(data, translations)
    except NxError:
        return False
    return True


def _apply_group(
    data: bytes,
    group: list[TextFileRef],
    translations: Mapping[str, Mapping[str, str]],
    *,
    skip: int,
    result: ExportResult,
) -> bytes:
    for ref in group:
        plugin = plugin_for_kind(ref.format, ref.title_id)
        if plugin is None:
            raise ExportError(f"'{ref.path}' için format eklentisi yok ({ref.format}).")
        tr = translations[ref.path]
        inner = nested.split(ref.path)[skip:]

        def transform(d: bytes, p: FormatPlugin = plugin, t: Mapping[str, str] = tr, path: str = ref.path) -> bytes:
            return _inject_tolerant(p, d, t, path, result)

        try:
            data = nested.replace_inner(data, inner, transform)
        except OperationCancelled:
            raise
        except NxError as exc:
            raise ExportError(f"'{ref.path}' yazılamadı: {exc.message}", exc.hint) from None
    return data


def _verify_group(
    data: bytes,
    group: list[TextFileRef],
    translations: Mapping[str, Mapping[str, str]],
    *,
    skip: int,
    result: ExportResult,
    original: bytes | None = None,
) -> None:
    """Yazılan dosyayı eklentinin kendi okuyucusuyla geri okur: metinler yazılanla aynı olmalı ve (`original`
    verilmişse) satır kümesi orijinalinkiyle aynı kalmalı. Çeviriye karışan bir satır sonu ya da ayraç dosyayı
    bölüyorsa oyun dosyayı okuyamaz; burada yakalanır ve mod üretilmez."""
    for ref in group:
        plugin = plugin_for_kind(ref.format, ref.title_id)
        assert plugin is not None
        inner = nested.split(ref.path)[skip:]
        try:
            got = {e.key: e.source for e in plugin.extract(nested.open_inner(data, inner))}
            before: frozenset[str] | set[str] | None = result.original_keys.get(ref.path)
            if before is None and original is not None:
                before = {e.key for e in plugin.extract(nested.open_inner(original, inner))}
        except NxError as exc:
            raise ExportError(f"'{ref.path}' yazıldıktan sonra okunamadı: {exc.message}") from None
        if before is not None and set(got) != before:
            gained, lost = sorted(set(got) - before), sorted(before - set(got))
            parts = []
            if gained:
                parts.append(f"fazladan {len(gained)} satır ({', '.join(gained[:3])})")
            if lost:
                parts.append(f"eksik {len(lost)} satır ({', '.join(lost[:3])})")
            raise ExportError(
                f"'{ref.path}' yazıldıktan sonra satır kümesi orijinalinden farklı: {'; '.join(parts)}.",
                "Mod üretilmedi. Çevirilerde satır sonu ya da dosya biçimini bozan bir karakter olabilir; "
                "Kontrol Et → Sorunlar'da satır sonu ve şüpheli çeviri bulgularına bakın.",
            )
        dropped = result.dropped_keys.get(ref.path, frozenset())
        reordered = result.reordered_keys.get(ref.path, frozenset())
        wrong = [
            k
            for k, text in translations[ref.path].items()
            if k not in dropped
            and (
                placeholders.renumber(got.get(k, "")) != placeholders.renumber(text)
                if k in reordered
                else got.get(k) != text
            )
        ]
        if wrong:
            raise ContainerError(
                f"'{ref.path}' doğrulanamadı: {len(wrong)} metin beklenen değerde değil.",
                "Mod üretilmedi. Bu bir hatadır; hata kaydı dosyasını geliştiriciyle paylaşın.",
            )


def _export_psb_archive(
    tree: ContentTree,
    top: str,
    group: list[TextFileRef],
    *,
    translations: Mapping[str, Mapping[str, str]],
    root: Path,
    result: ExportResult,
) -> list[tuple[Path, bytes]]:
    """PSB arşivindeki (mdf) değişen üyeleri gevşek dosya olarak, dizinden çıkarılmış girdileriyle verir.

    8 GB'lık veri dosyasına (`.bin`) dokunulmaz. Oyun, dizinde kaydı olmayan dosyayı dosya
    sisteminde (RomFS katmanında) arar; bu yüzden değişen üyelerin girdisi `.psb.m` dizininden
    çıkarılır ve üyenin kendisi (mdf kodlu) aynı yolda verilir. Cihazda doğrulandı (docs/formats/psb.md).
    """
    try:
        archive = member_reader(tree).psb_archive(top)
    except NxError as exc:
        raise ExportError(f"'{top}' okunamadı: {exc.message}", exc.hint) from None
    by_member: dict[str, list[TextFileRef]] = {}
    for ref in group:
        by_member.setdefault(nested.split(ref.path)[1], []).append(ref)
    changed: dict[str, bytes] = {}
    for member, refs in sorted(by_member.items()):
        try:
            original = archive.read(member)
        except NxError as exc:
            raise ExportError(f"'{top}' içindeki '{member}' okunamadı: {exc.message}", exc.hint) from None
        data = _apply_group(original, refs, translations, skip=2, result=result)
        if data == original:
            result.unchanged_files += 1
            continue
        _verify_group(data, refs, translations, skip=2, result=result, original=original)
        encoded = psb_archive.encode(data, member, archive.key)
        if psb_archive.decode(encoded, member, archive.key) != data:
            raise ExportError(f"'{member}' arşiv biçimine doğru kodlanamadı.")
        changed[member] = encoded
    if not changed:
        return []
    index = archive.index_without(set(changed))
    check = psb_archive.PsbArchive(top, index, tree.view.open(psb_archive.PsbArchive.data_name(top)), archive.key)
    if set(check.entries) != set(archive.entries) - set(changed):
        raise ExportError(f"'{top}' dizini doğrulanamadı.")
    outputs = [(root / safe_relative_path(top), index)]
    outputs += [(root / safe_relative_path(member), blob) for member, blob in sorted(changed.items())]
    return outputs


def _export_member_archive(
    tree: ContentTree,
    top: str,
    group: list[TextFileRef],
    *,
    translations: Mapping[str, Mapping[str, str]],
    root: Path,
    result: ExportResult,
    extra: Mapping[str, bytes] | None = None,
) -> list[tuple[Path, bytes]]:
    """NNI, CPK veya WAD arşivini değişen üyeleriyle yeniden kurar.

    NNI: orijinal `.na` korunur, değişen üyeler sonuna eklenir; `.ni` dizini ve `.na` birlikte verilir.
    CPK: değişen dosyalar sıkıştırılmadan konmuş tüm arşiv verilir. WAD: tüm arşiv, üyeler aynı sırada.
    Hepsi yeniden açılıp doğrulanır.
    """
    reader = member_reader(tree)
    archive: nni.NniArchive | cpk.CpkFile | wad.WadArchive
    try:
        if top.lower().endswith(nni.INDEX_SUFFIX):
            archive = reader.nni(top)
        elif top.lower().endswith(wad.SUFFIX):
            archive = reader.wad(top)
        else:
            archive = reader.cpk(top)
    except NxError as exc:
        raise ExportError(f"'{top}' okunamadı: {exc.message}", exc.hint) from None
    by_member: dict[str, list[TextFileRef]] = {}
    for ref in group:
        by_member.setdefault(nested.split(ref.path)[1], []).append(ref)
    changed: dict[str, bytes] = {}
    for member, refs in sorted(by_member.items()):
        try:
            original = archive.read(member)
        except NxError as exc:
            raise ExportError(f"'{top}' içindeki '{member}' okunamadı: {exc.message}", exc.hint) from None
        data = _apply_group(original, refs, translations, skip=2, result=result)
        if data == original:
            result.unchanged_files += 1
            continue
        _verify_group(data, refs, translations, skip=2, result=result, original=original)
        changed[member] = data
    for member, data in sorted((extra or {}).items()):  # eklentilerin hazır ürettiği üyeler (ör. çevrilmiş resimler)
        try:
            same = archive.read(member) == data
        except NxError as exc:
            raise ExportError(f"'{top}' içindeki '{member}' okunamadı: {exc.message}", exc.hint) from None
        if same:
            result.unchanged_files += 1
        else:
            changed[member] = data
    if not changed:
        return []
    try:
        if isinstance(archive, nni.NniArchive):
            index, blob = archive.rebuild(changed)
            check: nni.NniArchive | cpk.CpkFile | wad.WadArchive = nni.NniArchive(top, index, MemoryStorage(blob))
            outputs = [
                (root / safe_relative_path(top), index),
                (root / safe_relative_path(nni.data_name(top)), blob),
            ]
        elif isinstance(archive, wad.WadArchive):
            built = archive.rebuild(changed)
            check = wad.WadArchive(MemoryStorage(built), top)
            outputs = [(root / safe_relative_path(top), built)]
        else:
            built = archive.rebuild(changed)
            check = cpk.CpkFile(MemoryStorage(built), top)
            outputs = [(root / safe_relative_path(top), built)]
        wrong = [m for m, data in changed.items() if check.read(m) != data]
    except NxError as exc:
        raise ExportError(f"'{top}' yeniden kurulamadı: {exc.message}", exc.hint) from None
    if wrong or set(check.entries) != set(archive.entries):
        raise ExportError(f"'{top}' arşivi doğrulanamadı.")
    return outputs


def _export_plugin_archives(
    tree: ContentTree,
    reader: MemberReader,
    archive_format: ArchiveFormat,
    batch: list[tuple[str, list[TextFileRef]]],
    *,
    translations: Mapping[str, Mapping[str, str]],
    root: Path,
    result: ExportResult,
    extra: Mapping[str, Mapping[str, bytes]],
) -> list[tuple[Path, bytes]]:
    """Eklenti arşivlerinin (`archive_formats()` kancası) değişen üyelerini eklentinin `rebuild`'iyle yazar.

    Bir oyundaki aynı biçimli bütün arşivlerin değişiklikleri birlikte verilir: eklenti değişikliği başka bir arşive
    (ör. güncellemenin arşivine) koyabilir. `extra`, `derived_files`'ın bu arşivler için ürettiği üyelerdir; arşivde
    yoksa yeni üye olarak verilir. Dönen dosyalar oyunun üstüne bindirilip yeniden açılır (`_verify_plugin_archives`).
    """
    changes: dict[str, dict[str, bytes]] = {}
    for top, group in batch:
        try:
            archive = reader.plugin_archive(top)
            listed = archive.members()
        except NxError as exc:
            raise ExportError(f"'{top}' okunamadı: {exc.message}", exc.hint) from None
        by_member: dict[str, list[TextFileRef]] = {}
        for ref in group:
            by_member.setdefault(nested.split(ref.path)[1], []).append(ref)
        for member, refs in sorted(by_member.items()):
            try:
                original = archive.read(member)
            except NxError as exc:
                raise ExportError(f"'{top}' içindeki '{member}' okunamadı: {exc.message}", exc.hint) from None
            data = _apply_group(original, refs, translations, skip=2, result=result)
            if data == original:
                result.unchanged_files += 1
                continue
            _verify_group(data, refs, translations, skip=2, result=result, original=original)
            changes.setdefault(top, {})[member] = data
        for member, data in sorted(extra.get(top, {}).items()):  # eklentinin hazır ürettiği üyeler (ör. yazı tipi)
            if member in listed:
                try:
                    same = archive.read(member) == data
                except NxError as exc:
                    raise ExportError(f"'{top}' içindeki '{member}' okunamadı: {exc.message}", exc.hint) from None
                if same:
                    result.unchanged_files += 1
                    continue
            changes.setdefault(top, {})[member] = data
    if not changes:
        return []
    game = RomFsFiles(tree.view)
    try:
        built = archive_format.rebuild(changes, game)
        outputs = [(root / safe_relative_path(path), data) for path, data in sorted(built.items())]
    except NxError as exc:
        raise ExportError(f"{archive_format.label} yeniden kurulamadı: {exc.message}", exc.hint) from None
    _verify_plugin_archives(archive_format, game, built, changes)
    return outputs


def _verify_plugin_archives(
    archive_format: ArchiveFormat,
    game: GameFiles,
    built: Mapping[str, bytes],
    changes: Mapping[str, Mapping[str, bytes]],
) -> None:
    """Yeniden kurulan arşivleri oyunun üstüne bindirip eklentinin okuyucusuyla açar: her değişiklik dönen
    arşivlerden birinde aynen okunmalı, oyunda zaten var olan arşivden üye düşmemeli."""
    overlay = OverlayFiles(game, built)
    rebuilt = [path for path in sorted(built) if path.lower().endswith(archive_format.suffixes)]
    try:
        opened = {path: archive_format.open(overlay, path) for path in rebuilt}
        lost = {
            path: sorted(set(archive_format.open(game, path).members()) - set(opened[path].members()))
            for path in rebuilt
            if path in game.files
        }
    except NxError as exc:
        raise ExportError(f"Yeniden kurulan {archive_format.label} açılamadı: {exc.message}", exc.hint) from None
    for path, names in lost.items():
        if names:
            raise ExportError(
                f"'{path}' yeniden kurulurken {len(names)} üye düştü ({', '.join(names[:3])}).",
                "Mod üretilmedi. Eklentinin arşiv biçimi hatalı olabilir; eklentinin yazarına bildirin.",
            )
    for top, members in sorted(changes.items()):
        for member, data in sorted(members.items()):
            if not any(_reads_back(opened[path], member, data) for path in rebuilt):
                raise ExportError(
                    f"'{top}{nested.SEPARATOR}{member}' yeniden kurulan arşivde doğrulanamadı.",
                    "Mod üretilmedi. Eklentinin arşiv biçimi değişikliği yazmadı; eklentinin yazarına bildirin.",
                )


def _reads_back(archive: MemberArchive, member: str, data: bytes) -> bool:
    """Üye bu arşivde aynen okunuyor mu? Üye bu arşivde yoksa (okuyucu hata verir) False: değişiklik başka bir çıktı
    arşivinde aranır, hiçbirinde yoksa çağıran mod üretmeden hata verir."""
    try:
        return archive.read(member) == data
    except NxError:
        return False


def patch_pak_name(top: str) -> str:
    """Yama pak'ının RomFS yolu: orijinalin yanında, adı `_P` ile biter (Unreal önceliği)."""
    folder, _, name = top.rpartition("/")
    stem = name[: -len(".pak")]
    if stem.endswith("_P"):
        stem = stem[:-2]
    return f"{folder}/{stem}_NXCeviri_P.pak" if folder else f"{stem}_NXCeviri_P.pak"


def _export_pak(
    tree: ContentTree,
    top: str,
    group: list[TextFileRef],
    *,
    translations: Mapping[str, Mapping[str, str]],
    root: Path,
    result: ExportResult,
) -> tuple[Path, bytes] | None:
    """Pak içindeki değişen dosyalardan bir yama pak'ı üretir; orijinal pak'a dokunulmaz."""
    try:
        pak = PakFile(tree.view.open(top), top)
    except NxError as exc:
        raise ExportError(f"'{top}' okunamadı: {exc.message}", exc.hint) from None
    by_member: dict[str, list[TextFileRef]] = {}
    for ref in group:
        by_member.setdefault(nested.split(ref.path)[1], []).append(ref)
    files: dict[str, bytes] = {}
    for member, refs in sorted(by_member.items()):
        try:
            original = pak.read(member)
        except NxError as exc:
            raise ExportError(f"'{top}' içindeki '{member}' okunamadı: {exc.message}", exc.hint) from None
        data = _apply_group(original, refs, translations, skip=2, result=result)
        if data == original:
            result.unchanged_files += 1
            continue
        _verify_group(data, refs, translations, skip=2, result=result, original=original)
        files[relative_to_mount(pak.mount_point, member)] = data
    if not files:
        return None
    built = build_patch_pak(pak.mount_point, files, pak.version)
    check = PakFile(MemoryStorage(built), "yama")
    for name, data in files.items():
        full = check._normalize(name)
        if check.read(full) != data:
            raise ExportError(f"Yama pak'ı doğrulanamadı: {name}")
    if f"{top[: -len('.pak')]}.sig" in tree.view.files:
        result.warnings.append(
            f"{top} imzalı (.sig dosyası var). Oyun imzasız yama pak'larını reddedebilir; böyle olursa çeviri görünmez."
        )
    return root / safe_relative_path(patch_pak_name(top)), built
