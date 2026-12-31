"""Diablo III sinematik altyazı (.sbt) okuyucu ve yazıcı.

Biçim (UTF-8 düz metin, genellikle CRLF):
    00:00:08:71 - 00:00:11:67
    And at the End of Days,

    00:00:13:92 - 00:00:17:42
    the first sign shall appear in the heavens.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from nxceviri.core.formats.base import FormatError, TextEntry

_TS_RE = re.compile(r"^\d{2}:\d{2}:\d{2}:\d{1,3}\s*-\s*\d{2}:\d{2}:\d{2}:\d{1,3}\s*$")
_TS_HEAD_RE = re.compile(r"^\d{2}:\d{2}:\d{2}:\d{1,3}\s*(?:-|$)")


def is_sbt(path: str, data: bytes) -> bool:
    """Dosya Diablo III .sbt sinematik altyazısı mı?

    Tarayıcı detect() çağrısında yalnızca ilk 16 baytı gönderebilir (HEAD_SIZE=16) ve
    bazı dosyalar UTF-8 BOM (\\xef\\xbb\\xbf) ile başlar; ikisi de desteklenir.
    """
    if not path.lower().endswith(".sbt"):
        return False
    if not data:
        return False
    raw = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
    head = raw[:512].decode("utf-8", errors="ignore")
    for line in head.splitlines():
        s = line.strip()
        if not s:
            continue
        return bool(_TS_RE.match(s) or _TS_HEAD_RE.match(s))
    return False


def _split_lines_keepends(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _parse_cues(lines: list[str]) -> list[tuple[int, int, str, str]]:
    """Döner: [(start_line_idx, end_line_idx_excl, timestamp_str, body_text), ...]"""
    cues: list[tuple[int, int, str, str]] = []
    i = 0
    n = len(lines)
    while i < n:
        stripped = lines[i].strip()
        if _TS_RE.match(stripped):
            ts = stripped
            i += 1
            start = i
            while i < n and lines[i].strip() != "" and not _TS_RE.match(lines[i].strip()):
                i += 1
            end = i
            if end > start:
                body = "\n".join(line.rstrip("\r\n") for line in lines[start:end])
                cues.append((start, end, ts, body))
        else:
            i += 1
    return cues


def extract_sbt(data: bytes) -> list[TextEntry]:
    """Sinematik altyazı (.sbt) dosyasındaki tüm altyazı bloklarını çıkarır."""
    has_bom = data.startswith(b"\xef\xbb\xbf")
    text = (data[3:] if has_bom else data).decode("utf-8", errors="replace")
    lines = _split_lines_keepends(text)
    cues = _parse_cues(lines)
    entries: list[TextEntry] = []
    for idx, (_start, _end, ts, body) in enumerate(cues):
        entries.append(
            TextEntry(
                key=f"cue_{idx:04d}",
                index=idx,
                source=body,
                codes=(),
                context=ts,
            )
        )
    return entries


def inject_sbt(data: bytes, translations: Mapping[str, str]) -> bytes:
    """Yalnızca çevirisi değişen altyazı bloklarını değiştirir; değişiklik yoksa bayt bayt korur."""
    if not translations:
        return data
    has_bom = data.startswith(b"\xef\xbb\xbf")
    text = (data[3:] if has_bom else data).decode("utf-8", errors="replace")
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = _split_lines_keepends(text)
    cues = _parse_cues(lines)
    key_map = {f"cue_{idx:04d}": idx for idx in range(len(cues))}
    for k in translations:
        if k not in key_map:
            raise FormatError(f"Bilinmeyen .sbt altyazı anahtarı: '{k}'", key=k)

    out_lines: list[str] = []
    cursor = 0
    changed = False
    for idx, (start, end, _ts, body) in enumerate(cues):
        out_lines.extend(lines[cursor:start])
        key = f"cue_{idx:04d}"
        if key in translations and translations[key] != body:
            tr_lines = translations[key].split("\n")
            had_trailing_eol = lines[end - 1].endswith(("\r\n", "\n"))
            for li, tl in enumerate(tr_lines):
                if li < len(tr_lines) - 1 or had_trailing_eol:
                    out_lines.append(tl + eol)
                else:
                    out_lines.append(tl)
            changed = True
        else:
            out_lines.extend(lines[start:end])
        cursor = end
    out_lines.extend(lines[cursor:])

    if not changed:
        return data
    prefix = b"\xef\xbb\xbf" if has_bom else b""
    return prefix + "".join(out_lines).encode("utf-8")
