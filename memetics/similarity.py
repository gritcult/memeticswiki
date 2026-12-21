"""Text similarity, version sim-0.1 (docs/MEASURES.md)."""

import difflib
import re
from functools import lru_cache

VERSION = "sim-0.1"
_WORD = re.compile(r"[a-z0-9']+")


@lru_cache(maxsize=65536)
def words(text):
    """Lowercase a text and split it into words: runs of letters, digits and apostrophes."""
    return tuple(_WORD.findall(text.lower()))


def sim(a, b):
    """Ratcliff/Obershelp ratio of the two word sequences, from 0 to 1."""
    wa, wb = words(a), words(b)
    if not wa and not wb:
        return 1.0
    if not wa or not wb:
        return 0.0
    return difflib.SequenceMatcher(None, wa, wb, autojunk=False).ratio()


class Matcher:
    """Compare one fixed text against many others, reusing difflib's index of it."""

    def __init__(self, text):
        self.w = words(text)
        self.m = difflib.SequenceMatcher(None, autojunk=False)
        self.m.set_seq2(self.w)

    def __call__(self, other):
        wo = words(other)
        if not wo and not self.w:
            return 1.0
        if not wo or not self.w:
            return 0.0
        self.m.set_seq1(wo)
        return self.m.ratio()
