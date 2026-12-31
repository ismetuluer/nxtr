"""v2.0.0 yama aktarım aracı (`yama_aktar.py`) birim testleri."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from conftest import load_plugin_module
from iebuild import build_cpk, build_t2b_text

PLUGIN = load_plugin_module().PLUGIN
from eklenti_inazuma import yama_aktar  # noqa: E402


def _create_nxproj(path: Path, rows: list[tuple[str, str, str, list[list[str]], str, str]]) -> None:
    """Minimum geçerli `.nxproj` SQLite tablosu (`text_files` + `text_entries`).

    Her satır: ``(file_path, key, source, codes_list, translation, status)``.
    """
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE text_files (
            id INTEGER PRIMARY KEY,
            path TEXT NOT NULL UNIQUE,
            title_id TEXT NOT NULL,
            format TEXT NOT NULL,
            origin TEXT NOT NULL,
            imported_at TEXT NOT NULL
        );
        CREATE TABLE text_entries (
            id INTEGER PRIMARY KEY,
            file_id INTEGER NOT NULL,
            key TEXT NOT NULL,
            idx INTEGER NOT NULL,
            source TEXT NOT NULL,
            codes TEXT NOT NULL,
            max_length INTEGER,
            translation TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'untranslated',
            note TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            context TEXT NOT NULL DEFAULT '',
            UNIQUE (file_id, key)
        );
        """
    )
    file_ids: dict[str, int] = {}
    for idx, (fpath, key, src, codes, tr, status) in enumerate(rows):
        if fpath not in file_ids:
            cur = conn.execute(
                "INSERT INTO text_files (path, title_id, format, origin, imported_at) VALUES (?, ?, ?, ?, ?)",
                (fpath, "0100B36008F90000", "inazuma", "update", "2026-01-01T00:00:00Z"),
            )
            assert cur.lastrowid is not None
            file_ids[fpath] = cur.lastrowid
        conn.execute(
            """
            INSERT INTO text_entries
                (file_id, key, idx, source, codes, max_length, translation, status, note, updated_at, context)
            VALUES (?, ?, ?, ?, ?, NULL, ?, ?, '', '2026-01-01T00:00:00Z', '')
            """,
            (file_ids[fpath], key, idx, src, json.dumps(codes), tr, status),
        )
    conn.commit()
    conn.close()


def test_apply_v2_patch_to_nxproj_including_swapped_free_codes(tmp_path: Path) -> None:
    v2_menu = build_t2b_text(
        [
            (0x1, 0, "Merhaba, <FUL:UNMEI>!"),  # geçerli çeviri
            (0x2, 0, "Same Name"),  # kaynakla aynı
            (0x3, 0, "Kod silinmiş"),  # kaynakta <VALUE> var -> reddedilmeli
            (0x4, 0, "Eski çeviri"),  # projede approved -> dokunulmamalı
            (0x6, 0, "<MNT:NAGUMOHARA> takımına <FUL:UNMEI> katıldı!"),  # serbest kod sırası ters -> doğru eşlenmeli!
        ]
    )
    v2_cpk = tmp_path / "ef8937b0b455c4978123aab7acccdf13.cpk"
    v2_cpk.write_bytes(build_cpk({"data/common/text/en/menu_text.cfg.bin": v2_menu}))

    proj = tmp_path / "test.nxproj"
    fpath = "data/packs/ef8937b0b455c4978123aab7acccdf13.cpk>data/common/text/en/menu_text.cfg.bin"
    _create_nxproj(
        proj,
        [
            (fpath, "T:00000001:0", "Hello, ⟦1⟧!", [[b"<FUL:UNMEI>".hex(), "Değişken"]], "", "untranslated"),
            (fpath, "T:00000002:0", "Same Name", [], "", "untranslated"),
            (fpath, "T:00000003:0", "Score: ⟦1⟧", [[b"<VALUE>".hex(), "Değişken"]], "", "untranslated"),
            (fpath, "T:00000004:0", "Protected", [], "Onaylı Çeviri", "approved"),
            (fpath, "T:00000005:0", "Brand new in v7.3.0", [], "", "untranslated"),
            (
                fpath,
                "T:00000006:0",
                "⟦1⟧ joined ⟦2⟧!",
                [[b"<FUL:UNMEI>".hex(), "Değişken"], [b"<MNT:NAGUMOHARA>".hex(), "Değişken"]],
                "",
                "untranslated",
            ),
        ],
    )

    stats = yama_aktar.apply_to_project(proj, v2_cpk)
    assert stats.ported == 2
    assert stats.reordered == 1
    assert stats.identical == 1
    assert stats.code_mismatch == 1
    assert stats.protected == 1
    assert stats.missing_new == 1

    conn = sqlite3.connect(proj)
    got = dict(conn.execute("SELECT key, translation || '|' || status FROM text_entries").fetchall())
    conn.close()
    assert got["T:00000001:0"] == "Merhaba, ⟦1⟧!|machine"
    assert got["T:00000002:0"] == "|untranslated"
    assert got["T:00000003:0"] == "|untranslated"
    assert got["T:00000004:0"] == "Onaylı Çeviri|approved"
    assert got["T:00000005:0"] == "|untranslated"
    # <MNT:NAGUMOHARA> hedefte ⟦2⟧, <FUL:UNMEI> hedefte ⟦1⟧!
    assert got["T:00000006:0"] == "⟦2⟧ takımına ⟦1⟧ katıldı!|machine"
