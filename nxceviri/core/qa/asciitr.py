"""ASCII'ye çevrilmiş Türkçe metnin harf onarımı: c g i o s u → ç ğ ı ö ş ü (ve büyükleri).

Eski yazı tipi Türkçe harfleri taşımadığı için çevirileri ASCII'ye çevrilmiş yamalar var ("tesekkur ederim"). Onarım
sözlük destekli ve temkinlidir:

- yalnızca yazım sözlüğünde olmayan (ya da `_ASCII_MISTAKES` listesindeki) sözcüklere bakılır; harfler tek tek
  değiştirilerek aday sözcükler üretilir (var olan bir Türkçe harf asla geri alınmaz);
- sözlükte olan aday tam bir tane ise sözcük değiştirilir; hiç ya da birden çok ise (sürat/surat gibi eşyazımlılar)
  dokunulmaz, birden çok olan bulguda "inceleme gerekli" diye bildirilir;
- harf büyüklüğü harf harf korunur: üretilen aday, orijinalle aynı konumlarda büyük/küçük harf taşır
  ("Iste" → "İşte", "ISTE" → "İŞTE"), `I` hem `İ` hem `I` olabilir, `i` hem `i` hem `ı`;
- orijinalde de geçen sözcükler (korunan adlar; kesme işaretli "Bob'll" içindeki "Bob" dahil) ve orijinaldeki en az 5
  harfli bir sözcükle başlayan, ek almış alıntılar (gluten → Gluteni), cümle ortasındaki özel adlar, kodlar ve sayılı
  sözcükler atlanır;
- çevirisinde zaten Türkçe harf (ç ğ ı İ ö ş ü) bulunan satırda sözcükler onarılmaz: yazar harfleri kullanıyordur,
  ASCII sözcük özel ad ya da ünlemdir (yazım denetimi yine bakar); soru eki düzeltmesi yine çalışır;
- satırda son hecesi ayrıca yinelenen sözcük ("Kihi hi hi") ünlem sayılır ve onarılmaz;
- tireli sözcüğün (`mun-hizli`) parçaları ayrı değerlendirilir: orijinalde geçen ya da sözlükte olan parçaya
  dokunulmaz, öteki parça kendi kuralıyla düzelir;
- ayrı yazılmış soru eki (mi/mı/mu/mü) önceki sözcüğün son ünlüsüne göre ünlü uyumuna sokulur.

Kontrol kodlarına dokunulmaz; sonuç tekrar çalıştırılınca değişmez.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Collection, Iterator
from dataclasses import dataclass

from nxceviri.core.spell.checker import SpellChecker, is_sentence_start, turkish_lower, words_of
from nxceviri.core.translate import placeholders

#: ASCII harf → Türkçe karşılıklı seçenekler (kendisi dahil).
_OPTIONS: dict[str, tuple[str, ...]] = {
    "c": ("c", "ç"),
    "g": ("g", "ğ"),
    "i": ("i", "ı"),
    "o": ("o", "ö"),
    "s": ("s", "ş"),
    "u": ("u", "ü"),
    "C": ("C", "Ç"),
    "G": ("G", "Ğ"),
    "I": ("I", "İ"),
    "O": ("O", "Ö"),
    "S": ("S", "Ş"),
    "U": ("U", "Ü"),
}
#: Bir sözcükte bundan çok değiştirilebilir harf varsa aday üretilmez (2^n büyür; uzun yabancı sözcükler).
_MAX_TOGGLES = 10
#: Sözlükte ASCII biçimi geçerli sayılsa da çevirilerde neredeyse hep Türkçe harfleri düşmüş yazım hatası olan,
#: belirsiz olmayan yaygın sözcükler (yalnızca tek Türkçe karşılığı olanlar). `surat`/`sürat` gibi ASCII biçimi de
#: gerçek bir sözcük olanlar, `oldu`/`öldü` gibi ikisi de yaygın olanlar ve eşyazımlılar (cok → çok/çök) KONMAZ.
_ASCII_MISTAKES = frozenset({"simdi", "sey", "aksam", "buyuk", "tum", "basla", "yasam"})
_PARTICLES = frozenset({"mi", "mı", "mu", "mü"})
#: Soru ekinin ünlüsü, önceki sözcüğün son ünlüsüne göre.
_HARMONY = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
#: İnce ve kalın ünlüler (ses uyumu denetimi; küçük harf).
_FRONT = frozenset("eiöü")
_BACK = frozenset("aıou")
#: Yalnızca Türkçede bulunan harfler: satırda biri varsa satır ASCII'ye çevrilmiş sayılmaz.
_TURKISH_LETTERS = frozenset("çğıöşüÇĞİÖŞÜ")
#: Orijinaldeki bu uzunlukta (ya da uzun) bir sözcükle başlayan çeviri sözcüğü o sözcüğün ekli biçimi sayılır.
_MIN_SOURCE_STEM = 5
_LETTER_RUN = re.compile(r"[^\W\d_]+")
_BLANKS = " \t "


@dataclass(frozen=True)
class AsciiRepair:
    text: str
    #: Yapılan değişiklikler: (eski sözcük, yeni sözcük); soru ekleri de dahil.
    changes: tuple[tuple[str, str], ...] = ()
    #: Birden çok sözlük adayı olduğu için dokunulmayan sözcükler ve adayları: (anahtar, adaylar); tekrarsız.
    #: Anahtar `fold` ile küçültülmüş sözcüktür; seçilen aday `apply_choice` ile projeye uygulanır.
    choices: tuple[tuple[str, tuple[str, ...]], ...] = ()

    @property
    def ambiguous(self) -> tuple[str, ...]:
        """Dokunulmayan belirsiz sözcükler (küçük harfle, tekrarsız)."""
        return tuple(word for word, _candidates in self.choices)


def _turkish_upper(char: str) -> str:
    return {"i": "İ", "ı": "I"}.get(char, char.upper())


def fold(word: str) -> str:
    """Belirsiz sözcüğün anahtarı: küçük harf; ASCII `I` hem `i` hem `ı` olabileceği için `i` sayılır, `İ` kalır."""
    return word.replace("İ", "").replace("I", "i").lower().replace("", "İ")


def _wanted(text: str, start: int, word: str) -> bool:
    """Onarıma aday sözcük mü: cümle ortasında büyük harfle başlayan (özel ad) sözcük aday değildir."""
    return not (word[0].isupper() and not word.isupper() and not is_sentence_start(text, start))


def _source_words(source: str) -> set[str]:
    """Orijinaldeki sözcükler, tireli sözcüklerin parçaları ve kesme işaretli sözcüklerin parçaları (küçük harfle)."""
    found: set[str] = set()
    for word, _start in words_of(source):
        found.add(turkish_lower(word))
        found.update(turkish_lower(part) for part in word.split("-"))
    # `words_of` kesme işaretli sözcükleri atlar: "Bob'll" içindeki "Bob" da orijinalde geçen sözcüktür.
    visible = placeholders.TOKEN_RE.sub(" ", source)
    found.update(turkish_lower(run) for run in _LETTER_RUN.findall(visible))
    return found


def _derived_from_source(word: str, from_source: set[str]) -> bool:
    """Sözcük orijinaldeki (en az 5 harfli) bir sözcüğün ekli biçimi mi: gluten → Gluteni, barista → Baristanın."""
    low = turkish_lower(word)
    return any(len(stem) >= _MIN_SOURCE_STEM and low.startswith(stem) for stem in from_source)


def _echoed(word: str, word_start: int, text: str) -> bool:
    """Sözcüğün son hecesi satırda ayrıca yineleniyor mu ("Kihi hi hi"): ünlemdir, Türkçe harfi düşmüş sözcük değil."""
    low = turkish_lower(word)
    others = (turkish_lower(w) for w, start in words_of(text) if start != word_start)
    return any(2 <= len(other) < len(low) and low.endswith(other) for other in others)


def _parts(word: str, start: int) -> Iterator[tuple[str, int]]:
    """Tireli sözcüğün parçaları ve konumları (tiresiz sözcükte sözcüğün kendisi)."""
    offset = 0
    for part in word.split("-"):
        yield part, start + offset
        offset += len(part) + 1


def _known(spell: SpellChecker, word: str, extra: Collection[str]) -> bool:
    """Sözcük geçerli mi: ASCII yazım hatası listesindeki sözcük (`extra`dakiler hariç) sözlükte olsa da geçersizdir."""
    # `I` hem `i` hem `ı` sayılabildiği için büyük ASCII sözcük iki küçültmeyle de denenir ("SIMDI", "SİMDİ").
    forms = {word.lower(), turkish_lower(word)}
    if forms & _ASCII_MISTAKES and not forms & {e.lower() for e in extra}:
        return False
    return spell.is_known(word, extra)


def _disharmonic(word: str, candidate: str) -> bool:
    """Adayda eklenen bir ünlü (ı ö ü) iki yanındaki ünlülerle ses uyumuna aykırı mı: önceki ve sonraki ünlü varsa
    ve ikisi de öteki sınıftansa (ince/kalın). Gerçek Türkçe sözcükte neredeyse hiç olmaz; sözlük süzgecinin yanlış
    olumlu verdiği anlamsız adayları (ırönıkselfıe, kuküyu) eler. Tek yanı uyumsuz alıntılar (otobüs, kıble) geçer."""
    vowels = [(n, c) for n, c in enumerate(turkish_lower(candidate)) if c in _FRONT or c in _BACK]
    for k, (n, c) in enumerate(vowels):
        if word[n] == candidate[n] or c not in "ıöü":
            continue
        if 0 < k < len(vowels) - 1:
            other = _BACK if c in _FRONT else _FRONT
            if vowels[k - 1][1] in other and vowels[k + 1][1] in other:
                return True
    return False


def _implausible(word: str) -> bool:
    """Onarılmayacak biçimler: camelCase (#ileriDönüşüm) ve aynı harfin üç kez yinelendiği uzatmalar (istiyoruuuum)."""
    if any(a.islower() and b.isupper() for a, b in itertools.pairwise(word)):
        return True
    return any(a == b == c for a, b, c in zip(word, word[1:], word[2:], strict=False))


def _candidates(word: str) -> list[str]:
    """Sözcüğün değiştirilebilir harflerinin tüm kombinasyonları (kendisi hariç); çoksa boş."""
    spots = [n for n, c in enumerate(word) if c in _OPTIONS]
    if not spots or len(spots) > _MAX_TOGGLES or _implausible(word):
        return []
    out: list[str] = []
    for combo in itertools.product(*(_OPTIONS[word[n]] for n in spots)):
        chars = list(word)
        for n, c in zip(spots, combo, strict=True):
            chars[n] = c
        candidate = "".join(chars)
        if candidate != word and not _disharmonic(word, candidate):
            out.append(candidate)
    return out


def _repair_particles(text: str, changes: list[tuple[str, str]]) -> str:
    """Ayrı yazılmış soru eklerini önceki sözcüğe göre düzeltir (önceki parça sözcük değilse dokunmaz)."""
    found = list(words_of(text))
    edits: list[tuple[int, int, str]] = []
    for k in range(1, len(found)):
        word, start = found[k]
        prev, prev_start = found[k - 1]
        if turkish_lower(word) not in _PARTICLES or (word[0].isupper() and not word.isupper()):
            continue
        gap = text[prev_start + len(prev) : start]
        vowel = next((c for c in reversed(turkish_lower(prev)) if c in _HARMONY), None)
        if not gap or gap.strip(_BLANKS) or vowel is None:
            continue
        target = "m" + _HARMONY[vowel]
        if turkish_lower(word) == target:
            continue
        new = "".join(_turkish_upper(c) if o.isupper() else c for c, o in zip(target, word, strict=True))
        edits.append((start, start + len(word), new))
        changes.append((word, new))
    for start, end, new in reversed(edits):
        text = text[:start] + new + text[end:]
    return text


def repair_ascii_turkish(
    source: str, text: str, spell: SpellChecker, extra: Collection[str] = frozenset()
) -> AsciiRepair:
    """Çevirideki ASCII'ye çevrilmiş sözcükleri onarır; `extra`: ek kabul edilen sözcükler (oyun sözlüğü vb.)."""
    from_source = _source_words(source)
    edits: list[tuple[int, int, str]] = []
    changes: list[tuple[str, str]] = []
    choices: dict[str, tuple[str, ...]] = {}
    stripped = not any(c in _TURKISH_LETTERS for c in placeholders.TOKEN_RE.sub(" ", text))
    for word, word_start in words_of(text) if stripped else ():
        if turkish_lower(word) in from_source or _known(spell, word, extra) or not _wanted(text, word_start, word):
            continue
        if _derived_from_source(word, from_source) or _echoed(word, word_start, text):
            continue
        for part, start in _parts(word, word_start):
            if turkish_lower(part) in from_source or _known(spell, part, extra):
                continue
            known = [c for c in _candidates(part) if _known(spell, c, extra)]
            if len(known) == 1:
                edits.append((start, start + len(part), known[0]))
                changes.append((part, known[0]))
            elif known:
                choices.setdefault(fold(part), tuple(turkish_lower(c) for c in known))
    for start, end, new in reversed(edits):
        text = text[:start] + new + text[end:]
    text = _repair_particles(text, changes)
    return AsciiRepair(text, tuple(changes), tuple(choices.items()))


def apply_choice(source: str, text: str, key: str, new: str) -> str:
    """Belirsiz sözcüğü (`fold` anahtarı `key`) seçilen yazımla (`new`, küçük harfli) değiştirir.

    Yalnızca tam sözcükler (ve tireli sözcüğün tam parçaları) değişir; harf büyüklüğü harf harf korunur.
    Orijinalde geçen sözcüklere, cümle ortasındaki özel adlara ve kodlara dokunulmaz (onarımdaki kurallar).
    """
    if len(new) != len(key) or key not in fold(text):
        return text
    from_source = _source_words(source)
    edits: list[tuple[int, int, str]] = []
    for word, word_start in words_of(text):
        if not _wanted(text, word_start, word):
            continue
        for part, start in _parts(word, word_start):
            if fold(part) == key and turkish_lower(part) not in from_source:
                shaped = "".join(_turkish_upper(c) if o.isupper() else c for c, o in zip(new, part, strict=True))
                edits.append((start, start + len(part), shaped))
    for start, end, shaped in reversed(edits):
        text = text[:start] + shaped + text[end:]
    return text
