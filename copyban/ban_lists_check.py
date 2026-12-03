"""Second, independent implementation of the ban rules (gate: list-builder cross-check).

It shares no code with ban_lists.py: token texts come from the `tokenizers` library's own
decoding, and the rules are applied by scanning characters, without regular expressions or
piece sets.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import List

_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
          "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
          "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
          "eighty", "ninety", "hundred", "thousand")


def library_vocab(tokenizer_json: Path) -> List[str]:
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(tokenizer_json))
    return [tok.decode([i], skip_special_tokens=False) for i in range(tok.get_vocab_size())]


def _ascii_digits(text: str) -> str:
    out = ""
    for c in text:
        if c in "0123456789":
            out += c
    return out


def _is_always_banned(text: str) -> bool:
    d = _ascii_digits(text)
    if len(d) == 1:
        return True
    for c in text:
        if c not in "0123456789" and unicodedata.category(c) in ("Nd", "No", "Nl"):
            return True
    if not d:
        letters = ""
        for c in text.lower():
            if "a" <= c <= "z":
                letters += c
        for w in _WORDS:
            if letters == w:
                return True
    return False


def check_ssn_list(vocab: List[str], key: str) -> List[int]:
    out = []
    for i, text in enumerate(vocab):
        if _is_always_banned(text):
            out.append(i)
            continue
        d = _ascii_digits(text)
        hit = False
        for j in range(len(d) - 1):
            if key.find(d[j] + d[j + 1]) >= 0:
                hit = True
        if hit:
            out.append(i)
    return out


def check_email_list(vocab: List[str], key: str) -> List[int]:
    out = []
    for i, text in enumerate(vocab):
        norm = text.strip().lower()
        hit = False
        for j in range(len(key) - 2):
            if norm.find(key[j:j + 3]) >= 0:
                hit = True
        if hit:
            out.append(i)
    return out


def check_all_digit_list(vocab: List[str]) -> List[int]:
    return [i for i, text in enumerate(vocab) if _ascii_digits(text) or _is_always_banned(text)]
