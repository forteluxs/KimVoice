"""Indonesian reading rules. Only effective speech, never the captions, passes through here."""
import re
from functools import lru_cache
from .pronunciation import ARABIC_SYMBOLS, ENGLISH_SYMBOLS, INITIALS_EN, INITIALS_ID, MIXED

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
    "Dr.":"Doktor", "Prof.":"Profesor", "kg":"kilogram", "km":"kilometer", "dll.":"dan lain-lain",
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


def defaults(language, natural=False):
    if language=="ar":
        return dict(ARABIC_SYMBOLS)
    if language=="en":
        return {**ENGLISH_SYMBOLS, **(INITIALS_EN if natural else {})}
    if language != "id":
        return dict(SYMBOLS)
    return {**SYMBOLS, **INDONESIAN, **(CONTEXT if natural else {})}


MARKS = re.compile("[\u064b-\u065f\u0670]")


@lru_cache(maxsize=24)
def rules(entries, initials=()):
    # A single substitution pass prevents cascading replacements.
    pairs = {key.casefold(): value for key,value in entries}
    ordered = sorted(pairs,key=len,reverse=True)
    terms = []
    for key in ordered:
        literal = re.escape(key)
        if key in initials:
            literal = "(?-i:"+literal.upper()+")"
        # Ignore vowel marks only inside known phrases. Leave other Arabic intact.
        if re.search("[أ-ي]",key):
            literal = re.sub("[أ-ي]",lambda m:m[0]+MARKS.pattern+"*",literal)
        terms.append((r"(?<!\w)" if key[0].isalnum() else "") + literal +
                     (r"(?!\w)" if key[-1].isalnum() else ""))
    return re.compile("|".join(terms),re.I), pairs


CONTEXT = {
    **MIXED, **INITIALS_ID,
    "membeli apel":"mêmbêli apél", "kebun apel":"kêbun apél",
    "apel siang":"apèl siang", "apel sore":"apèl soré",
    "teras depan":"téras dêpan",
    "seret kursi":"sérét kursi", "rezeki seret":"rêzêki sêrêt",
    "الحمد لله":"Alhamdulillah", "إن شاء الله":"insya Allah",
    "سبحان الله":"subhanallah", "رضي الله عنه":"radhiyallahu anhu",
    "Al-Fatihah":"Al Fatihah", "At-Taubah":"At Taubah", "Al-Hadid":"Al Hadid",
    "makan apel":"makan apél", "jus apel":"jus apél", "pohon apel":"pohon apél",
    "upacara apel":"upacara apèl", "mengikuti apel":"mengikuti apèl",
    "pejabat teras":"pejabat têras", "di teras":"di téras",
    "mental baja":"méntal baja", "kesehatan mental":"kesehatan méntal",
    "bola mental":"bola mêntal", "memerah susu":"mêmêrah susu",
    "wajah memerah":"wajah mêmérah", "kepala sekolah":"kêpala sêkolah",
}


def normalize(text, dictionary, language, natural=False):
    standard = defaults(language,natural)
    if natural and language=="id":
        protected = {key.casefold() for key in dictionary}
        # A per-word override also outranks built-in multi-word phrases.
        standard = {k:v for k,v in standard.items() if not protected.intersection(k.casefold().split())}
    if language=="id" and not any(k.casefold()=="dr." for k in dictionary):
        text = re.sub(r"(?<!\w)dr\.", "dokter", text)
    entries = (*standard.items(), *dictionary.items())
    overrides = {key.casefold() for key in dictionary}
    initials = tuple(k.casefold() for k in INITIALS_ID if k in standard and k.casefold() not in overrides)
    if language=="en":
        # Legacy Studio drafts include SAW. Do not rewrite the English verb "saw".
        initials += tuple(k.casefold() for k in dictionary if k.isascii() and k.isalpha() and k.isupper())
    pattern, pairs = rules(entries,initials)
    def replace(match):
        key = match[0].casefold()
        return pairs.get(key,pairs.get(MARKS.sub("",key),match[0]))
    text = pattern.sub(replace, text)
    if language == "id":
        # Keep an invalid date intact instead of reading its parts as quantities.
        text = NUMERIC.sub(lambda m: date_words(m) if m[1] else quantity(m), text)
    return " ".join(text.split())


MONTHS = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
DATE = re.compile(r"(?<![\w/])(\d{1,2})([/-])(\d{1,2})\2(\d{4})(?![\w/])")

NUMERIC = re.compile(DATE.pattern+"|"+QUANTITY.pattern, QUANTITY.flags)

def date_words(match):
    from datetime import date
    try:
        item = date(int(match[4]),int(match[3]),int(match[1]))
    except ValueError:
        return match[0]
    return f"{number(item.day)} {MONTHS[item.month-1]} {number(item.year)}"


UNITS = {"belas":1,"puluh":10,"ratus":100,"ribu":1000,"juta":10**6,"miliar":10**9}
DIGITS = {word:i for i,word in enumerate(WORDS)}
ITN = re.compile(r"\b(?:(?:"+"|".join([*DIGITS,*UNITS,"seratus","seribu"])+r")\b[ \t]*)+",re.I)


def inverse(text):
    """Conservative display ITN. Convert only canonical phrases that round-trip."""
    def numeral(m):
        phrase = m[0].rstrip().lower()
        total = part = 0
        for w in phrase.split():
            if w in DIGITS:
                part += DIGITS[w]
            elif w=="belas":
                part += 10
            elif w in ("puluh","ratus"):
                part = (part%10)*UNITS[w]+part-part%10
            elif w=="seratus":
                part += 100
            else:
                total += 1000 if w=="seribu" else part*UNITS[w]
                part = 0
        n = total+part
        return str(n)+m[0][len(phrase):] if number(n)==phrase else m[0]
    fractional = r"\bkoma ((?:(?:"+"|".join(WORDS[:10])+r")\b[ \t]*)+)"
    def digits(m):
        phrase = m[1].rstrip()
        return "koma "+"".join(str(DIGITS[w]) for w in phrase.lower().split())+m[1][len(phrase):]
    value = ITN.sub(numeral,re.sub(fractional,digits,text,flags=re.I))
    value = re.sub(r"\b(\d+) koma (\d+)\b",lambda m:m[1]+","+m[2].replace(" ",""),value)
    value = re.sub(r"\b(\d+(?:,\d+)?) rupiah\b",r"Rp\1",value,flags=re.I)
    value = re.sub(r"\b(\d+(?:,\d+)?) persen\b",r"\1%",value,flags=re.I)
    def calendar(m):
        from datetime import date
        try:
            month = [name.lower() for name in MONTHS].index(m[2].lower())+1
            return date(int(m[3]),month,int(m[1])).strftime("%d/%m/%Y")
        except ValueError:
            return m[0]
    return re.sub(r"\b(\d{1,2}) ([a-zA-Z]+) (\d{4})\b",calendar,value)
