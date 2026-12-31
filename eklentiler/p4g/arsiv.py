"""Persona 4 Golden CPK arşiv biçimi (`data_e.cpk`).

Özellikler:
- Yalnızca İngilizce üst katman `data_e.cpk` arşivini açar; 6,7 GB'lık `data.cpk` ve diğer dil
  CPK'ları gereksiz yere taranmaz ve yeniden yazılmaz.
- `init.bin` hem metin dosyaları (`init/datMsg.pak`, `event/cmm.bin`) hem de `system/font/font0.fnt`
  yazı tipini taşıdığı için, bu arşiv katmanı `init.bin` iç üyelerini `init.bin/<iç_yol>` olarak
  ayrı sanal üyeler halinde sunar. `rebuild()` aşamasında hem metin hem font değişiklikleri tek
  `init.bin` içinde birleştirilip `data_e.cpk` yeniden kurulur.
"""

from __future__ import annotations

from collections.abc import Mapping

from nxceviri.core.archives.cpk import SUFFIX, CpkFile, is_cpk
from nxceviri.core.formats.base import FormatError

from . import containers

ENGLISH_CPK = "data_e.cpk"
_INIT_BIN = "init.bin"
_INIT_PREFIX = f"{_INIT_BIN}/"
#: `init.bin` içinden sanal üye olarak dışa açılan metin/font dosyaları.
_INIT_EXPOSED = (
    "init/datMsg.pak",
    "event/cmm.bin",
    "system/font/font0.fnt",
)
#: Yalnızca sprite/harita/efekt içeren büyük CRILAYLA paketleri (tarama hızı için members()'tan çıkarılır;
#: rebuild() aşamasında CPK içinde bayt bayt korunurlar).
SKIP_NON_TEXT_PREFIXES = (
    "field/lmap_spr/",
    "skill/",
    "battle/panel/",
)
SKIP_NON_TEXT_FILES = frozenset(
    {
        "title/channelMain.arc",
        "title/quiz.pack",
        "title/title.bin",
        "battle/btleff.bin",
        "camp/party/party.bin",
    }
)


class _P4GCpkHandle:
    """`ArchiveFormat.open()` dönüşü: `members()` ve `read(member)` sunar."""

    def __init__(self, cpk: CpkFile) -> None:
        self._cpk = cpk
        self._init_entries: dict[str, bytes] | None = None

    def _load_init_bin(self) -> dict[str, bytes]:
        if self._init_entries is None:
            if _INIT_BIN not in self._cpk.entries:
                self._init_entries = {}
            else:
                raw = self._cpk.read(_INIT_BIN)
                parsed = containers.parse_pak(raw)
                if parsed is None:
                    raise FormatError("data_e.cpk içindeki init.bin ayrıştırılamadı.")
                self._init_entries = {e.name: e.data for e in parsed.entries}
        return self._init_entries

    def members(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for name, entry in self._cpk.entries.items():
            if name == _INIT_BIN:
                # init.bin'i tek parça yerine metin ve font alt üyeleri olarak sun
                inner = self._load_init_bin()
                for sub in _INIT_EXPOSED:
                    if sub in inner:
                        out[f"{_INIT_PREFIX}{sub}"] = len(inner[sub])
                continue
            low = name.lower()
            if name in SKIP_NON_TEXT_FILES or any(low.startswith(p) for p in SKIP_NON_TEXT_PREFIXES):
                continue
            out[name] = entry.extract_size
        return out

    def read(self, member: str) -> bytes:
        if member.startswith(_INIT_PREFIX):
            sub = member[len(_INIT_PREFIX) :]
            inner = self._load_init_bin()
            if sub not in inner:
                raise FormatError(f"init.bin içinde '{sub}' bulunamadı.")
            return inner[sub]
        if member not in self._cpk.entries:
            raise FormatError(f"'{self._cpk.name}' içinde '{member}' bulunamadı.")
        return self._cpk.read(member)


class P4GCpkArchive:
    """Persona 4 Golden `data_e.cpk` arşiv biçimi."""

    name = "p4g_cpk"
    label = "Persona 4 Golden CPK arşivi (.cpk)"
    suffixes = (SUFFIX,)

    def detect(self, path: str, head: bytes) -> bool:
        base = path.rsplit("/", 1)[-1].lower()
        return base == ENGLISH_CPK and is_cpk(path, head)

    def open(self, game: object, path: str) -> _P4GCpkHandle:
        storage = game.open(path)  # type: ignore[attr-defined]
        return _P4GCpkHandle(CpkFile(storage, path))

    def rebuild(
        self,
        changes: Mapping[str, Mapping[str, bytes]],
        game: object,
    ) -> dict[str, bytes]:
        built: dict[str, bytes] = {}
        for cpk_path, member_changes in changes.items():
            if not member_changes:
                continue
            storage = game.open(cpk_path)  # type: ignore[attr-defined]
            cpk = CpkFile(storage, cpk_path)

            direct_changes: dict[str, bytes] = {}
            init_updates: dict[str, bytes] = {}
            for member, data in member_changes.items():
                if member.startswith(_INIT_PREFIX):
                    init_updates[member[len(_INIT_PREFIX) :]] = data
                else:
                    direct_changes[member] = data

            if init_updates:
                raw_init = cpk.read(_INIT_BIN)
                parsed_init = containers.parse_pak(raw_init)
                if parsed_init is None:
                    raise FormatError("data_e.cpk içindeki init.bin yeniden kurulum için ayrıştırılamadı.")
                direct_changes[_INIT_BIN] = containers.rebuild_pak(parsed_init, init_updates)

            built[cpk_path] = cpk.rebuild(direct_changes)
        return built
