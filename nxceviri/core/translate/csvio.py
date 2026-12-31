"""Çeviri tablosunun TXT veya XLSX (Excel) olarak dışa ve içe aktarılması (dış redaksiyon ve dış çeviri).

**Redaksiyon TXT:** UTF-8 (BOM'lu), sekme ayraçlı, altı sütun: `orijinal`, `çeviri`, `düzeltme`, `grup`,
`anahtar`, `durum`. **Redaksiyon XLSX (varsayılan):** Excel'de açılan, aynı altı sütunlu çalışma sayfası.
**Çeviri TXT/XLSX:** Aynı düzen, ancak üçüncü sütunun adı `yeni çeviri`; dış çevirmen/model yalnızca bu sütunu
doldurur. İki biçimde de boş bırakılan satırın mevcut çevirisi olduğu gibi kalır.
`grup` (ör. “UI”, “Dialogue”, dosya adı), `anahtar` (satırın oyun içindeki anahtar / ad alanı kimliği) ve
`durum` yalnızca salt okunur bağlamdır: redaksiyon modeli metnin menü mü, konuşma cümlesi mi, hangi sahneye
veya nesneye ait olduğunu bunlardan anlar; hiçbir zaman değiştirilmez ve içe aktarmada çeviriye yazılmaz.
Dosyada veritabanı satır kimliği yoktur; içe aktarırken satırlar `(orijinal, çeviri)` çiftiyle (varsa `anahtar`
ve `grup` ipuçlarıyla), olmazsa benzersiz orijinal metinle eşleşir. Bu biçimler, çeviri metnindeki kontrol
kodlarını ve tırnakları modelin bozmasını engeller.

**CSV (eski biçim, yalnızca içe aktarma):** sütunlar `id, anahtar, orijinal, ceviri`; satırlar kimlikle eşleşir.

Tüm biçimlerde içe aktarma, sohbet modellerinin tipik sapmalarına dayanıklıdır: ``` kod bloğu, öndeki
açıklama, noktalı virgül ayraç (CSV), "çeviri"/"translation" gibi sütun adları, `[1]` gibi bozulmuş kodlar.
Her metin model çıktısıyla aynı onarım ve temizlikten geçer; kontrol kodları uymayan, orijinali projedekinden
farklı veya eşleşmeyen satırlar yazılmaz, sayılıp kullanıcıya gösterilir.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from nxceviri.core.errors import NxError
from nxceviri.core.project import TranslationRow, row_group
from nxceviri.core.qa.checks import KIND_LABELS, SEVERITY_LABELS, QaIssue
from nxceviri.core.translate import placeholders
from nxceviri.core.translate.cleanup import clean_output
from nxceviri.core.translate.runner import match_edges, repair_codes
from nxceviri.core.translate.status import STATUS_LABELS, Status

COLUMNS = ("id", "anahtar", "orijinal", "ceviri")
TXT_COLUMNS = ("orijinal", "çeviri", "düzeltme", "grup", "anahtar", "durum")
TRANSLATION_COLUMNS = ("orijinal", "çeviri", "yeni çeviri", "grup", "anahtar", "durum")
#: Kontrol Et bulgularının dosyası: redaksiyon sütunları + salt okunur `bulgu` (en sonda).
FINDING_COLUMNS = (*TXT_COLUMNS, "bulgu")

_ID_NAMES = {"id", "kimlik", "no", "satir", "satır"}
_SOURCE_NAMES = {"orijinal", "özgün", "ozgun", "kaynak", "source", "original", "ingilizce", "english"}
_CORRECTION_NAMES = {
    "düzeltme",
    "duzeltme",
    "correction",
    "fix",
    "revised",
    "yeni ceviri",
    "yeni çeviri",
}
_TEXT_NAMES = {
    "ceviri",
    "çeviri",
    "ceviri (duzeltilmis)",
    "çeviri (düzeltilmiş)",
    "duzeltilmis",
    "düzeltilmiş",
    "duzeltilmis ceviri",
    "düzeltilmiş çeviri",
    "yeni",
    "yeni ceviri",
    "yeni çeviri",
    "translation",
    "revised",
    "revised translation",
    "target",
    "turkce",
    "türkçe",
    "turkish",
}
_GROUP_NAMES = {
    "grup",
    "grup adi",
    "grup adı",
    "group",
    "group name",
    "koleksiyon",
    "collection",
    "kategori",
    "category",
    "bağlam",
    "baglam",
    "context",
    "dosya",
    "file",
}
#: Salt okunur bağlam sütunu: satırın anahtar / ad alanı kimliği.
_KEY_NAMES = {
    "anahtar",
    "key",
    "ad alanı",
    "ad alani",
    "namespace",
    "key / namespace",
    "key/namespace",
    "anahtar / ad alanı",
    "anahtar / ad alani",
}
#: Salt okunur bağlam sütunu: satırın çeviri durumu (Çevrilmedi, Makine, Redakte, Onaylandı, Hatalı).
_STATUS_NAMES = {"durum", "status", "state"}
#: Salt okunur bağlam sütunu: bulgu dosyasındaki `bulgu`. İçe aktarmada okunmaz ve düzeltmeye karışmaz.
_FINDING_NAMES = {"bulgu", "bulgular", "finding", "findings", "issue", "issues", "sorun", "sorunlar"}
_FENCE_RE = re.compile(r"^\s*```[\w-]*\s*$")


class CsvError(NxError):
    """CSV dosyası okunamadı veya yazılamadı."""


def row_key(row: TranslationRow) -> str:
    """Satırın okunur anahtar / ad alanı bağlamı (Key / Namespace).

    `context` yalnızca ad alanı önekiyse (`key` = `context/...`), ikisini birlikte taşıyan `key` verilir;
    aksi hâlde çeviri tablosundaki gibi `context or key` döner.
    """
    if row.context and row.key.startswith(f"{row.context}/"):
        return row.key
    return row.context or row.key


def row_status(row: TranslationRow) -> str:
    """Satırın okunur durum etiketi."""
    try:
        return STATUS_LABELS[Status(row.status)]
    except ValueError:
        return str(row.status)


def _label(row: TranslationRow) -> str:
    return row_key(row)


def _row_cells(row: TranslationRow) -> tuple[str, str, str, str, str, str]:
    return (row.source, row.translation, "", row_group(row), row_key(row), row_status(row))


def rows_csv(rows: Sequence[TranslationRow]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(COLUMNS)
    for r in rows:
        writer.writerow([r.id, _label(r), r.source, r.translation])
    return out.getvalue()


def _escape_txt(value: str) -> str:
    """TXT hücresi: satır sonu, sekme ve ters bölü kaçışlanır; her satır tek satırda kalır."""
    return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def _unescape_txt(value: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value) and value[i + 1] in "\\trn":
            out.append({"\\": "\\", "t": "\t", "r": "\r", "n": "\n"}[value[i + 1]])
            i += 2
        else:
            out.append(value[i])
            i += 1
    return "".join(out)


def _rows_table_txt(rows: Sequence[TranslationRow], columns: Sequence[str]) -> str:
    lines = ["\t".join(columns)]
    lines += ["\t".join(_escape_txt(v) for v in _row_cells(r)) for r in rows]
    return "\r\n".join(lines) + "\r\n"


def rows_txt(rows: Sequence[TranslationRow]) -> str:
    """TXT tablosu: `orijinal`, `çeviri`, `düzeltme` (boş), `grup`, `anahtar`, `durum`."""
    return _rows_table_txt(rows, TXT_COLUMNS)


def rows_translation_txt(rows: Sequence[TranslationRow]) -> str:
    """Dış çeviri TXT tablosu: `orijinal`, `çeviri`, `yeni çeviri` (boş), `grup`, `anahtar`, `durum`.

    Düzen redaksiyonla aynıdır; yalnızca üçüncü sütunun adı dış çevirmene ne beklendiğini söyler.
    """
    return _rows_table_txt(rows, TRANSLATION_COLUMNS)


# --- XLSX (Excel) --------------------------------------------------------------------------------

_XLSX_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
#: XML 1.0'ın izin vermediği denetim karakterleri (oyun metinlerinde ham hâlde gelebilir).
_ILLEGAL_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _xlsx_text(value: str) -> str:
    return escape(_ILLEGAL_XML_RE.sub("", value))


def _col_letter(index: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    out = ""
    n = index + 1
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def table_xlsx(header: Sequence[str], rows: Sequence[Sequence[str]], *, sheet: str = "Redaksiyon") -> bytes:
    """Dört (veya daha çok) sütunlu bir XLSX dosyası üretir; hücreler satır sonlarını korur.

    Bağımlılık yok: Office Open XML'in gereken en küçük parçaları (çalışma kitabı, stil, çalışma sayfası)
    doğrudan yazılır. Başlık satırı kalın ve dondurulmuştur; metin hücreleri kaydırılır.
    """
    header = list(header)
    width = max(len(header), 3)
    body: list[str] = []
    for r_index, cells in enumerate([header, *rows], start=1):
        style = 1 if r_index == 1 else 2
        items = []
        for c_index in range(width):
            value = cells[c_index] if c_index < len(cells) else ""
            ref = f"{_col_letter(c_index)}{r_index}"
            items.append(
                f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{_xlsx_text(value)}</t></is></c>'
            )
        body.append(f'<row r="{r_index}">{"".join(items)}</row>')
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    col_widths = (45, 52, 52, 24, 36, 15, 42)
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{col_widths[i - 1] if i <= len(col_widths) else 30}" customWidth="1"/>'
        for i in range(1, width + 1)
    )
    sheet_xml = (
        f'{head}<worksheet xmlns="{_XLSX_NS}">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        f"<cols>{cols_xml}</cols>"
        f"<sheetData>{''.join(body)}</sheetData></worksheet>"
    )
    workbook = (
        f'{head}<workbook xmlns="{_XLSX_NS}" xmlns:r="{_REL_NS}">'
        f'<sheets><sheet name="{_xlsx_text(sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    styles = (
        f'{head}<styleSheet xmlns="{_XLSX_NS}">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment vertical="top" wrapText="1"/></xf>'
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )
    content_types = (
        f'{head}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    root_rels = (
        f'{head}<Relationships xmlns="{_PKG_REL_NS}">'
        '<Relationship Id="rId1" '
        f'Type="{_REL_NS}/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_rels = (
        f'{head}<Relationships xmlns="{_PKG_REL_NS}">'
        f'<Relationship Id="rId1" Type="{_REL_NS}/worksheet" Target="worksheets/sheet1.xml"/>'
        f'<Relationship Id="rId2" Type="{_REL_NS}/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        z.writestr("xl/styles.xml", styles)
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return out.getvalue()


def rows_xlsx(rows: Sequence[TranslationRow]) -> bytes:
    """XLSX tablosu: `orijinal`, `çeviri`, `düzeltme` (boş), `grup`, `anahtar`, `durum`."""
    return table_xlsx(TXT_COLUMNS, [_row_cells(r) for r in rows])


def rows_translation_xlsx(rows: Sequence[TranslationRow]) -> bytes:
    """Dış çeviri XLSX tablosu: `orijinal`, `çeviri`, `yeni çeviri` (boş), `grup`, `anahtar`, `durum`."""
    return table_xlsx(
        TRANSLATION_COLUMNS,
        [_row_cells(r) for r in rows],
        sheet="Çeviri",
    )


_UNSAFE_NAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def safe_name(group: str) -> str:
    """Grup adının Windows dosya adında kullanılabilir hâli."""
    return _UNSAFE_NAME_RE.sub("_", group).strip(" ._") or "grup"


def group_rows(rows: Sequence[TranslationRow]) -> dict[str, list[TranslationRow]]:
    """Satırları gruplarına ayırır (gruplar ilk geçtikleri sırayla, satırlar tablodaki sırayla)."""
    groups: dict[str, list[TranslationRow]] = {}
    for r in rows:
        groups.setdefault(row_group(r), []).append(r)
    return groups


def rows_per_part(total: int, parts: int) -> int:
    """`total` satırı `parts` dengeli parçaya bölmek için parça başına satır (yukarı yuvarlanır); bölünmüyorsa 0.

    Satır sayısı parça sayısından azsa sonuç 1'dir; yazıcı boş parça dosyası üretmez.
    """
    if parts < 2 or total <= 0:
        return 0
    return -(-total // parts)


@dataclass(frozen=True)
class FilePlan:
    """Dışa aktarmanın üreteceği dosyaların önizlemesi."""

    files: int  # toplam dosya sayısı
    groups: int  # kaç grup (gruplama kapalıysa 1)
    max_rows: int  # bir dosyadaki en çok satır
    per_group: tuple[int, ...]  # her grubun dosya sayısı


def file_plan(sizes: Sequence[int], parts: int = 0, *, by_group: bool = True) -> FilePlan:
    """`sizes` (grup başına satır sayısı) için yazıcının tam olarak kaç dosya üreteceğini hesaplar.

    `by_group` kapalıysa tüm satırlar tek küme sayılır; `parts` < 2 ise bölünmez.
    """
    sets = list(sizes) if by_group else [sum(sizes)]
    if not sets:
        sets = [0]
    per_group: list[int] = []
    biggest = 0
    for total in sets:
        size = rows_per_part(total, parts) or max(total, 1)
        per_group.append(max(-(-total // size), 1))
        biggest = max(biggest, min(size, total))
    return FilePlan(sum(per_group), len(sets), biggest, tuple(per_group))


@dataclass(frozen=True)
class PlannedFile:
    """Dışa aktarmanın üreteceği tek dosya: ad eki (uzantısız) ve içereceği satırlar."""

    suffix: str  # "" | "_UI" | "_001" | "_UI_001": kaydedilen adın gövdesine eklenir
    rows: Sequence[TranslationRow]


def plan_files(
    rows: Sequence[TranslationRow],
    *,
    by_group: bool = False,
    parts: int = 0,
    part_rows: int = 0,
    groups: Mapping[str, Sequence[TranslationRow]] | None = None,
) -> list[PlannedFile]:
    """Yazıcının üreteceği dosyaların listesi (ad eki + satırlar); `_write_parts` ve önizleme aynı hesabı kullanır.

    `groups`: gruplama açıksa önceden hesaplanmış `group_rows(rows)` (büyük projede her seferinde yeniden kurulmasın).
    """
    if by_group:
        sets: list[tuple[str, Sequence[TranslationRow]]] = [
            (f"_{safe_name(g)}", rs) for g, rs in (groups if groups is not None else group_rows(rows)).items()
        ]
    else:
        sets = [("", rows)]
    planned: list[PlannedFile] = []
    for base, items in sets:
        size = rows_per_part(len(items), parts) if parts > 1 else part_rows
        size = size if size > 0 else max(len(items), 1)
        chunks = [items[i : i + size] for i in range(0, len(items), size)] or [items]
        if len(chunks) <= 1:
            planned.append(PlannedFile(base, chunks[0]))
            continue
        width = max(3, len(str(len(chunks))))
        planned += [PlannedFile(f"{base}_{i:0{width}d}", chunk) for i, chunk in enumerate(chunks, 1)]
    return planned


def _write_parts(
    rows: Sequence[TranslationRow],
    path: Path,
    part_rows: int,
    by_group: bool,
    *,
    parts: int = 0,
    kind: str,
    render: Callable[[Sequence[TranslationRow]], bytes],
) -> list[Path]:
    jobs = [
        (path.with_name(f"{path.stem}{f.suffix}{path.suffix}"), f.rows)
        for f in plan_files(rows, by_group=by_group, parts=parts, part_rows=part_rows)
    ]
    try:
        for target, chunk in jobs:
            target.write_bytes(render(chunk))
    except OSError as exc:
        raise CsvError(
            f"{kind} dosyası yazılamadı: {exc.strerror or exc}", "Başka bir klasör seçin veya dosya açıksa kapatın."
        ) from exc
    return [t for t, _ in jobs]


#: Dışa aktarma kipleri (dosyanın sütunlarını ve hazır talimatı belirler).
MODE_REDACTION = "redaction"
MODE_TRANSLATION = "translation"
MODE_FINDINGS = "findings"


def without_empty_source(rows: Sequence[TranslationRow]) -> list[TranslationRow]:
    """Kaynağı boş satırlar dışarıda kalır: çevrilecek bir şey yoktur (içe aktarma etkilenmez)."""
    return [r for r in rows if r.source.strip()]


def preview_table(
    rows: Sequence[TranslationRow],
    *,
    mode: str = MODE_REDACTION,
    notes: Mapping[int, str] | None = None,
    limit: int = 20,
) -> tuple[tuple[str, ...], list[tuple[str, ...]]]:
    """Bir dosyanın ilk `limit` satırı: yazıcının yazacağı başlıklar ve hücreler (yalnızca gösterilenler hazırlanır)."""
    header = {MODE_TRANSLATION: TRANSLATION_COLUMNS, MODE_FINDINGS: FINDING_COLUMNS}.get(mode, TXT_COLUMNS)
    found = notes or {}
    body: list[tuple[str, ...]] = []
    for r in rows[:limit]:
        cells = _row_cells(r)
        body.append((*cells, found.get(r.id, "")) if mode == MODE_FINDINGS else cells)
    return header, body


def finding_notes(issues: Sequence[QaIssue]) -> dict[int, str]:
    """Satır kimliği → o satırın bütün bulguları (`bulgu` sütunu): "<Önem> <tür>: <ileti> | …".

    Satırlar bulguların ilk göründüğü sırayla (tablodaki sıra) gelir; boşluk, sekme ve satır sonları tek boşluğa
    inerek hücrenin tek satırda kalması sağlanır.
    """
    parts: dict[int, list[str]] = {}
    for issue in issues:
        kind = KIND_LABELS.get(issue.kind, issue.kind)
        text = " ".join(f"{SEVERITY_LABELS.get(issue.severity, '')} {kind}: {issue.message}".split())
        parts.setdefault(issue.row_id, []).append(text)
    return {row_id: " | ".join(texts) for row_id, texts in parts.items()}


def rows_findings_txt(rows: Sequence[TranslationRow], notes: Mapping[int, str]) -> str:
    """Bulgu TXT tablosu: `orijinal`, `çeviri`, `düzeltme` (boş), `grup`, `anahtar`, `durum`, `bulgu`."""
    lines = ["\t".join(FINDING_COLUMNS)]
    lines += ["\t".join(_escape_txt(v) for v in (*_row_cells(r), notes.get(r.id, ""))) for r in rows]
    return "\r\n".join(lines) + "\r\n"


def rows_findings_xlsx(rows: Sequence[TranslationRow], notes: Mapping[int, str]) -> bytes:
    """Bulgu XLSX tablosu: redaksiyon sütunları ve sonda `bulgu` (bkz. `rows_findings_txt`)."""
    return table_xlsx(
        FINDING_COLUMNS,
        [(*_row_cells(r), notes.get(r.id, "")) for r in rows],
        sheet="Bulgular",
    )


def export_findings_txt(
    rows: Sequence[TranslationRow],
    notes: Mapping[int, str],
    path: Path,
    part_rows: int = 0,
    *,
    by_group: bool = False,
    parts: int = 0,
) -> list[Path]:
    """Bulgulu satırları TXT olarak yazar; dosya adlandırma ve parçalama `export_txt` ile aynıdır."""
    return _write_parts(
        rows,
        path,
        part_rows,
        by_group,
        parts=parts,
        kind="TXT",
        render=lambda items: rows_findings_txt(items, notes).encode("utf-8-sig"),
    )


def export_findings_xlsx(
    rows: Sequence[TranslationRow],
    notes: Mapping[int, str],
    path: Path,
    part_rows: int = 0,
    *,
    by_group: bool = False,
    parts: int = 0,
) -> list[Path]:
    """Bulgulu satırları XLSX olarak yazar; dosya adlandırma ve parçalama `export_xlsx` ile aynıdır."""
    return _write_parts(
        rows, path, part_rows, by_group, parts=parts, kind="XLSX", render=lambda items: rows_findings_xlsx(items, notes)
    )


def export_csv(
    rows: Sequence[TranslationRow], path: Path, part_rows: int = 0, *, by_group: bool = False, parts: int = 0
) -> list[Path]:
    """Satırları CSV olarak yazar (eski biçim; yalnızca geriye uyum için).

    `by_group` ise her grup ayrı dosyaya (`ad_Dialogue.csv`) yazılır; `part_rows` > 0 ise her dosya en çok o kadar
    satırlık parçalara bölünür (`ad_001.csv`, gruplu `ad_Dialogue_001.csv`).
    """
    return _write_parts(
        rows,
        path,
        part_rows,
        by_group,
        parts=parts,
        kind="CSV",
        render=lambda items: rows_csv(items).encode("utf-8-sig"),
    )


def export_txt(
    rows: Sequence[TranslationRow], path: Path, part_rows: int = 0, *, by_group: bool = False, parts: int = 0
) -> list[Path]:
    """Satırları dört sütunlu TXT tablosu olarak yazar (bkz. `rows_txt`).

    Dosya adlandırma ve parçalama `export_csv` ile aynıdır (`ad_001.txt`, gruplu `ad_Dialogue_001.txt`).
    """
    return _write_parts(
        rows,
        path,
        part_rows,
        by_group,
        parts=parts,
        kind="TXT",
        render=lambda items: rows_txt(items).encode("utf-8-sig"),
    )


def export_xlsx(
    rows: Sequence[TranslationRow], path: Path, part_rows: int = 0, *, by_group: bool = False, parts: int = 0
) -> list[Path]:
    """Satırları Excel'de açılan dört sütunlu XLSX tablosu olarak yazar (bkz. `rows_xlsx`).

    Dosya adlandırma ve parçalama `export_txt` ile aynıdır (`ad_001.xlsx`, gruplu `ad_Dialogue_001.xlsx`).
    """
    return _write_parts(rows, path, part_rows, by_group, parts=parts, kind="XLSX", render=rows_xlsx)


def export_translation_txt(
    rows: Sequence[TranslationRow], path: Path, part_rows: int = 0, *, by_group: bool = False, parts: int = 0
) -> list[Path]:
    """Satırları dış çeviri TXT tablosu olarak yazar (bkz. `rows_translation_txt`).

    Dosya adlandırma ve parçalama `export_txt` ile aynıdır (`ad_001.txt`, gruplu `ad_Dialogue_001.txt`).
    """
    return _write_parts(
        rows,
        path,
        part_rows,
        by_group,
        parts=parts,
        kind="TXT",
        render=lambda items: rows_translation_txt(items).encode("utf-8-sig"),
    )


def export_translation_xlsx(
    rows: Sequence[TranslationRow], path: Path, part_rows: int = 0, *, by_group: bool = False, parts: int = 0
) -> list[Path]:
    """Satırları dış çeviri XLSX tablosu olarak yazar (bkz. `rows_translation_xlsx`).

    Dosya adlandırma ve parçalama `export_txt` ile aynıdır (`ad_001.xlsx`, gruplu `ad_Dialogue_001.xlsx`).
    """
    return _write_parts(rows, path, part_rows, by_group, parts=parts, kind="XLSX", render=rows_translation_xlsx)


def revision_prompt(instruction: str = "") -> str:
    """Dışa aktarılan CSV ile birlikte dış modele verilecek hazır istem."""
    lines = [
        "Ekteki CSV dosyası bir video oyununun İngilizce metinlerini (orijinal sütunu) ve Türkçe çevirilerini "
        "(ceviri sütunu) içeriyor. Çevirileri redakte et: anlamı orijinale sadık, doğal ve akıcı Türkçe olsun; "
        "yazım, dil bilgisi ve noktalama hatalarını düzelt.",
        "",
        "Kurallar:",
        "1. Yalnızca “ceviri” sütununu değiştir; id, anahtar ve orijinal sütunlarına dokunma.",
        "2. Satır ekleme, silme, birleştirme veya sıralarını değiştirme; her id bir kez ve aynı sırada kalsın.",
        "3. ⟦1⟧, ⟦2⟧ gibi işaretler oyunun kontrol kodlarıdır (satır sonu, renk, oyuncu adı…). Her birini "
        "aynen, orijinaldekiyle aynı sayıda ve anlamca doğru yerde tut; yeni kod veya HTML etiketi ekleme.",
        "4. İyi olan çeviriyi olduğu gibi bırak; bir satırın metnini başka satıra taşıma.",
        "5. Sonucu aynı sütun başlıklarıyla (id, anahtar, orijinal, ceviri), virgülle ayrılmış ve her alanı çift "
        "tırnak içinde, eksiksiz bir CSV olarak ver; açıklama ekleme.",
    ]
    if instruction.strip():
        lines += ["", "Ek talimat:", instruction.strip()]
    return "\n".join(lines)


def revision_prompt_txt(instruction: str = "") -> str:
    """Dışa aktarılan altı sütunlu TXT ile birlikte dış modele verilecek hazır istem."""
    lines = [
        "Ekteki TXT dosyası bir video oyununun metinlerini altı sütun hâlinde içeriyor: “orijinal” (İngilizce "
        "kaynak), “çeviri” (mevcut Türkçe çeviri), “düzeltme” (boş), “grup” (dosya/tablo), “anahtar” (metnin "
        "oyun içindeki kimliği / ad alanı) ve “durum” (mevcut durum). Görevin yalnızca “düzeltme” sütununu "
        "doldurmak: anlamı orijinale sadık, doğal ve akıcı Türkçe olsun; yazım, dil bilgisi ve noktalama "
        "hatalarını düzelt.",
        "",
        "Kurallar:",
        "1. Yalnızca “düzeltme” sütununu doldur; “orijinal”, “çeviri”, “grup”, “anahtar” ve “durum” sütunlarını "
        "hiç değiştirme.",
        "2. “grup” ve “anahtar” sütunları bağlamdır: metnin oyunun neresinde kullanıldığını söyler (ör. “UI” "
        "menü, düğme veya etiket; “Dialogue” konuşma cümlesi; ad alanı / anahtar adı sahne, konuşmacı, eşya "
        "veya yetenek bağlamını verir). Üslubu buna göre seç: UI satırlarını cümle gibi değil kısa menü/etiket "
        "metni gibi, Dialogue satırlarını doğal konuşma cümlesi gibi düzelt.",
        "3. Düzeltme gerekmeyen satırda “düzeltme” sütununu boş bırak (üçüncü sütuna bir şey yazma); “grup”, "
        "“anahtar” ve “durum” sütunlarını aynen koru. Boş düzeltme, mevcut çevirinin olduğu gibi kalacağı "
        "anlamına gelir.",
        "4. Satır ekleme, silme, birleştirme veya sıralarını değiştirme; her metin tek satırda kalsın.",
        "5. ⟦1⟧, ⟦2⟧ gibi işaretler oyunun kontrol kodlarıdır (satır sonu, renk, oyuncu adı…). Her birini "
        "aynen, orijinaldekiyle aynı sayıda ve anlamca doğru yerde tut; yeni kod veya HTML etiketi ekleme.",
        "6. Hücre içindeki \\n, \\t ve \\\\ yazıları satır sonu, sekme ve ters bölü kodlarıdır; bunları aynen "
        "koru, gerçek satır sonu veya sekmeye çevirme.",
        "7. Yanıtı yalnızca dosyanın kendisi olarak ver: önce başlık satırı (orijinal, çeviri, düzeltme, grup, "
        "anahtar ve durum adları sekmeyle ayrılmış), sonra satırlar. Açıklama, ``` çiti veya başka metin ekleme.",
    ]
    if instruction.strip():
        lines += ["", "Ek talimat:", instruction.strip()]
    return "\n".join(lines)


_FINDING_RULE = (
    "“bulgu” sütunu yalnızca bilgi içindir: satırda denetimin bulduğu sorunları söyler. Değiştirme; "
    "düzeltmeyi “düzeltme” sütununa yaz ve bulguyu giderecek biçimde düzelt."
)


def _with_finding_columns(prompt: str) -> str:
    prompt = prompt.replace("altı sütun hâlinde", "yedi sütun hâlinde", 1)
    prompt = prompt.replace(
        "ve “durum” (mevcut durum).",
        "“durum” (mevcut durum) ve “bulgu” (denetimin bulduğu sorunlar).",
        1,
    )
    prompt = prompt.replace("anahtar ve durum adları", "anahtar, durum ve bulgu adları", 1)
    prompt = prompt.replace("aynı altı sütunlu", "aynı yedi sütunlu", 1)
    return prompt.replace("altı sütunlu TXT", "yedi sütunlu TXT", 1)


def findings_prompt_txt(instruction: str = "") -> str:
    """Bulgu TXT dosyasıyla birlikte verilecek istem: redaksiyon istemi artı `bulgu` sütunu kuralı."""
    return _with_finding_rule(_with_finding_columns(revision_prompt_txt(instruction)), instruction)


def findings_prompt_xlsx(instruction: str = "") -> str:
    """Bulgu XLSX dosyasıyla birlikte verilecek istem (bkz. `findings_prompt_txt`)."""
    return _with_finding_rule(_with_finding_columns(revision_prompt_xlsx(instruction)), instruction)


def _with_finding_rule(prompt: str, instruction: str) -> str:
    """İstemin kural listesinin sonuna `bulgu` kuralını numaralı ekler (ek talimat varsa ondan önce)."""
    head, sep, tail = prompt.partition("\n\nEk talimat:") if instruction.strip() else (prompt, "", "")
    numbered = [line for line in head.splitlines() if line[:1].isdigit() and line[1:3] == ". "]
    number = len(numbered) + 1
    return f"{head}\n{number}. {_FINDING_RULE}{sep}{tail}"


def revision_prompt_xlsx(instruction: str = "") -> str:
    """Dışa aktarılan altı sütunlu XLSX (Excel) dosyasıyla birlikte verilecek hazır istem."""
    lines = [
        "Ekteki XLSX (Excel) dosyası bir video oyununun metinlerini altı sütun hâlinde içeriyor: “orijinal” "
        "(İngilizce kaynak), “çeviri” (mevcut Türkçe çeviri), “düzeltme” (boş), “grup” (dosya/tablo), "
        "“anahtar” (metnin oyun içindeki kimliği / ad alanı) ve “durum” (mevcut durum). Görevin yalnızca "
        "“düzeltme” sütununu doldurmak: anlamı orijinale sadık, doğal ve akıcı Türkçe olsun; yazım, dil bilgisi "
        "ve noktalama hatalarını düzelt.",
        "",
        "Kurallar:",
        "1. Yalnızca “düzeltme” sütununu doldur; “orijinal”, “çeviri”, “grup”, “anahtar” ve “durum” sütunlarını "
        "hiç değiştirme.",
        "2. “grup” ve “anahtar” sütunları bağlamdır: metnin oyunun neresinde kullanıldığını söyler (ör. “UI” "
        "menü, düğme veya etiket; “Dialogue” konuşma cümlesi; ad alanı / anahtar adı sahne, konuşmacı, eşya "
        "veya yetenek bağlamını verir). Üslubu buna göre seç: UI satırlarını cümle gibi değil kısa menü/etiket "
        "metni gibi, Dialogue satırlarını doğal konuşma cümlesi gibi düzelt.",
        "3. Düzeltme gerekmeyen satırda “düzeltme” hücresini boş bırak; “grup”, “anahtar” ve “durum” hücrelerini "
        "aynen koru. Boş düzeltme, mevcut çevirinin olduğu gibi kalacağı anlamına gelir.",
        "4. Satır ekleme, silme, birleştirme veya sıralarını değiştirme; her metin kendi satırında kalsın.",
        "5. ⟦1⟧, ⟦2⟧ gibi işaretler oyunun kontrol kodlarıdır (satır sonu, renk, oyuncu adı…). Her birini "
        "aynen, orijinaldekiyle aynı sayıda ve anlamca doğru yerde tut; yeni kod veya HTML etiketi ekleme.",
        "6. Hücre içindeki gerçek satır sonlarını koru; düzeltme hücresine fazladan satır ekleme.",
        "7. Yanıtı aynı altı sütunlu XLSX dosyası olarak ver (indirilebilir ek); açıklama veya başka dosya "
        "ekleme. Dosyayı veremiyorsan altı sütunlu TXT olarak da verebilirsin.",
    ]
    if instruction.strip():
        lines += ["", "Ek talimat:", instruction.strip()]
    return "\n".join(lines)


def translation_prompt_txt(instruction: str = "") -> str:
    """Dışa aktarılan altı sütunlu çeviri TXT dosyasıyla birlikte dış modele verilecek hazır istem."""
    lines = [
        "Ekteki TXT dosyası bir video oyununun metinlerini altı sütun hâlinde içeriyor: “orijinal” (İngilizce "
        "kaynak), “çeviri” (mevcut Türkçe çeviri; henüz çevrilmemişse boş), “yeni çeviri” (boş), “grup” "
        "(dosya/tablo), “anahtar” (metnin oyun içindeki kimliği / ad alanı) ve “durum” (mevcut durum). Görevin "
        "“yeni çeviri” sütununu doldurmak: anlamı orijinale sadık, doğal ve akıcı Türkçe çeviriler yaz.",
        "",
        "Kurallar:",
        "1. Yalnızca “yeni çeviri” sütununu doldur; “orijinal”, “çeviri”, “grup”, “anahtar” ve “durum” "
        "sütunlarını hiç değiştirme.",
        "2. “grup” ve “anahtar” sütunları bağlamdır: metnin oyunun neresinde kullanıldığını söyler (ör. “UI” "
        "menü, düğme veya etiket; “Dialogue” konuşma cümlesi; ad alanı / anahtar adı sahne, konuşmacı, eşya "
        "veya yetenek bağlamını verir). Üslubu buna göre seç: UI satırlarını cümle gibi değil kısa menü/etiket "
        "metni gibi, Dialogue satırlarını doğal konuşma cümlesi gibi çevir.",
        "3. Mevcut “çeviri” zaten doğru ve doğalsa “yeni çeviri” sütununu boş bırak; boş hücre, mevcut çevirinin "
        "olduğu gibi kalacağı anlamına gelir. “çeviri” boş olan satırları mutlaka doldur.",
        "4. Satır ekleme, silme, birleştirme veya sıralarını değiştirme; her metin tek satırda kalsın.",
        "5. ⟦1⟧, ⟦2⟧ gibi işaretler oyunun kontrol kodlarıdır (satır sonu, renk, oyuncu adı…). Her birini "
        "orijinaldekiyle aynı sayıda ve anlamca doğru yerde tut; yeni kod veya HTML etiketi ekleme.",
        "6. Hücre içindeki \\n, \\t ve \\\\ yazıları satır sonu, sekme ve ters bölü kodlarıdır; bunları aynen "
        "koru, gerçek satır sonu veya sekmeye çevirme.",
        "7. Yanıtı yalnızca dosyanın kendisi olarak ver: önce başlık satırı (orijinal, çeviri, yeni çeviri, "
        "grup, anahtar ve durum adları sekmeyle ayrılmış), sonra satırlar. Açıklama, ``` çiti veya başka metin "
        "ekleme.",
    ]
    if instruction.strip():
        lines += ["", "Ek talimat:", instruction.strip()]
    return "\n".join(lines)


def translation_prompt_xlsx(instruction: str = "") -> str:
    """Dışa aktarılan altı sütunlu çeviri XLSX (Excel) dosyasıyla birlikte verilecek hazır istem."""
    lines = [
        "Ekteki XLSX (Excel) dosyası bir video oyununun metinlerini altı sütun hâlinde içeriyor: “orijinal” "
        "(İngilizce kaynak), “çeviri” (mevcut Türkçe çeviri; henüz çevrilmemişse boş), “yeni çeviri” (boş), "
        "“grup” (dosya/tablo), “anahtar” (metnin oyun içindeki kimliği / ad alanı) ve “durum” (mevcut durum). "
        "Görevin “yeni çeviri” sütununu doldurmak: anlamı orijinale sadık, doğal ve akıcı Türkçe çeviriler yaz.",
        "",
        "Kurallar:",
        "1. Yalnızca “yeni çeviri” sütununu doldur; “orijinal”, “çeviri”, “grup”, “anahtar” ve “durum” "
        "sütunlarını hiç değiştirme.",
        "2. “grup” ve “anahtar” sütunları bağlamdır: metnin oyunun neresinde kullanıldığını söyler (ör. “UI” "
        "menü, düğme veya etiket; “Dialogue” konuşma cümlesi; ad alanı / anahtar adı sahne, konuşmacı, eşya "
        "veya yetenek bağlamını verir). Üslubu buna göre seç: UI satırlarını cümle gibi değil kısa menü/etiket "
        "metni gibi, Dialogue satırlarını doğal konuşma cümlesi gibi çevir.",
        "3. Mevcut “çeviri” zaten doğru ve doğalsa “yeni çeviri” hücresini boş bırak; boş hücre, mevcut çevirinin "
        "olduğu gibi kalacağı anlamına gelir. “çeviri” boş olan satırları mutlaka doldur.",
        "4. Satır ekleme, silme, birleştirme veya sıralarını değiştirme; her metin kendi satırında kalsın.",
        "5. ⟦1⟧, ⟦2⟧ gibi işaretler oyunun kontrol kodlarıdır (satır sonu, renk, oyuncu adı…). Her birini "
        "orijinaldekiyle aynı sayıda ve anlamca doğru yerde tut; yeni kod veya HTML etiketi ekleme.",
        "6. Hücre içindeki gerçek satır sonlarını koru; yeni çeviri hücresine fazladan satır ekleme.",
        "7. Yanıtı aynı altı sütunlu XLSX dosyası olarak ver (indirilebilir ek); açıklama veya başka dosya "
        "ekleme. Dosyayı veremiyorsan altı sütunlu TXT olarak da verebilirsin.",
    ]
    if instruction.strip():
        lines += ["", "Ek talimat:", instruction.strip()]
    return "\n".join(lines)


@dataclass(frozen=True)
class CsvRow:
    entry_id: int | None  # TXT'de kimlik yoktur; satır (orijinal, çeviri) çiftiyle eşleşir
    source: str | None  # dosyada orijinal sütunu yoksa None
    text: str
    correction: str | None = None  # TXT'de "düzeltme" sütunu (boş = değişiklik yok); CSV'de None
    group: str = ""  # TXT/XLSX'te salt okunur bağlam (ör. "UI"); eşleşmede yalnızca ipucu olarak kullanılır
    key: str = ""  # TXT/XLSX'te salt okunur bağlam (anahtar / ad alanı); eşleşmede ipucu olarak kullanılır


def _norm(name: str) -> str:
    return " ".join(name.strip().strip("\ufeff").casefold().split())


def _strip_fences(text: str) -> str:
    return "\n".join(line for line in text.lstrip("\ufeff").splitlines() if not _FENCE_RE.match(line))


def _header(lines: list[str]) -> tuple[int, str, list[str]] | None:
    """Başlık satırı: (satır no, ayraç, normalleştirilmiş sütun adları). Modelin öndeki açıklamaları atlanır."""
    for i, line in enumerate(lines):
        for delimiter in (",", ";", "\t", "|"):
            if delimiter not in line:
                continue
            names = [_norm(c) for c in next(csv.reader([line], delimiter=delimiter))]
            if any(n in _ID_NAMES for n in names) and any(n in _TEXT_NAMES for n in names):
                return i, delimiter, names
    return None


def parse_csv(text: str) -> list[CsvRow]:
    """CSV metnini satırlara ayırır; başlık bulunamazsa `CsvError`."""
    lines = _strip_fences(text).splitlines()
    found = _header(lines)
    if found is None:
        raise CsvError(
            "CSV dosyasında “id” ve “ceviri” sütunları bulunamadı.",
            "Başlık satırı “id, anahtar, orijinal, ceviri” olmalı; sütun adlarını değiştirmeden geri yükleyin.",
        )
    start, delimiter, header = found
    reader = csv.reader(io.StringIO("\n".join(lines[start + 1 :])), delimiter=delimiter)
    id_col = next(i for i, h in enumerate(header) if h in _ID_NAMES)  # _header ikisinin de varlığını denetledi
    text_col = next(i for i, h in enumerate(header) if h in _TEXT_NAMES)
    source_col = next((i for i, h in enumerate(header) if h in _SOURCE_NAMES), None)
    out: list[CsvRow] = []
    for cells in reader:
        if not any(c.strip() for c in cells):
            continue
        if len(cells) <= max(id_col, text_col):
            raise CsvError(
                f"CSV dosyasının {start + 1 + reader.line_num}. satırında sütun eksik.",
                "Modelin çıktısı yarıda kesilmiş veya tırnaklar bozulmuş olabilir; o bölümü yeniden isteyin.",
            )
        try:
            entry_id = int(cells[id_col].strip())
        except ValueError as exc:
            raise CsvError(
                f"CSV dosyasının {start + 1 + reader.line_num}. satırındaki kimlik bir sayı değil: "
                f"“{cells[id_col][:40]}”.",
                "id sütunu değiştirilmemiş olmalı.",
            ) from exc
        source = cells[source_col] if source_col is not None and source_col < len(cells) else None
        out.append(CsvRow(entry_id, source, cells[text_col]))
    return out


@dataclass(frozen=True)
class _Layout:
    """TXT/XLSX sütun düzeni (başlık satırından çözülür)."""

    source: int
    text: int
    correction: int
    group: int | None  # eski üç sütunlu dosyalarda None
    key: int | None = None  # salt okunur bağlam: anahtar / ad alanı
    total: int = 3  # başlıktaki toplam sütun sayısı (`bulgu` ve `durum` dahil)


_DEFAULT_LAYOUT = _Layout(0, 1, 2, None, None, 3)


def _txt_layout(cells: Sequence[str]) -> _Layout | None:
    """Başlık satırıysa sütun düzeni; değilse `None`. Adlar İngilizceye çevrilse de tanınır."""
    names = [_norm(c) for c in cells]
    source = next((i for i, n in enumerate(names) if n in _SOURCE_NAMES), None)
    # “yeni çeviri” hem metin hem düzeltme adı olabilir; düzeltme sütunu sayılmasın diye önce yalın adlar aranır.
    text = next((i for i, n in enumerate(names) if n in _TEXT_NAMES and n not in _CORRECTION_NAMES), None)
    if text is None:
        text = next((i for i, n in enumerate(names) if n in _TEXT_NAMES), None)
    if source is None or text is None:
        return None
    group = next((i for i, n in enumerate(names) if n in _GROUP_NAMES), None)
    key = next((i for i, n in enumerate(names) if n in _KEY_NAMES), None)
    correction = next((i for i, n in enumerate(names) if i != text and n in _CORRECTION_NAMES), None)
    if correction is None:
        # Yalnızca “yeni çeviri” sütunu varsa (mevcut çeviri sütunu silinmişse) o sütun hem metin hem düzeltmedir;
        # aksi hâlde sıradaki sütun düzeltme sayılır.
        correction = text if names[text] in _CORRECTION_NAMES else text + 1
    if group is None and len(names) >= 4:
        used = {source, text, correction} | ({key} if key is not None else set())
        unknown_after = [
            i
            for i in range(correction + 1, len(names))
            if i not in used and names[i] not in _FINDING_NAMES and names[i] not in _STATUS_NAMES
        ]
        if unknown_after:
            group = unknown_after[-1]  # adı tanınmasa da düzeltmeden sonraki bilinmeyen sütun bağlamdır
    total = max(len(names), source + 1, text + 1, correction + 1)
    return _Layout(source, text, correction, group, key, total)


def _layout_values(cells: Sequence[str], layout: _Layout) -> tuple[str, str, str, str, str]:
    """Hücreleri (orijinal, çeviri, düzeltme, grup, anahtar) sırasına yerleştirir.

    Eksik sütunlar boş sayılır. Beklenenden fazla sekme varsa fazlalık düzeltmeye katılır (modelin metne
    yazdığı gerçek sekme); `bulgu` ve `durum` sütunları salt okunurdur ve atlanır.
    """
    if len(cells) > layout.total:
        extra = len(cells) - layout.total
        c = layout.correction
        cells = [*cells[:c], "\t".join(cells[c : c + 1 + extra]), *cells[c + 1 + extra :]]
    padded = [*cells, *([""] * (layout.total - len(cells)))]
    group = padded[layout.group] if layout.group is not None else ""
    key = padded[layout.key] if layout.key is not None else ""
    return padded[layout.source], padded[layout.text], padded[layout.correction], group, key


def parse_txt(text: str) -> list[CsvRow]:
    """Altı (eski dosyalarda üç/dört) sütunlu TXT tablosunu satırlara ayırır (`CsvRow.entry_id` None).

    Başlık satırı, ``` çiti ve modelin öndeki/sondaki açıklamaları atlanır. Başlık varsa sütun sırası oradan
    okunur; `grup`, `anahtar` ve `durum` sütunları salt okunur bağlamdır. Hücrelerdeki `\\n`, `\\t`, `\\\\`
    kaçışları çözülür; başlıksız eski dosyalarda fazladan sekmeler (modelin metne yazdığı gerçek sekme)
    düzeltme sütununa katılır.
    """
    lines = _strip_fences(text).lstrip("\ufeff").splitlines()
    layout: _Layout | None = None
    out: list[CsvRow] = []
    for line in lines:
        if not line.strip():
            continue
        cells = line.split("\t")
        if not out and layout is None:
            found = _txt_layout(cells)
            if found is not None:
                layout = found
                continue
        if len(cells) < 2:
            continue  # modelin açıklama satırı
        source, target, correction, group, key = _layout_values(cells, layout or _DEFAULT_LAYOUT)
        out.append(
            CsvRow(
                None,
                _unescape_txt(source),
                _unescape_txt(target),
                _unescape_txt(correction),
                _unescape_txt(group),
                _unescape_txt(key),
            )
        )
    if not out:
        raise CsvError(
            "TXT dosyasında “orijinal”, “çeviri”, “düzeltme” sütunlu bir satır bulunamadı.",
            "Dosya sekme ayraçlı olmalı; dışa aktarılan dosyayı sütun başlıklarını değiştirmeden geri yükleyin.",
        )
    return out


def _xlsx_zip(data: bytes) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise CsvError(
            "XLSX dosyası açılamadı (bozuk veya şifreli).",
            "Dosyayı Excel'de açıp “Farklı kaydet” ile yeniden kaydedin.",
        ) from exc


def _xlsx_sheet_path(z: zipfile.ZipFile) -> str:
    """İlk çalışma sayfasının paket içi yolu (Excel farklı adlandırabilir)."""
    try:
        # Kullanıcının seçtiği yerel dosya; dış varlık çözümü yok, yalnızca paket içi metin okunur.
        workbook = ET.fromstring(z.read("xl/workbook.xml"))  # noqa: S314
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))  # noqa: S314
    except (KeyError, ET.ParseError):
        return "xl/worksheets/sheet1.xml"
    sheet = workbook.find(f".//{{{_XLSX_NS}}}sheet")
    rid = sheet.get(f"{{{_REL_NS}}}id") if sheet is not None else None
    for rel in rels.findall(f"{{{_PKG_REL_NS}}}Relationship"):
        if rel.get("Id") == rid:
            target = (rel.get("Target") or "").lstrip("/")
            return target if target.startswith("xl/") else f"xl/{target}"
    return "xl/worksheets/sheet1.xml"


def _xlsx_shared_strings(z: zipfile.ZipFile) -> list[str]:
    try:
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))  # noqa: S314
    except (KeyError, ET.ParseError):
        return []
    return ["".join(t.text or "" for t in si.iter(f"{{{_XLSX_NS}}}t")) for si in root.findall(f"{{{_XLSX_NS}}}si")]


def _xlsx_cell_text(cell: ET.Element, shared: Sequence[str]) -> str:
    if cell.get("t") == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(f"{{{_XLSX_NS}}}t"))
    value = cell.find(f"{{{_XLSX_NS}}}v")
    if value is None:
        return ""
    raw = value.text or ""
    if cell.get("t") == "s":
        try:
            return shared[int(raw)]
        except (ValueError, IndexError):
            return ""
    return raw


def _xlsx_col_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref.upper())
    if not letters:
        return -1
    n = 0
    for ch in letters.group(0):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def xlsx_table(data: bytes) -> list[list[str]]:
    """XLSX dosyasının ilk çalışma sayfası: boş olmayan satırlar, hücre metinleri sütun sırasıyla.

    Hücrelerdeki gerçek satır sonları korunur, paylaşılan metinler (Excel'in `sharedStrings`) ve satır içi metinler
    okunur. Bozuk dosyada `CsvError`.
    """
    with _xlsx_zip(data) as z:
        shared = _xlsx_shared_strings(z)
        sheet_path = _xlsx_sheet_path(z)
        try:
            root = ET.fromstring(z.read(sheet_path))  # noqa: S314
        except KeyError as exc:
            raise CsvError(
                "XLSX dosyasında çalışma sayfası bulunamadı.",
                "Dosyayı Excel'de açıp yeniden kaydedin.",
            ) from exc
        except ET.ParseError as exc:
            raise CsvError(
                "XLSX dosyasının çalışma sayfası okunamadı.",
                "Dosyayı Excel'de açıp yeniden kaydedin.",
            ) from exc
        table: list[list[str]] = []
        for row in root.iter(f"{{{_XLSX_NS}}}row"):
            by_col: dict[int, str] = {}
            for cell in row.findall(f"{{{_XLSX_NS}}}c"):
                index = _xlsx_col_index(cell.get("r", ""))
                if index >= 0:
                    by_col[index] = _xlsx_cell_text(cell, shared)
            if by_col:
                table.append([by_col.get(i, "") for i in range(max(by_col) + 1)])
    return [line for line in table if any(c.strip() for c in line)]


def parse_xlsx(data: bytes) -> list[CsvRow]:
    """XLSX çalışma sayfasını redaksiyon satırlarına çevirir.

    Başlık (`orijinal`, `çeviri`, `düzeltme`, `grup`) varsa atlanır ve sütun sırası oradan okunur; yoksa bütün
    satırlar üç sütunlu eski düzenle veri sayılır. `grup` salt okunur bağlamdır; çeviriye yazılmaz.
    """
    rows = xlsx_table(data)
    layout = _DEFAULT_LAYOUT
    start = 0
    for i, line in enumerate(rows):
        found = _txt_layout(line)
        if found is not None:
            layout = found
            start = i + 1
            break
    out: list[CsvRow] = []
    for line in rows[start:]:
        if len(line) < 2:
            continue
        source, target, correction, group, key = _layout_values(line, layout)
        out.append(CsvRow(None, source, target, correction, group, key))
    if not out:
        raise CsvError(
            "XLSX dosyasında “orijinal”, “çeviri”, “düzeltme” sütunlu bir satır bulunamadı.",
            "Dosyayı dışa aktarılan tabloyu sütun başlıklarını değiştirmeden geri yükleyin.",
        )
    return out


def _decode(raw: bytes, name: str) -> str:
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    # cp1254 her baytı çözemeyebilir (ör. 0x81)
    raise CsvError(f"Dosyanın karakter kodlaması tanınmadı: {name}", "Dosyayı UTF-8 olarak kaydedin.")


def _read_text(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CsvError(f"Dosya okunamadı: {path.name} ({exc.strerror or exc})") from exc
    return _decode(raw, path.name)


def read_csv(path: Path) -> list[CsvRow]:
    text = _read_text(path)
    try:
        return parse_csv(text)
    except CsvError as exc:
        raise CsvError(f"{path.name}: {exc.message}", exc.hint) from exc


def read_xlsx(path: Path) -> list[CsvRow]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CsvError(f"Dosya okunamadı: {path.name} ({exc.strerror or exc})") from exc
    try:
        return parse_xlsx(raw)
    except CsvError as exc:
        raise CsvError(f"{path.name}: {exc.message}", exc.hint) from exc


def read_revision_file(path: Path) -> list[CsvRow]:
    """Redaksiyon dosyasını biçimine göre okur: XLSX, TXT (dört sütun; eski dosyalarda üç) veya eski CSV (id'li).

    Uzantıya güvenmek yerine içeriğe bakılır: dosya bir ZIP paketiyle (PK) başlıyorsa XLSX, CSV başlığı
    (`id` + çeviri sütunu) varsa CSV, dosyada hiç sekme yoksa yine CSV (bozuk CSV'nin hatası CSV'ye göre
    verilsin), aksi hâlde TXT okunur. Böylece `.txt` kaydedilmiş eski CSV dosyaları da çalışmaya devam eder.
    """
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CsvError(f"Dosya okunamadı: {path.name} ({exc.strerror or exc})") from exc
    if raw.startswith(b"PK\x03\x04"):
        try:
            return parse_xlsx(raw)
        except CsvError as exc:
            raise CsvError(f"{path.name}: {exc.message}", exc.hint) from exc
    text = _decode(raw, path.name)
    lines = _strip_fences(text).splitlines()
    is_csv = _header(lines) is not None or not any("\t" in line for line in lines)
    try:
        return parse_csv(text) if is_csv else parse_txt(text)
    except CsvError as exc:
        raise CsvError(f"{path.name}: {exc.message}", exc.hint) from exc


#: Pencereye bırakılınca içe aktarılan dosya uzantıları (dış redaksiyon / dış çeviri).
REVISION_SUFFIXES = (".txt", ".xlsx", ".csv")


def revision_file_kind(path: Path) -> str:
    """Dosya dış çeviri mi (`MODE_TRANSLATION`: başlıkta “yeni çeviri”) yoksa redaksiyon mu (`MODE_REDACTION`).

    Yalnızca başlığa bakılır (XLSX'te ilk satır, metinde ilk dolu satır); okunamayan dosya redaksiyon sayılır ve
    asıl hatayı içe aktarma penceresi söyler.
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return MODE_REDACTION
    if raw.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                sheet = archive.read("xl/worksheets/sheet1.xml").decode("utf-8", "replace")
                shared = (
                    archive.read("xl/sharedStrings.xml").decode("utf-8", "replace")
                    if "xl/sharedStrings.xml" in archive.namelist()
                    else ""
                )
        except (zipfile.BadZipFile, KeyError):
            return MODE_REDACTION
        first_row = sheet.split("</row>", 1)[0]
        head = first_row if 't="s"' not in first_row else first_row + shared
    else:
        try:
            text = _decode(raw, path.name)
        except CsvError:
            return MODE_REDACTION
        head = next((line for line in _strip_fences(text).splitlines() if line.strip()), "")
    return MODE_TRANSLATION if "yeni çeviri" in _norm(head) else MODE_REDACTION


@dataclass
class CsvPlan:
    """İçe aktarmada ne olacağı: yazılacaklar ve yazılmayacakların nedenleri."""

    found: int = 0
    changes: list[tuple[int, str]] = field(default_factory=list)
    unchanged: int = 0
    empty: int = 0
    approved: int = 0  # değişecek satırlardan onaylı olanlar
    cleaned: int = 0  # onarım/temizlikten geçerek değişenler
    unknown: int = 0  # kimliği projede yok (CSV)
    no_correction: int = 0  # TXT/XLSX'te “düzeltme” hücresi boş: çeviri olduğu gibi kalır
    unmatched: int = 0  # TXT/XLSX satırı projedeki bir satırla eşleşmedi (birden çok aday dahil)
    same_content: int = 0  # dosyada tek satırı olan, aynı içerikli kardeş satırlara yayılarak değişenler
    source_mismatch: list[int] = field(default_factory=list)
    code_problems: list[tuple[int, str]] = field(default_factory=list)  # (satır kimliği, sorun)
    rejected: dict[int, str] = field(
        default_factory=dict
    )  # kodu uymadığı için yazılmayan satır kimliği → dosyadaki metin
    matched_lines: set[int] = field(default_factory=set)  # projeyle eşleşen dosya satırlarının sırası (csv_rows dizini)

    @property
    def skipped(self) -> int:
        """Yazılmayacak satır sayısı: kodu uymayan, orijinali farklı, kimliği/eşi olmayan ve boş çeviriler."""
        return len(self.code_problems) + len(self.source_mismatch) + self.unknown + self.unmatched + self.empty


def _same_text(a: str, b: str) -> bool:
    return " ".join(a.split()) == " ".join(b.split())


def _group_key(value: str) -> str:
    return " ".join(value.split()).casefold()


def _key_norm(value: str) -> str:
    return " ".join(value.split()).casefold()


def _row_keys(r: TranslationRow) -> tuple[str, ...]:
    """Satırın eşleştirilebileceği normalleştirilmiş anahtar biçimleri (`row_key`, `r.key`, `r.context`)."""
    vals = {_key_norm(row_key(r)), _key_norm(r.key)}
    if r.context:
        vals.add(_key_norm(r.context))
    vals.discard("")
    return tuple(vals)


class _TxtMatcher:
    """TXT/XLSX satırlarını (orijinal, çeviri) çiftiyle eşleştirir; kimlik olmadığı için sırayla tüketir.

    Aynı metin bir oyunda çok kez geçebilir (ör. “Yes” → “Evet”); çifti aynı olan satırlar dosyadaki sırayla
    eşleşir. Çift aynıysa önce `anahtar`, sonra `grup` sütunu hangi satırın kastedildiğini ayırır. Çift tutmazsa
    orijinale bakılır: serbest adaylar (anahtar/grup daraltıyorsa daraltılmış) tek ise ya da hepsinin mevcut
    çevirisi aynı ise (ör. hepsi boş) dosya birini diğerinden ayıramaz; çiftteki gibi proje sırasıyla tüketilir.
    Adayların çevirileri farklıysa tahmin edilmez; son olarak benzersiz çeviri metni denenir. `anahtar` ve `grup`
    yalnızca ipucudur, hiçbir zaman zorunlu değildir.

    `siblings` dosyanın ayıramadığı kardeşleri verir: aynı normalleştirilmiş (orijinal, çeviri) çiftine sahip,
    henüz eşleşmemiş satırlar (`plan_import` yayını için).
    """

    def __init__(self, rows: Sequence[TranslationRow]) -> None:
        self._used: set[int] = set()
        self._by_pair: dict[tuple[str, str], list[TranslationRow]] = {}
        self._by_pair_group: dict[tuple[str, str, str], list[TranslationRow]] = {}
        self._by_pair_key: dict[tuple[str, str, str], list[TranslationRow]] = {}
        self._by_source: dict[str, list[TranslationRow]] = {}
        self._by_source_key: dict[tuple[str, str], list[TranslationRow]] = {}
        self._by_text: dict[str, list[TranslationRow]] = {}
        for r in rows:
            source = " ".join(r.source.split())
            text = " ".join(r.translation.split())
            self._by_pair.setdefault((source, text), []).append(r)
            self._by_pair_group.setdefault((source, text, _group_key(row_group(r))), []).append(r)
            self._by_source.setdefault(source, []).append(r)
            self._by_text.setdefault(text, []).append(r)
            for rk in _row_keys(r):
                self._by_pair_key.setdefault((source, text, rk), []).append(r)
                self._by_source_key.setdefault((source, rk), []).append(r)

    def _free(self, candidates: Sequence[TranslationRow]) -> list[TranslationRow]:
        return [r for r in candidates if r.id not in self._used]

    def _take(self, r: TranslationRow) -> TranslationRow:
        self._used.add(r.id)
        return r

    def _unique(self, candidates: Sequence[TranslationRow], group: str) -> TranslationRow | None:
        free = self._free(candidates)
        if group:
            same = [r for r in free if _group_key(row_group(r)) == group]
            if same:
                free = same
        if free and len({" ".join(r.translation.split()) for r in free}) == 1:
            # tek aday ya da hepsi aynı çeviriye sahip (dosya ayıramaz): proje sırasıyla; farklıysa tahmin yok
            return self._take(free[0])
        return None

    def siblings(self, row: TranslationRow, by_group: bool) -> list[TranslationRow]:
        """`row` ile aynı (orijinal, çeviri) çiftine (ve istenirse grubuna) sahip, henüz tüketilmemiş satırlar."""
        key = (" ".join(row.source.split()), " ".join(row.translation.split()))
        group = _group_key(row_group(row))
        free = self._free(self._by_pair.get(key, []))
        return [r for r in free if not by_group or _group_key(row_group(r)) == group]

    def take(self, row: TranslationRow) -> None:
        self._used.add(row.id)

    def match_exact_key(self, source: str, text: str, group: str, key: str) -> TranslationRow | None:
        """(orijinal, çeviri, anahtar) üçlüsü (verildiyse grubuyla) tutan ilk serbest satır."""
        kn = _key_norm(key)
        if not kn:
            return None
        src = " ".join(source.split())
        txt = " ".join(text.split())
        free = self._free(self._by_pair_key.get((src, txt, kn), []))
        if not free:
            return None
        grp = _group_key(group)
        if grp:
            same = [r for r in free if _group_key(row_group(r)) == grp]
            if same:
                return self._take(same[0])
        return self._take(free[0])

    def match_exact(
        self, source: str, text: str, group: str = "", *, with_group: bool | None = None
    ) -> TranslationRow | None:
        """(orijinal, çeviri) çifti (verildiyse grubuyla) tutan ilk serbest satır.

        `with_group`: True yalnızca (orijinal, çeviri, grup) üçlüsüne, False yalnızca çifte bakar; verilmezse önce
        üçlü sonra çift denenir. `plan_import` önce bütün satırları üçlüyle, kalanları çiftle eşler: grubu tutan satır
        başka bir dosya satırının çift eşleşmesiyle kapılmasın."""
        src = " ".join(source.split())
        txt = " ".join(text.split())
        grp = _group_key(group)
        if grp and with_group is not False:
            free = self._free(self._by_pair_group.get((src, txt, grp), []))
            if free:
                return self._take(free[0])  # aynı üçlüden birden çok varsa dosya sırasıyla
        if with_group:
            return None
        pair = self._by_pair.get((src, txt))
        free = self._free(pair) if pair else []
        if free:
            return self._take(free[0])  # aynı çiftten birden çok varsa dosya sırasıyla
        return None

    def match_key(self, source: str, group: str, key: str) -> TranslationRow | None:
        """Aynı orijinal ve aynı anahtardaki ilk serbest satır (çeviri değişmiş olsa bile kararlıdır)."""
        kn = _key_norm(key)
        if not kn:
            return None
        free = self._free(self._by_source_key.get((" ".join(source.split()), kn), []))
        if not free:
            return None
        grp = _group_key(group)
        if grp:
            same = [r for r in free if _group_key(row_group(r)) == grp]
            if same:
                return self._take(same[0])
        return self._take(free[0])

    def match_group(self, source: str, group: str) -> TranslationRow | None:
        """Aynı orijinal ve aynı gruptaki ilk serbest satır (çevirilerine bakılmaz: mevcut duruma bağlı olmaz).

        Orijinali aynı satırlarda grup, çeviri metni değiştikten sonra bile satırı ayıran tek kararlı ipucudur."""
        grp = _group_key(group)
        if not grp:
            return None
        same = [
            r for r in self._free(self._by_source.get(" ".join(source.split()), [])) if _group_key(row_group(r)) == grp
        ]
        return self._take(same[0]) if same else None

    def match_loose(self, source: str, text: str, group: str = "") -> TranslationRow | None:
        """Çift tutmadıysa: yalnızca orijinal (çeviri sütunu değişmiş) ya da yalnızca çeviri (orijinaldeki kodlar
        bozulmuş). Çeviriyle aramada aday, orijinali kod onarımından sonra dosyadakiyle aynı olan satırlarla
        sınırlıdır: yoksa “çevirisi aynı (ör. boş) ilk satır” başka bir dosya satırının hedefini kapar, iki satır
        da yazılmaz ve kayma zincirleme büyürdü (her içe aktarmada başka bir kısmı yazılıyordu)."""
        grp = _group_key(group)
        found = self._unique(self._by_source.get(" ".join(source.split()), []), grp)
        if found is not None:
            return found
        by_text = self._by_text.get(" ".join(text.split()), [])
        same_source = [r for r in by_text if _same_text(placeholders.repair(r.source, source), r.source)]
        found = self._unique(same_source, grp)
        if found is None and len(by_text) == 1 and by_text[0].id not in self._used:
            # Çeviri metni projede tek: başka satırın hedefi olamaz. Orijinal uymasa da eşlenir ki kullanıcıya
            # “orijinal metni projedekinden farklı” diye bildirilsin (yazılmaz).
            found = self._take(by_text[0])
        return found


def prepare_correction(row: TranslationRow, text: str) -> tuple[str, list[str]]:
    """Bir düzeltmeyi yazılmadan önce model çıktısıyla aynı onarım/temizlikten geçirir.

    Kullanıcı “Yeni” hücresini elle düzenlediğinde de aynı kurallar geçerlidir: benzer yer tutucu yazımları
    onarılır (`[1]` → `⟦1⟧`), boşluk/satır sonu temizlenir. İkinci liste boş değilse metin yazılmamalıdır.
    """
    if not text.strip():
        return "", ["Çeviri boş."]
    repaired = repair_codes(row.source, text, row.code_labels)
    final = match_edges(row.source, clean_output(row.source, repaired, row.code_labels))
    return final, list(placeholders.check(row.source, final, row.free_codes).errors)


def describe_import(plan: CsvPlan, labels: Mapping[int, str], status_name: str) -> list[str]:
    """Önizleme penceresinin “Nedenleri göster” bölümü: yazılmayanların nedenleri ve işlemin bütün notları."""
    lines: list[str] = []
    skipped = []
    if plan.code_problems:
        skipped.append(f"{_n(len(plan.code_problems))} satırın kontrol kodları uymuyor")
    if plan.source_mismatch:
        skipped.append(f"{_n(len(plan.source_mismatch))} satırın orijinal metni projedekinden farklı")
    if plan.unknown:
        skipped.append(f"{_n(plan.unknown)} satırın kimliği bu projede yok")
    if plan.unmatched:
        skipped.append(f"{_n(plan.unmatched)} satır projedeki bir satırla eşleşmedi")
    if plan.empty:
        skipped.append(f"{_n(plan.empty)} satırın çevirisi boş")
    if skipped:
        lines.append("Yazılmayacak: " + "; ".join(skipped) + ". Bu satırların mevcut çevirileri korunur.")
    for entry_id, problem in plan.code_problems[:5]:
        lines.append(f"  • {labels.get(entry_id, entry_id)}: {problem}")
    if len(plan.code_problems) > 5:
        lines.append(f"  … ve {_n(len(plan.code_problems) - 5)} satır daha.")
    if plan.same_content:
        lines.append(
            f"{_n(plan.same_content)} satır, dosyadaki bir satırla aynı orijinal ve çeviriye sahip olduğu için "
            "aynı düzeltmeyi aldı."
        )
    if plan.approved:
        lines.append(f"Değişenlerin {_n(plan.approved)} tanesi onaylıydı; durumları “{status_name}” olur.")
    if plan.cleaned:
        lines.append(f"{_n(plan.cleaned)} satırdaki fazla etiket veya bozuk kod yazımı programca düzeltildi.")
    if plan.unknown and plan.unknown == plan.found:
        lines.append("Dosya başka bir projeden dışa aktarılmış olabilir.")
    if plan.unmatched and plan.unmatched == plan.found:
        lines.append("Dosya başka bir projeden dışa aktarılmış veya orijinal/çeviri metinleri değiştirilmiş olabilir.")
    return lines


def _n(value: int) -> str:
    """Türkçe binlik ayırıcıyla sayı (ör. 2.373); çekirdek arayüz modülünü içe aktarmaz."""
    return f"{value:,}".replace(",", ".")


def _candidate(c: CsvRow) -> str | None:
    """Dosya satırının önerdiği çeviri; boş “düzeltme” hücresi öneri değildir (None)."""
    if c.correction is not None:
        return c.correction if c.correction.strip() else None
    return c.text


@dataclass(frozen=True)
class ImportFile:
    """İçe aktarılacak tek dosyanın özeti (önizleme penceresinin dosya listesi)."""

    name: str
    lines: int  # dosyadaki satır sayısı
    corrections: int  # dolu düzeltme/yeni çeviri sayısı
    matched: int  # projedeki bir satırla eşleşen satır sayısı

    @property
    def foreign(self) -> bool:
        """Hiçbir satırı projeyle eşleşmeyen dosya (başka projeden dışa aktarılmış olabilir)."""
        return self.lines > 0 and self.matched == 0


@dataclass
class ImportPlan:
    """Birden çok dosyanın birleşik içe aktarma planı ve dosya başına özetler."""

    plan: CsvPlan
    files: list[ImportFile]


def plan_import_files(rows: Sequence[TranslationRow], files: Sequence[tuple[str, Sequence[CsvRow]]]) -> ImportPlan:
    """Dosyaları art arda tek liste sayıp `plan_import` ile planlar; dosya başına satır/düzeltme/eşleşme sayar."""
    combined = [c for _, lines in files for c in lines]
    plan = plan_import(rows, combined)
    stats: list[ImportFile] = []
    start = 0
    for name, lines in files:
        end = start + len(lines)
        stats.append(
            ImportFile(
                name,
                len(lines),
                sum(1 for c in lines if _candidate(c) is not None),
                sum(1 for i in range(start, end) if i in plan.matched_lines),
            )
        )
        start = end
    return ImportPlan(plan, stats)


def plan_import(rows: Sequence[TranslationRow], csv_rows: Sequence[CsvRow]) -> CsvPlan:
    """Dosya satırlarını projeyle eşleştirir; projeye yazmaz.

    CSV satırları kimlikle, TXT/XLSX satırları içerikle eşleşir; aynı çift birden çok kez geçiyorsa `grup`
    sütunu hangi satırın kastedildiğini ayırır. TXT/XLSX'te dolu `düzeltme` mevcut çevirinin yerine geçer;
    boş `düzeltme` satırı atlanır (mevcut çeviri korunur). `grup` hiçbir zaman yazılmaz, yalnızca bağlamdır.

    Kural: dosyanın ayıramadığı satırlara aynı işlem yapılır ve tek geçişte biter. Bunun için iki şey var:
    dosya orijinali ayıramıyorsa (adayların çevirisi aynı, ör. hepsi boş) satırlar proje sırasıyla tüketilir
    (`_TxtMatcher`); eşleşen satırların hepsi aynı adayı taşıyorsa, aynı (orijinal, çeviri) çiftine (ve
    grup verilmişse gruba) sahip, hiçbir dosya satırının almadığı kardeş satırlar da aynı adayı alır
    (`CsvPlan.same_content`). Aynı çift için dosya satırları birbirinden farklı aday taşıyorsa yayın yapılmaz.
    Böylece aynı dosyayı ikinci kez içe aktarmak değişiklik üretmez. CSV (kimlikli) yolu değişmez.
    """
    by_id = {r.id: r for r in rows}
    matcher = _TxtMatcher(rows)
    entries: list[tuple[TranslationRow | None, CsvRow]] = []
    last_id: dict[int, int] = {}
    for c in csv_rows:
        if c.entry_id is None:
            entries.append((matcher.match_exact_key(c.source or "", c.text, c.group, c.key), c))
        else:
            last_id[c.entry_id] = len(entries)  # aynı kimlik birden çok geçerse sonuncusu
            entries.append((by_id.get(c.entry_id), c))
    for i, (row, c) in enumerate(entries):  # anahtarla eşleşmeyenler (orijinal, çeviri, grup) üçlüsüyle
        if row is None and c.entry_id is None:
            entries[i] = (matcher.match_exact(c.source or "", c.text, c.group, with_group=True), c)
    for i, (row, c) in enumerate(entries):  # üçlüyle eşleşmeyenler grupsuz çiftle (hepsi üçlüden sonra)
        if row is None and c.entry_id is None:
            entries[i] = (matcher.match_exact(c.source or "", c.text, c.group, with_group=False), c)

    # Tam eşleşmeyenler ancak bütün tam eşleşmeler satırlarını aldıktan sonra gevşek yolla aranır: önce davranan
    # satır, asıl sahibi dosyada daha aşağıda olan satırı kapmasın.
    # Gevşek eşleştirme üç sıralı geçiştir; her geçiş öncekinin bıraktığı satırlarla çalışır, böylece sonuç dosya
    # sırasına ya da o anki çevirilere bağlı kalmaz ve ikinci içe aktarma satırları yer değiştirmez:
    # 1) aynı orijinal ve anahtar, 2) aynı orijinal ve grup, 3) orijinal / çeviri kuralları.
    def unmatched() -> list[int]:
        return [i for i, (row, c) in enumerate(entries) if row is None and c.entry_id is None]

    for i in unmatched():
        _, c = entries[i]
        if c.source is not None and c.key:
            entries[i] = (matcher.match_key(c.source, c.group, c.key), c)
    for i in unmatched():
        _, c = entries[i]
        if c.source is not None:
            entries[i] = (matcher.match_group(c.source, c.group), c)
    for i in unmatched():
        _, c = entries[i]
        entries[i] = (matcher.match_loose(c.source or "", c.text, c.group), c)
    live = [(row, c) for i, (row, c) in enumerate(entries) if c.entry_id is None or last_id[c.entry_id] == i]
    plan = CsvPlan(found=len(live), matched_lines={i for i, (row, _) in enumerate(entries) if row is not None})

    def apply(row: TranslationRow, c: CsvRow, candidate: str | None) -> bool:
        if candidate is None:
            plan.no_correction += 1
            return False
        if c.source is not None and not _same_text(placeholders.repair(row.source, c.source), row.source):
            plan.source_mismatch.append(row.id)
            return False
        if not candidate.strip():
            plan.empty += 1
            return False
        if candidate == row.translation:
            plan.unchanged += 1  # model dokunmamış; temizlik katmanı da dokunmaz
            return False
        text, issues = prepare_correction(row, candidate)
        if issues:
            plan.code_problems.append((row.id, " ".join(issues)))
            plan.rejected[row.id] = text
            return False
        if text == row.translation:
            plan.unchanged += 1
            return False
        if text != candidate and not _same_text(text, candidate):
            plan.cleaned += 1
        if row.status == Status.APPROVED:
            plan.approved += 1
        plan.changes.append((row.id, text))
        return True

    # Yayın anahtarı: anahtar sütunu verilmemiş (eski) dosyalarda eşleşen satırın (orijinal, mevcut çeviri, grup);
    # anahtarla hedeflenen satırlar başka anahtarlı kardeşlere yayılmaz.
    spread: dict[tuple[str, str, str], list[tuple[TranslationRow, CsvRow, str | None]]] = {}
    for row, c in live:
        if row is None:
            if c.entry_id is None:
                plan.unmatched += 1
            else:
                plan.unknown += 1
            continue
        candidate = _candidate(c)
        apply(row, c, candidate)
        if c.entry_id is None and not _key_norm(c.key):
            group = _group_key(row_group(row)) if _group_key(c.group) else ""
            key = (" ".join(row.source.split()), " ".join(row.translation.split()), group)
            spread.setdefault(key, []).append((row, c, candidate))
    for (_, _, group), lines in spread.items():
        first_row, first_line, candidate = lines[0]
        if candidate is None or any(other != candidate for _, _, other in lines):
            continue  # dosya satırları aynı fikirde değil: kardeşlere dokunulmaz
        for sibling in matcher.siblings(first_row, bool(group)):
            matcher.take(sibling)
            if apply(sibling, first_line, candidate):
                plan.same_content += 1
    return plan
