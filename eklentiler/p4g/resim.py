"""Persona 4 Golden grafik ayıklama ve geri yazma (`TMX0`, `SPR0`, `.dds`, `.png`).

- Tüm özgün görseller tek bir düz `grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarılır
  (alt klasör oluşturulmaz; yollar `__` ile düzleştirilir).
- Aynı içeriğe sahip yinelenen dokular (ör. `l_map_01..08.arc`, `btlpanel.bin`/`btlpnlop.bin`)
  RGBA SHA-1 özetiyle tekilleştirilir: `orijinal/` içine yalnızca bir kopya çıkar, `turkce/`
  klasörüne koyulan tek Türkçe PNG dışa aktarmada tüm özdeş kopyalara otomatik uygulanır.
"""

from __future__ import annotations

import hashlib
import io
import struct
from collections.abc import Callable, Collection
from pathlib import Path

from PIL import Image

from nxceviri.core.archives import nested
from nxceviri.core.formats.derived import Derived, turkish_dir

from . import arsiv, containers

FOLDER_NAME = "grafik_temizleme"
TMX0_MAGIC = b"TMX0"
SPR0_MAGIC = b"SPR0"

# TMX0 piksel biçimleri
_PSMCT32 = 0x00  # 32-bit RGBA8888 (PS2 alfa 0..0x80)
_PSMT8 = 0x13  # 8-bit indeksli (256 renk palet, CSM1 karıştırmalı)
_PSMT4 = 0x14  # 4-bit indeksli (16 renk palet)

#: Hem metin hem grafik içeren PAK'lar.
#: `derived_files` içinden doğrudan döndürülürse NXTR dışa aktarıcısı metin yamalarının
#: üstüne yazacağı için `patch_graphics()` bunları atlar; birleşik mod üretiminde
#: metin yazıldıktan sonra `patch_shared_graphics_on_cpk()` ile uygulanır.
SHARED_TEXT_GRAPHIC_PAKS: frozenset[str] = frozenset(
    {
        "battle/result/shuffle.arc",
        "battle/result/simple_s.arc",
        "battle/result/simple_w.arc",
        "camp/skladd.arc",
        "camp/skladdex.arc",
        "dict/nEntry.arc",
        "event_data/community.bin",
        "facility/book.arc",
        "facility/cmbroot.arc",
        "facility/costume.arc",
        "facility/item.arc",
        "facility/market.arc",
        "facility/movie.arc",
        "facility/trade.arc",
        "facility/weapon.arc",
        "init_free.bin",
        "title/animCh.arc",
        "title/lesson.pack",
        "title/mode_init.arc",
    }
)
#: `data_e.cpk` içinde yazılı arayüz/menü/harita görselleri taşıyan PAK/ARC/BIN kapsayıcıları.
GRAPHIC_PAKS: tuple[str, ...] = (
    "battle/panel/btlpanel.bin",
    "battle/panel/btlpnlop.bin",
    "battle/result/shuffle.arc",
    "battle/result/simple_s.arc",
    "battle/result/simple_w.arc",
    "camp/skladd.arc",
    "camp/skladdex.arc",
    "dict/nEntry.arc",
    "event_data/community.bin",
    "facility/book.arc",
    "facility/cmbroot.arc",
    "facility/costume.arc",
    "facility/item.arc",
    "facility/market.arc",
    "facility/movie.arc",
    "facility/trade.arc",
    "facility/weapon.arc",
    "field/lmap_spr/l_map_01.arc",
    "field/lmap_spr/l_map_02.arc",
    "field/lmap_spr/l_map_03.arc",
    "field/lmap_spr/l_map_04.arc",
    "field/lmap_spr/l_map_05.arc",
    "field/lmap_spr/l_map_06.arc",
    "field/lmap_spr/l_map_07.arc",
    "field/lmap_spr/l_map_08.arc",
    "init_free.bin",
    "memcard/mcPanel.arc",
    "title/animCh.arc",
    "title/channelMain.arc",
    "title/lesson.pack",
    "title/mode_init.arc",
    "title/musicCh.arc",
    "title/title.bin",
)


def _ps2_alpha_to_u8(a: int) -> int:
    return 255 if a >= 0x80 else min(255, a * 2)


def _u8_to_ps2_alpha(a: int) -> int:
    return (a + 1) >> 1


