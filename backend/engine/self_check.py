"""NUMBERS THAT PROVE THEMSELVES (RUN T18, phase 4).

Some numbers carry their own check, and a misread digit breaks it: a bank
routing number (checksum), an IBAN (mod 97), a card number (Luhn), a date that
exists, a figure that a sum or a running balance on the page gives exactly. On
a scan a reading that passes needs no flag; of two readings, the one that
passes is the right one. Nothing here calls a model."""
from __future__ import annotations

import re

from two_readers import number

_ROUTING = re.compile(r"\b(?:routing|aba|rtn|transit)\b", re.I)
_CARD = re.compile(r"\bcard\b", re.I)


def routing(t) -> bool:
    d = re.sub(r"[\s-]", "", str(t))
    if not re.fullmatch(r"\d{9}", d):
        return False
    a = int(d[:2])
    if not (1 <= a <= 12 or 21 <= a <= 32 or 61 <= a <= 72 or a == 80):
        return False
    n = [int(x) for x in d]
    return (3 * (n[0] + n[3] + n[6]) + 7 * (n[1] + n[4] + n[7]) + n[2] + n[5] + n[8]) % 10 == 0


#: how long a country's IBAN is (the ones an English document is likely to print)
_IBAN = {"AE": 23, "GB": 22, "DE": 22, "FR": 27, "ES": 24, "IT": 27, "NL": 18, "IE": 22, "SA": 24, "QA": 29, "KW": 30,
         "BH": 22, "OM": 23, "JO": 30, "LB": 28, "CH": 21, "BE": 16, "AT": 20, "PT": 25, "PL": 28, "SE": 24, "DK": 18,
         "NO": 15, "FI": 18, "LU": 20, "GR": 27, "CY": 28, "MT": 31, "TR": 26, "PK": 24, "EG": 29, "IL": 23}


def iban(t) -> bool:
    s = re.sub(r"[\s-]", "", str(t)).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", s) or len(s) != _IBAN.get(s[:2], len(s)):
        return False
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def luhn(t) -> bool:
    d = re.sub(r"[\s-]", "", str(t))
    if not re.fullmatch(r"[3-6]\d{12,18}", d):
        return False
    tot = 0
    for i, c in enumerate(reversed(d)):
        x = int(c) * (1 + i % 2)
        tot += x - 9 if x > 9 else x
    return tot % 10 == 0


def proves(value, label="") -> bool:
    """The number's own check digits say it was read right. A routing or a
    card number is taken for one only where the page (or the template) says
    so: any nine digits pass one time in ten."""
    return iban(value) or (bool(_ROUTING.search(str(label))) and routing(value)) \
        or (bool(_CARD.search(str(label))) and luhn(value))


def a_date(t) -> bool:
    """A numeric date that exists."""
    m = re.fullmatch(r"(\d{1,4})([/.-])(\d{1,2})\2(\d{1,4})", str(t).strip())
    if not m:
        return False
    a, b, c = int(m[1]), int(m[3]), int(m[4])
    if len(m[1]) == 4:
        return len(m[4]) <= 2 and 1900 <= a <= 2100 and 1 <= b <= 12 and 1 <= c <= 31
    return len(m[4]) in (2, 4) and (c < 100 or 1900 <= c <= 2100) and max(a, b) <= 31 and 1 <= min(a, b) <= 12


def choose(t, others, label=""):
    """Of two readings of one number, the one that passes: (text, True), or
    (t, False) when both, or neither, or only equals do."""
    for test in (lambda x: proves(x, label), a_date):
        good = [x for x in dict.fromkeys([str(t), *map(str, others)]) if x.strip() and test(x)]
        same = {re.sub(r"[\s-]", "", x) if test is not a_date else x for x in good}
        if len(same) == 1:
            # a date that exists does not prove itself against a reading that is no date at all
            if good[0] == str(t) and (test is a_date):
                return str(t), False
            return good[0], True
        if same:
            return str(t), False
    return str(t), False


# ── a figure the page's own arithmetic gives ────────────────────────────────

def _value(w):
    t = str(w["text"])
    if not re.fullmatch(r"[-+($£€]*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?[)-]*", t):
        return None
    return number(t)


def by_arithmetic(word, words, text=None) -> bool:
    """The figure `word` (read as `text`) is given exactly by other figures on
    the page: the balance before it and the movement beside it, the
    difference of two balances, or the sum of the figures above it. Only
    figures of three digits and more: a small one adds up by chance."""
    x = number(text if text is not None else word["text"])
    if x is None or len(re.sub(r"\D", "", str(text or word["text"]))) < 3:
        return False
    h = max(1.0, word["bottom"] - word["top"])
    mid = lambda w: (w["top"] + w["bottom"]) / 2
    figs = [(w, v) for w in words if w is not word and w.get("id") != word.get("id")
            for v in [_value(w)] if v is not None]
    beside = [(w, v) for w, v in figs if abs(mid(w) - mid(word)) < 0.6 * h]
    col = sorted(((w, v) for w, v in figs if abs(w["x1"] - word["x1"]) < 1.2 * h), key=lambda q: mid(q[0]))
    up = [q for q in col if mid(q[0]) < mid(word) - 0.6 * h]
    down = [q for q in col if mid(q[0]) > mid(word) + 0.6 * h]

    def is_(v):
        return abs(abs(v) - abs(x)) < 0.0051
    # a running balance: the one above and the movement beside it (or below)
    for q, at in ((up[-1:], beside), (down[:1], None)):
        for w, v in q:
            row = at if at is not None else [(a, b) for a, b in figs if abs(mid(a) - mid(w)) < 0.6 * h and a is not w]
            for _a, m in row:
                if abs(m) >= 1 and (is_(v + m) or is_(v - m)):
                    return True
    # a movement: the balances of this line and the one above
    for w, v in beside:
        above = [q for q in figs if abs(q[0]["x1"] - w["x1"]) < 1.2 * h and mid(q[0]) < mid(w) - 0.6 * h]
        if above and is_(v - max(above, key=lambda q: mid(q[0]))[1]):
            return True
    # a total: the figures above it, at least two, nearest first
    run = 0.0
    for k, (_w, v) in enumerate(reversed(up), 1):
        run += v
        if k >= 2 and is_(run):
            return True
        if k > 60:
            break
    return False


def part_of_a_sum(word, words, text=None) -> bool:
    """... or it is one of the figures another one is the sum of."""
    x = number(text if text is not None else word["text"])
    if x is None or len(re.sub(r"\D", "", str(text or word["text"]))) < 3:
        return False
    h = max(1.0, word["bottom"] - word["top"])
    mid = lambda w: (w["top"] + w["bottom"]) / 2
    col = sorted(((w, _value(w)) for w in words if w.get("id") != word.get("id") and _value(w) is not None
                  and abs(w["x1"] - word["x1"]) < 1.2 * h), key=lambda q: mid(q[0]))
    seq = [v for _w, v in col if mid(_w) < mid(word)], [v for _w, v in col if mid(_w) > mid(word)]
    for i in range(0, min(12, len(seq[0])) + 1):          # how many above it belong to the sum
        acc = sum(seq[0][len(seq[0]) - i:]) + x
        for j, v in enumerate(seq[1][:20]):
            if i + j >= 1 and abs(acc - v) < 0.0051:
                return True
            acc += v
    return False
