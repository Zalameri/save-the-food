"""Arabic-friendly text normalisation so "طماطم" matches "الطماطم" and "طَماطِم"."""
import re

_DIACRITICS = re.compile("[\u064b-\u065f\u0670\u0640]")  # tashkeel and tatweel
_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})


def normalize(text: str) -> str:
    text = _DIACRITICS.sub("", text or "").translate(_MAP).lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text


def words(text: str) -> list[str]:
    """Words with a leading Arabic definite article 'ال' removed, so 'الطماطم' == 'طماطم'."""
    out = []
    for w in re.split(r"[^\w]+", normalize(text)):
        if len(w) > 3 and w.startswith("ال"):
            w = w[2:]
        if w:
            out.append(w)
    return out


_SUFFIXES = ("", "ه", "ات", "ين", "ا")  # single 'بصله', plural 'طماطمات', dual 'بيضتين' style endings


def _word_matches(word: str, key: str) -> bool:
    return word.startswith(key) and word[len(key):] in _SUFFIXES


def mentions(name: str, keyword: str) -> bool:
    """True when the food name has the keyword as a word (small endings allowed) or contains the keyword phrase."""
    k = normalize(keyword)
    if " " in k:
        return k in normalize(name)
    return any(_word_matches(w, k) for w in words(name))