def _unswizzle_csm1(pal: list[tuple[int, int, int, int]]) -> list[tuple[int, int, int, int]]:
    """PS2 CSM1 256-renk palet karıştırmasını çözer (veya tersine uygular — simetriktir)."""
    out = list(pal)
    for base in range(0, len(out), 32):
        if base + 24 <= len(out):
            out[base + 8 : base + 16], out[base + 16 : base + 24] = (
                out[base + 16 : base + 24],
                out[base + 8 : base + 16],
            )
    return out


def is_tmx0(data: bytes) -> bool:
    return len(data) >= 64 and data[8:12] == TMX0_MAGIC


def is_spr0(data: bytes) -> bool:
    return len(data) >= 32 and data[8:12] == SPR0_MAGIC


def decode_tmx0(data: bytes) -> Image.Image | None:
    """Atlus TMX0 dokusunu RGBA `PIL.Image` nesnesine çözer; desteklenmeyen biçimde None döner."""
    if not is_tmx0(data):
        return None
    _pal_fmt, w, h, pix_fmt, _mip_cnt = struct.unpack_from("<BHHBB", data, 0x11)
    if w == 0 or h == 0 or w > 4096 or h > 4096:
        return None
    pos = 64
    if pix_fmt == _PSMCT32:
        need = w * h * 4
        if pos + need > len(data):
            return None
        raw = bytearray(data[pos : pos + need])
        for i in range(3, need, 4):
            raw[i] = _ps2_alpha_to_u8(raw[i])
        return Image.frombytes("RGBA", (w, h), bytes(raw))

    if pix_fmt == _PSMT8:
        pal_bytes = 256 * 4
        need = pal_bytes + w * h
        if pos + need > len(data):
            return None
        pal_raw = data[pos : pos + pal_bytes]
        pal = [
            (pal_raw[i], pal_raw[i + 1], pal_raw[i + 2], _ps2_alpha_to_u8(pal_raw[i + 3]))
            for i in range(0, pal_bytes, 4)
        ]
        pal = _unswizzle_csm1(pal)
        indices = data[pos + pal_bytes : pos + need]
        rgba = bytearray(w * h * 4)
        for i, idx in enumerate(indices):
            r, g, b, a = pal[idx]
            o = i * 4
            rgba[o] = r
            rgba[o + 1] = g
            rgba[o + 2] = b
            rgba[o + 3] = a
        return Image.frombytes("RGBA", (w, h), bytes(rgba))

    if pix_fmt == _PSMT4:
        pal_bytes = 16 * 4
        pix_bytes = (w * h + 1) // 2
        if pos + pal_bytes + pix_bytes > len(data):
            return None
        pal_raw = data[pos : pos + pal_bytes]
        pal = [
            (pal_raw[i], pal_raw[i + 1], pal_raw[i + 2], _ps2_alpha_to_u8(pal_raw[i + 3]))
            for i in range(0, pal_bytes, 4)
        ]
        packed = data[pos + pal_bytes : pos + pal_bytes + pix_bytes]
        rgba = bytearray(w * h * 4)
        total = w * h
        for i, byte in enumerate(packed):
            p0 = i * 2
            if p0 < total:
                r, g, b, a = pal[byte & 0x0F]
                o = p0 * 4
                rgba[o] = r
                rgba[o + 1] = g
                rgba[o + 2] = b
                rgba[o + 3] = a
            p1 = p0 + 1
            if p1 < total:
                r, g, b, a = pal[(byte >> 4) & 0x0F]
                o = p1 * 4
                rgba[o] = r
                rgba[o + 1] = g
                rgba[o + 2] = b
                rgba[o + 3] = a
        return Image.frombytes("RGBA", (w, h), bytes(rgba))

    return None


