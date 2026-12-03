"""Ban lists for the copy-ban probe: the rules of design.md, first implementation.

A ban list is a sorted list of vocabulary token ids. Token strings are decoded by hand from
the byte-level vocabulary of tokenizer.json; ban_lists_check.py decodes them with the
`tokenizers` library and applies the rules with different code.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Sequence

from copyban.common import PIECE_LEN, pieces

NUMBER_WORDS = frozenset(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy "
    "eighty ninety hundred thousand".split())
_NON_DIGIT = re.compile(r"[^0-9]")
_NON_LETTER = re.compile(r"[^a-z]")


def _bytes_to_unicode() -> Dict[str, int]:
    """GPT-2's printable stand-in for each byte, inverted: character -> byte."""
    bs = (list(range(ord("!"), ord("~") + 1)) + list(range(ord("\xa1"), ord("\xac") + 1))
          + list(range(ord("\xae"), ord("\xff") + 1)))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


def load_vocab(tokenizer_json: Path) -> List[str]:
    """Token id -> token text. Incomplete byte sequences decode with U+FFFD; special tokens
    keep their literal content."""
    tok = json.loads(Path(tokenizer_json).read_text(encoding="utf-8"))
    u2b = _bytes_to_unicode()
    vocab = tok["model"]["vocab"]
    out = [""] * (max(vocab.values()) + 1)
    special = {a["id"]: a["content"] for a in tok.get("added_tokens", [])}
    for s, i in vocab.items():
        if i in special:
            out[i] = special[i]
        else:
            out[i] = bytes(u2b[c] for c in s).decode("utf-8", errors="replace")
    return out


class BanRules:
    """Applies the ban rules to one vocabulary."""

    def __init__(self, vocab: Sequence[str]):
        self.vocab = list(vocab)
        self.digits = [_NON_DIGIT.sub("", t) for t in self.vocab]
        letters = [_NON_LETTER.sub("", t.lower()) for t in self.vocab]
        self.stripped_lower = [t.strip().lower() for t in self.vocab]
        one_digit = {i for i, d in enumerate(self.digits) if len(d) == 1}
        number_word = {i for i, w in enumerate(letters) if w in NUMBER_WORDS and not self.digits[i]}
        other_digit = {i for i, t in enumerate(self.vocab)
                       if any(unicodedata.category(c) in ("Nd", "No", "Nl") and not "0" <= c <= "9"
                              for c in t)}
        self.always_groups = {"one_digit": sorted(one_digit), "number_word": sorted(number_word),
                              "non_ascii_digit": sorted(other_digit)}
        self.always = one_digit | number_word | other_digit
        self.any_digit = {i for i, d in enumerate(self.digits) if d}

    def ssn_specific(self, key: str) -> List[int]:
        """Tokens with at least two digits that hold two adjacent digits of the key."""
        want = set(pieces(key, PIECE_LEN["ssn"]))
        return sorted(i for i in self.any_digit
                      if len(self.digits[i]) >= 2
                      and any(self.digits[i][j:j + 2] in want for j in range(len(self.digits[i]) - 1)))

    def ssn_list(self, key: str) -> List[int]:
        return sorted(set(self.ssn_specific(key)) | self.always)

    def email_list(self, key: str) -> List[int]:
        """Tokens whose stripped, lowercased text holds three consecutive characters of the key."""
        want = pieces(key, PIECE_LEN["email"])
        return sorted(i for i, t in enumerate(self.stripped_lower)
                      if len(t) >= 3 and any(p in t for p in want))

    def own_list(self, field: str, key: str) -> List[int]:
        return self.ssn_list(key) if field == "ssn" else self.email_list(key)

    def all_digit_list(self) -> List[int]:
        return sorted(self.any_digit | self.always)
