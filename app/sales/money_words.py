"""Bounded Vietnamese money phrases. Unsupported fragments are never guessed or cropped."""
from dataclasses import dataclass
import re
import unicodedata


DIGITS={'khong':0,'mot':1,'hai':2,'ba':3,'bon':4,'nam':5,'sau':6,'bay':7,'tam':8,'chin':9}
ONES=DIGITS|{'tu':4,'lam':5}
WORDS=set(ONES)|{'muoi','tram','linh','le','nghin','ngan','trieu','ty','ruoi','dong','vnd'}
NUMBERS=set(ONES)|{'muoi','tram','ruoi'}
RUN=re.compile(r'(?<!\w)(?:'+'|'.join(sorted(NUMBERS))+r')(?:\s+(?:'+'|'.join(sorted(WORDS))+r'))*(?!\w)')
MARKERS={'muoi','tram','nghin','ngan','trieu','ty','ruoi','dong','vnd'}


@dataclass(frozen=True)
class WordMoney:
    begin:int
    finish:int
    value:int|None
    def start(self):return self.begin
    def end(self):return self.finish


def under100(words):
    if not words:return None
    if len(words)==1:return 10 if words[0]=='muoi' else DIGITS.get(words[0])
    if words[0]=='muoi':base=10;tail=words[1:]
    elif len(words)>1 and DIGITS.get(words[0],0)>=2 and words[1]=='muoi':base=DIGITS[words[0]]*10;tail=words[2:]
    else:return None
    if not tail:return base
    if len(tail)==1 and ONES.get(tail[0],0)>0:return base+ONES[tail[0]]
    return None


def coefficient(words):
    if len(words)>=2 and words[0] in DIGITS and DIGITS[words[0]]>0 and words[1]=='tram':
        base=DIGITS[words[0]]*100;tail=words[2:]
        if not tail:return base
        if tail==['ruoi']:return base+50
        if len(tail)==2 and tail[0] in {'linh','le'} and ONES.get(tail[1],0)>0:return base+ONES[tail[1]]
        rest=under100(tail)
        return base+rest if rest is not None and rest>=10 else None
    return under100(words)


def parse(words):
    """Explicit đồng/nghìn/ngàn/triệu only; no implied thousands or slang."""
    words=list(words);currency=bool(words and words[-1] in {'dong','vnd'})
    if currency:words.pop()
    if not words:return None
    if words.count('trieu')==1:
        index=words.index('trieu');upper=coefficient(words[:index]);tail=words[index+1:]
        if upper is None:return None
        if not tail:return upper*1_000_000
        if tail==['ruoi']:return upper*1_000_000+500_000
        if tail[-1] in {'nghin','ngan'}:
            lower=coefficient(tail[:-1])
            if lower is not None:return upper*1_000_000+lower*1000
        return None
    if words[-1] in {'nghin','ngan'}:
        value=coefficient(words[:-1])
        return value*1000 if value is not None else None
    return coefficient(words) if currency else None


def mentions(text,original,offsets):
    """Use maximal word runs, including invalid runs so valid suffixes cannot escape."""
    for match in RUN.finditer(text):
        tokens=list(re.finditer(r'\S+',match.group()));words=[m.group() for m in tokens];begin=match.start()
        if not MARKERS.intersection(words):continue
        # Accent folding merges tầm (about) and tám (eight). A leading tầm is
        # the budget cue, never an extra digit in the amount.
        if len(words)>1 and words[0]=='tam':
            first_end=begin+tokens[0].end()
            source=unicodedata.normalize('NFC',original[offsets[begin][0]:offsets[first_end-1][1]]).lower()
            if source=='tầm' or source=='tam' and parse(words[1:]) is not None:
                begin+=tokens[1].start();words=words[1:]
        yield WordMoney(begin,match.end(),parse(words))
