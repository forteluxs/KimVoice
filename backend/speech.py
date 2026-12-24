"""Indonesian reading rules. Only effective speech, never the captions, passes through here."""
import re
from functools import lru_cache

WORDS = "nol satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas".split()


def number(n):
    if n < 12:
        return WORDS[n]
    if n < 20:
        return number(n-10)+" belas"
    for scale, unit in [(1000000000,"miliar"), (1000000,"juta"), (1000,"ribu"), (100,"ratus"), (10,"puluh")]:
        if n >= scale:
            q, r = divmod(n, scale)
            base = "se"+unit if q==1 and scale in (100,1000) else number(q)+" "+unit
            return base + (" "+number(r) if r else "")


INDONESIAN = {
    "Al-Qur’an": "Al Quran", "Al-Qur'an": "Al Quran", "أهل البيت": "Ahlul Bait",
    "السلام عليكم": "Assalamualaikum", "بسم الله": "Bismillah",
    "insyaallah": "insya Allah", "QS.": "Surah", "Ust.": "Ustaz", "No.": "nomor",
    "buah apel": "buah apél", "apel pagi": "apèl pagi",
    "teras rumah": "téras rumah", "rapat pleno": "rapat pléno",
}
SYMBOLS = {"ﷺ":" sallallahu alaihi wasallam", "ﷻ":" jalla jalaluhu"}

# Do not reinterpret times, versions, IP addresses or sections such as 12.35.
QUANTITY = re.compile(
    r"(?<![\w.,])(?P<rp>Rp\.?\s*)?(?P<ordinal>ke-)?"
    r"(?P<integer>[1-9]\d{0,2}(?:\.\d{3}){1,3}|\d{1,12})"
    r"(?:,(?P<fraction>\d{1,8}))?(?P<percent>\s*%)?(?!\w|[.,]\d)", re.I | re.ASCII)


def quantity(m):
    num = m["integer"].replace(".", "")
    words = " ".join(WORDS[int(d)] for d in num) if num.startswith("0") else number(int(num))
    if m["ordinal"]:
        words = "ke" + words
    if m["fraction"]:
        words += " koma " + " ".join(WORDS[int(d)] for d in m["fraction"])
    return words + (" rupiah" if m["rp"] else "") + (" persen" if m["percent"] else "")


def defaults(language):
    return {**SYMBOLS, **(INDONESIAN if language=="id" else {})}


@lru_cache(maxsize=24)
def rules(entries):
    # A single substitution pass prevents cascading replacements.
    pairs = {key.casefold(): value for key,value in entries}
    ordered = sorted(pairs,key=len,reverse=True)
    terms = [(r"(?<!\w)" if key[0].isalnum() else "") + re.escape(key) +
             (r"(?!\w)" if key[-1].isalnum() else "") for key in ordered]
    return re.compile("|".join(terms),re.I), pairs


CONTEXT = {
    "makan apel":"makan apél", "jus apel":"jus apél", "pohon apel":"pohon apél",
    "upacara apel":"upacara apèl", "mengikuti apel":"mengikuti apèl",
    "pejabat teras":"pejabat têras", "di teras":"di téras",
    "mental baja":"méntal baja", "kesehatan mental":"kesehatan méntal",
    "bola mental":"bola mêntal", "memerah susu":"mêmêrah susu",
    "wajah memerah":"wajah mêmérah", "kepala sekolah":"kêpala sêkolah",
}


def normalize(text, dictionary, language, natural=False):
    extra = {}
    if natural and language=="id":
        protected = {key.casefold() for key in dictionary}
        extra = {k:v for k,v in CONTEXT.items() if not protected.intersection(k.split())}
    entries = (*defaults(language).items(), *extra.items(), *dictionary.items())
    pattern, pairs = rules(entries)
    text = pattern.sub(lambda m: pairs.get(m[0].casefold(), m[0]), text)
    if language == "id":
        text = QUANTITY.sub(quantity, text)
    return " ".join(text.split())
