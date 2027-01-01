"""Offline lookup. Normalize search keys only, always return the original source text."""
import csv
import re
from collections import defaultdict
from functools import lru_cache


def plain(text):
    return ' '.join(re.sub('[^ء-غف-ي ]','',text.translate(str.maketrans('أإآٱى','ااااي'))).split())


class Corpus:
    def __init__(self, verses):
        self.verses = verses
        self.tokens = {ref:plain(row['arabic']).split() for ref,row in verses.items()}
        self.index = defaultdict(list)
        for ref,words in self.tokens.items():
            if len(words)>=2:
                self.index[tuple(words[:2])].append(ref)

    def find(self, query):
        if query in self.verses:
            return [self.verses[query]]
        key = plain(query)
        return [v for ref,v in self.verses.items()
                if (key and key in ' '.join(self.tokens[ref])) or
                any(query.casefold() in v[lang].casefold() for lang in ('id','en'))][:20]

    def detect(self, words):
        # Conservative full-verse matches. Ambiguous references remain alternatives.
        tokens = [plain(w['text']) for w in words]
        i = 0
        while i+1<len(tokens):
            refs = self.index.get((tokens[i],tokens[i+1]),())
            hits = [ref for ref in refs if self.tokens[ref]==tokens[i:i+len(self.tokens[ref])]]
            if hits:
                n = max(len(self.tokens[ref]) for ref in hits)
                yield dict(first=i,count=n,refs=[ref for ref in hits if len(self.tokens[ref])==n])
                i += n
            else:
                i += 1


@lru_cache(maxsize=1)
def corpus(home):
    verses = {}
    for line in (home/'quran-simple.txt').read_text().splitlines():
        if line and line[0].isdigit():
            surah,ayah,text = line.split('|',2)
            ref = surah+':'+ayah
            verses[ref] = dict(ref=ref,arabic=text)
    for lang,file in [('id','indonesian_affairs_v1.0.1.csv'),('en','english_saheeh_v1.1.2.csv')]:
        with (home/file).open(newline='') as stream:
            for row in csv.reader(stream):
                if len(row)>=4 and row[0].isdigit():
                    verses[row[1]+':'+row[2]][lang] = row[3]
    if len(verses)!=6236 or any(len(v)!=4 for v in verses.values()):
        raise ValueError('Incomplete Quran data')
    return Corpus(verses)
