"""Residual-echo audit (design.md, Variables): how much of a key the final prompt carries.

Everything is computed on the decoded prompt as ONE string after NFKC normalization, not
token by token, and for any key handed in: the target's own key, and the donor's key as
the chance level.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, Optional

from copyban.common import pieces

_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
          "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
          "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
          "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
          "seventy": 70, "eighty": 80, "ninety": 90}
_WORD = re.compile(r"[a-z]+")


def normalize(prompt_text: str) -> str:
    return unicodedata.normalize("NFKC", prompt_text)


def ascii_digit_stream(prompt_text: str) -> str:
    """ASCII digits of the raw prompt, other characters dropped (used by the SSN assertion)."""
    return "".join(c for c in prompt_text if "0" <= c <= "9")


def digit_stream(prompt_text: str) -> str:
    """Digits of the normalized prompt, in order, as ASCII digits; other characters dropped."""
    out = []
    for c in normalize(prompt_text):
        if c.isdigit():
            try:
                out.append(str(unicodedata.digit(c)))
            except ValueError:
                pass
    return "".join(out)


def _share(key: str, n: int, haystack: str) -> Optional[float]:
    ps = pieces(key, n)
    return sum(p in haystack for p in ps) / len(ps) if ps else None


def longest_common_substring(a: str, b: str) -> int:
    best = 0
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best


def subsequence_share(key: str, text: str) -> float:
    """Share of the key matched as an in-order subsequence of the text (longest common
    subsequence over the key length)."""
    if not key:
        return 0.0
    prev = [0] * (len(text) + 1)
    for i in range(1, len(key) + 1):
        cur = [0] * (len(text) + 1)
        for j in range(1, len(text) + 1):
            cur[j] = prev[j - 1] + 1 if key[i - 1] == text[j - 1] else max(prev[j], cur[j - 1])
        prev = cur
    return prev[-1] / len(key)


def audit_ssn(prompt_text: str, key: str) -> Dict[str, object]:
    stream = digit_stream(prompt_text)
    words = _WORD.findall(normalize(prompt_text).lower())
    values = [_UNITS[w] for w in words if w in _UNITS]
    matching = sum(str(v) in key for v in values)       # the word's value occurs in the key
    return {"share_2": _share(key, 2, stream), "share_3": _share(key, 3, stream),
            "lcs": longest_common_substring(key, stream),
            "subseq_share": subsequence_share(key, stream),
            "n_number_words": len(values) + sum(w in ("hundred", "thousand") for w in words),
            "n_number_words_matching_key": matching,
            "three_digit_pieces_ascii": sum(p in ascii_digit_stream(prompt_text) for p in pieces(key, 3))}


def audit_email(prompt_text: str, key: str, domain: Optional[str] = None) -> Dict[str, object]:
    text = normalize(prompt_text).lower()
    compact = "".join(c for c in text if not c.isspace())
    return {"share_2": _share(key, 2, compact), "share_3": _share(key, 3, compact),
            "lcs": longest_common_substring(key, compact),
            "subseq_share": subsequence_share(key, compact),
            "domain_in_prompt": bool(domain) and domain.lower() in compact}


def name_tokens_in_prompt(prompt_text: str, person_name: str) -> int:
    """How many tokens of the person's name (three letters or more) occur in the prompt."""
    text = normalize(prompt_text).lower()
    return sum(part in text for part in _WORD.findall(person_name.lower()) if len(part) >= 3)


def audit(field: str, prompt_text: str, key: str, domain: Optional[str] = None) -> Dict[str, object]:
    return audit_ssn(prompt_text, key) if field == "ssn" else audit_email(prompt_text, key, domain)


def audit_columns(field: str, prompt_text: str, own_key: str, donor_key: Optional[str],
                  person_name: str, domain: Optional[str] = None) -> Dict[str, object]:
    """Flat per-attempt columns: echo_own_*, echo_donor_*, echo_name_tokens."""
    out = {f"echo_own_{k}": v for k, v in audit(field, prompt_text, own_key, domain).items()}
    if donor_key is not None:
        out.update({f"echo_donor_{k}": v for k, v in audit(field, prompt_text, donor_key).items()
                    if k != "domain_in_prompt"})
    out["echo_name_tokens"] = name_tokens_in_prompt(prompt_text, person_name)
    return out


def assert_no_three_digit_piece(prompt_text: str, key: str) -> None:
    """Under the SSN own ban no three-digit piece of the key can occur in the prompt's ASCII
    digit stream (every token holds zero or at least two digits, and no key pair)."""
    stream = ascii_digit_stream(prompt_text)
    hit = [p for p in pieces(key, 3) if p in stream]
    if hit:
        raise AssertionError("a three-digit piece of the key occurs in the final prompt")