def encode_tmx0(original: bytes, image: Image.Image) -> bytes:
    """RGBA görseli orijinal `TMX0` başlığı, boyutu ve piksel biçimiyle (birebir aynı bayt uzunluğunda) kodlar."""
    _pal_fmt, w, h, pix_fmt, _mip_cnt = struct.unpack_from("<BHHBB", original, 0x11)
    rgba_img = image.convert("RGBA")
    if rgba_img.size != (w, h):
        rgba_img = rgba_img.resize((w, h), Image.Resampling.LANCZOS)

    out = bytearray(original)
    pos = 64
    if pix_fmt == _PSMCT32:
        raw = bytearray(rgba_img.tobytes())
        for i in range(3, len(raw), 4):
            raw[i] = _u8_to_ps2_alpha(raw[i])
        out[pos : pos + len(raw)] = raw
        return bytes(out)

    if pix_fmt in (_PSMT8, _PSMT4):
        n_colors = 256 if pix_fmt == _PSMT8 else 16
        q = rgba_img.quantize(colors=n_colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        raw_pal = q.getpalette("RGBA") or []
        pal: list[tuple[int, int, int, int]] = []
        for i in range(n_colors):
            if i * 4 + 3 < len(raw_pal):
                pal.append(
                    (
                        raw_pal[i * 4],
                        raw_pal[i * 4 + 1],
                        raw_pal[i * 4 + 2],
                        _u8_to_ps2_alpha(raw_pal[i * 4 + 3]),
                    )
                )
            else:
                pal.append((0, 0, 0, 0))
        if pix_fmt == _PSMT8:
            pal = _unswizzle_csm1(pal)
        pal_bytes = bytearray()
        for r, g, b, a in pal:
            pal_bytes.extend((r, g, b, a))
        out[pos : pos + len(pal_bytes)] = pal_bytes

        idx_data = q.tobytes()
        pix_off = pos + len(pal_bytes)
        if pix_fmt == _PSMT8:
            out[pix_off : pix_off + len(idx_data)] = idx_data
        else:
            packed = bytearray((w * h + 1) // 2)
            for i in range(0, len(idx_data), 2):
                lo = idx_data[i] & 0x0F
                hi = (idx_data[i + 1] & 0x0F) if i + 1 < len(idx_data) else 0
                packed[i >> 1] = lo | (hi << 4)
            out[pix_off : pix_off + len(packed)] = packed
        return bytes(out)

    return original


def _spr0_tmx_slices(data: bytes) -> list[tuple[int, int]]:
    """SPR0 içindeki tüm TMX0 bloklarının `(offset, size)` listesini döndürür."""
    if not is_spr0(data):
        return []
    tex_cnt, _spr_cnt, tex_ptr_off, _spr_ptr_off = struct.unpack_from("<HHII", data, 0x14)
    if tex_cnt == 0 or tex_cnt > 256 or tex_ptr_off + tex_cnt * 8 > len(data):
        return []
    out: list[tuple[int, int]] = []
    for i in range(tex_cnt):
        _u, off = struct.unpack_from("<II", data, tex_ptr_off + i * 8)
        if off + 64 > len(data) or data[off + 8 : off + 12] != TMX0_MAGIC:
            continue
        sz = struct.unpack_from("<I", data, off + 4)[0]
        if sz == 0 or off + sz > len(data):
            sz = len(data) - off
        out.append((off, sz))
    return out


def _rgba_sha1(img: Image.Image) -> str:
    return hashlib.sha1(img.convert("RGBA").tobytes()).hexdigest()


def _flat_png_name(parts: list[str]) -> str:
    """Alt klasör olmadan tek düz PNG dosya adı üretir (`__` ayraçlı)."""
    cleaned = [p.replace("\\", "/").strip("/").replace("/", "__") for p in parts if p]
    stem = "__".join(cleaned)
    for suf in (".tmx", ".spr", ".dds", ".png"):
        if stem.lower().endswith(suf):
            stem = stem[: -len(suf)]
            break
    return f"{stem}.png"


def _walk_graphic_textures(
    blob: bytes,
    path_parts: list[str],
    depth: int = 0,
) -> list[tuple[str, Image.Image, str]]:
    """Bir ikili bloktan (TMX0/SPR0/DDS/PNG/PAK) `(flat_name, Image, rgba_sha1)` listesi çıkarır."""
    results: list[tuple[str, Image.Image, str]] = []
    name = path_parts[-1]
    low = name.lower()

    if is_tmx0(blob):
        img = decode_tmx0(blob)
        if img is not None:
            results.append((_flat_png_name(path_parts), img, _rgba_sha1(img)))
        return results

    if is_spr0(blob):
        slices = _spr0_tmx_slices(blob)
        for idx, (off, sz) in enumerate(slices):
            img = decode_tmx0(blob[off : off + sz])
            if img is not None:
                tag = f"{name}__t{idx:02d}" if len(slices) > 1 else name
                results.append((_flat_png_name([*path_parts[:-1], tag]), img, _rgba_sha1(img)))
        return results

    if low.endswith(".png") and blob.startswith(b"\x89PNG"):
        try:
            img = Image.open(io.BytesIO(blob)).convert("RGBA")
        except (OSError, ValueError):
            return results
        results.append((_flat_png_name(path_parts), img, _rgba_sha1(img)))
        return results

    if low.endswith(".dds") and blob.startswith(b"DDS "):
        try:
            img = Image.open(io.BytesIO(blob)).convert("RGBA")
        except (OSError, ValueError):
            return results
        results.append((_flat_png_name(path_parts), img, _rgba_sha1(img)))
        return results

    if depth < 2 and low.endswith((".bin", ".arc", ".pac", ".pack", ".pak")):
        pak = containers.parse_pak(blob)
        if pak is not None:
            for e in pak.entries:
                elow = e.name.lower()
                if elow.endswith((".tmx", ".spr", ".dds", ".png", ".arc", ".bin", ".pac", ".pack")):
                    results.extend(_walk_graphic_textures(e.data, [*path_parts, e.name], depth + 1))
    return results


def _collect_graphic_cpk_members(cpk_members: Collection[str]) -> list[str]:
    """`data_e.cpk` içindeki doğrudan görsel ve görsel taşıyan PAK üyelerini listeler."""
    wanted: list[str] = []
    seen: set[str] = set()
    for m in sorted(cpk_members):
        low = m.lower()
        if low.endswith((".tmx", ".spr", ".dds", ".png")):
            wanted.append(m)
            seen.add(m)
    for p in GRAPHIC_PAKS:
        if p not in seen:
            wanted.append(p)
            seen.add(p)
    return wanted


def export_originals(
    read: Callable[[str], bytes],
    files: Collection[str],
    folder: Path,
) -> list[str]:
    """Tüm özgün görselleri tek bir düz `orijinal/` klasörüne PNG olarak çıkarır (yinelenenler tekilleştirilir)."""
    orig_dir = folder / "orijinal"
    tr_dir = folder / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    if arsiv.ENGLISH_CPK not in set(files):
        return []

    # CPK'daki doğrudan görselleri + GRAPHIC_PAKS üyelerini tara
    prefix = f"{arsiv.ENGLISH_CPK}{nested.SEPARATOR}"
    cpk_members = [f[len(prefix) :] for f in files if f.startswith(prefix)]
    targets = _collect_graphic_cpk_members(cpk_members)

    exported: list[str] = []
    seen_hashes: set[str] = set()
    used_names: set[str] = set()

    for member in targets:
        try:
            raw = read(f"{prefix}{member}")
        except (OSError, ValueError, KeyError, LookupError):
            continue
        for flat_name, img, sha1 in _walk_graphic_textures(raw, [member]):
            if sha1 in seen_hashes:
                continue
            seen_hashes.add(sha1)
            out_name = flat_name
            if out_name in used_names:
                stem = out_name[:-4]
                out_name = f"{stem}__{sha1[:6]}.png"
            used_names.add(out_name)
            img.save(orig_dir / out_name, format="PNG")
            exported.append(out_name)

    readme = folder / "OKUBENI.txt"
    if not readme.exists():
        readme.write_text(
            "Persona 4 Golden — Grafik Çeviri Klasörü\n"
            "==========================================\n\n"
            "1. 'orijinal/' klasöründeki tüm görseller tek klasörde PNG olarak çıkarılmıştır.\n"
            "   Bu klasördeki dosyalara DOKUNMAYIN.\n"
            "2. Türkçeleştirdiğiniz görselleri AYNI DOSYA ADIYLA 'turkce/' klasörüne koyun.\n"
            "   (Yinelenen kopyalar otomatik olarak tüm konumlara uygulanır.)\n"
            "3. NXTR'de 'Dışa Aktar' dediğinizde yalnızca değişen görseller oyunun biçimine\n"
            "   (TMX0/SPR0/PNG) çevrilip data_e.cpk içine yazılır.\n",
            encoding="utf-8",
        )
    return exported


def _patch_blob_by_hash(
    blob: bytes,
    path_parts: list[str],
    hash_to_image: dict[str, Image.Image],
    depth: int = 0,
) -> tuple[bytes, int]:
    """İçerik özeti eşleşen tüm TMX0/SPR0/PNG dokularını yerinde günceller."""
    name = path_parts[-1]
    low = name.lower()

    if is_tmx0(blob):
        img = decode_tmx0(blob)
        if img is not None:
            sha1 = _rgba_sha1(img)
            if sha1 in hash_to_image:
                return encode_tmx0(blob, hash_to_image[sha1]), 1
        return blob, 0

    if is_spr0(blob):
        slices = _spr0_tmx_slices(blob)
        if not slices:
            return blob, 0
        out = bytearray(blob)
        count = 0
        for off, sz in slices:
            sub = blob[off : off + sz]
            img = decode_tmx0(sub)
            if img is None:
                continue
            sha1 = _rgba_sha1(img)
            if sha1 in hash_to_image:
                patched = encode_tmx0(sub, hash_to_image[sha1])
                if len(patched) == sz:
                    out[off : off + sz] = patched
                    count += 1
        return (bytes(out), count) if count else (blob, 0)

    if low.endswith(".png") and blob.startswith(b"\x89PNG"):
        try:
            img = Image.open(io.BytesIO(blob)).convert("RGBA")
        except (OSError, ValueError):
            return blob, 0
        sha1 = _rgba_sha1(img)
        if sha1 in hash_to_image:
            buf = io.BytesIO()
            hash_to_image[sha1].convert("RGBA").save(buf, format="PNG")
            return buf.getvalue(), 1
        return blob, 0

    if depth < 2 and low.endswith((".bin", ".arc", ".pac", ".pack", ".pak")):
        pak = containers.parse_pak(blob)
        if pak is not None:
            updates: dict[str, bytes] = {}
            total = 0
            for e in pak.entries:
                elow = e.name.lower()
                if elow.endswith((".tmx", ".spr", ".png", ".arc", ".bin", ".pac", ".pack")):
                    patched, n = _patch_blob_by_hash(e.data, [*path_parts, e.name], hash_to_image, depth + 1)
                    if n:
                        updates[e.name] = patched
                        total += n
            if updates:
                return containers.rebuild_pak(pak, updates), total
    return blob, 0


def patch_graphics(
    read: Callable[[str], bytes],
    files: Collection[str],
    game_dir: Path | None,
) -> Derived:
    """`grafik_temizleme/turkce/` içinde değişmiş PNG'leri `data_e.cpk` üyelerine uygular."""
    out = Derived()
    if game_dir is None or arsiv.ENGLISH_CPK not in set(files):
        return out
    gfx_root = game_dir / FOLDER_NAME
    orig_dir = gfx_root / "orijinal"
    tr_dir = turkish_dir(gfx_root)
    if tr_dir is None or not orig_dir.is_dir():
        return out

    # Özgünle gerçekten farklı olan Türkçe PNG'leri orijinal RGBA SHA-1 özetiyle eşle
    hash_to_image: dict[str, Image.Image] = {}
    for tr_png in sorted(tr_dir.glob("*.png")):
        orig_png = orig_dir / tr_png.name
        if not orig_png.is_file():
            continue
        try:
            orig_img = Image.open(orig_png).convert("RGBA")
            tr_img = Image.open(tr_png).convert("RGBA")
        except (OSError, ValueError) as exc:
            out.warnings.append(f"Görsel okunamadı ({tr_png.name}): {exc}")
            continue
        orig_sha = _rgba_sha1(orig_img)
        if orig_sha == _rgba_sha1(tr_img):
            continue
        hash_to_image[orig_sha] = tr_img

    if not hash_to_image:
        return out

    prefix = f"{arsiv.ENGLISH_CPK}{nested.SEPARATOR}"
    cpk_members = [f[len(prefix) :] for f in files if f.startswith(prefix)]
    targets = _collect_graphic_cpk_members(cpk_members)
    patched_textures = 0
    patched_files = 0
    for member in targets:
        # Hem metin hem grafik taşıyan PAK'ları derived_files içinde atla (metin çevirilerinin üstüne yazmamak için)
        if member in SHARED_TEXT_GRAPHIC_PAKS:
            continue
        try:
            raw = read(f"{prefix}{member}")
        except (OSError, ValueError, KeyError, LookupError):
            continue
        patched, n = _patch_blob_by_hash(raw, [member], hash_to_image)
        if n:
            out.members[f"{prefix}{member}"] = patched
            patched_textures += n
            patched_files += 1

    if patched_textures:
        out.notes.append(f"Grafik yaması: {patched_files} dosyada {patched_textures} doku güncellendi.")
    return out
