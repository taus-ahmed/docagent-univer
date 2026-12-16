"""NUMBERS THAT PROVE THEMSELVES (RUN T18, phase 4).

Some numbers carry their own check, and a misread digit breaks it: a bank
routing number (checksum), an IBAN (mod 97), a card number (Luhn), a date that
exists, a figure that a sum or a running balance on the page gives exactly. On
a scan a reading that passes needs no flag; of two readings, the one that
passes is the right one. Nothing here calls a model."""
from __future__ import annotations

import itertools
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


# ── RUN T22 step 8 (owner S1.2): a balance-forward column solved ────────────
#: the digits a scan reads one for another: their glyphs differ by one closed
#: loop or one short stroke (0/6/8/9 by a loop, 5/6 and 3/8 by a closed bowl,
#: 1/7 by the top bar). A character class, no figure of any document.
DIGIT_TWINS = {"0": "689", "6": "0589", "8": "0369", "9": "068",
               "5": "6", "3": "8", "1": "7", "7": "1"}
#: a balance-forward block is 3 to 6 figures (first, the movements, last)
LEDGER_MIN, LEDGER_MAX = 3, 6
#: lines of one block follow at most this many word heights apart (a line
#: pitch is about 2 heights; one blank line between is still the block)
LEDGER_PITCH = 3.0
#: only a figure of this many digits is solved for. Up to 16 sign patterns
#: over a few blocks give dozens of solutions; for a short figure one of them
#: lands one digit from the reading by chance (a deductions list adds three
#: small figures to one digit of a fourth), for a long one it does not
#: (about 10 one-digit neighbours among 100,000 values)
LEDGER_DIGITS = 5


def one_digit_apart(a, b) -> bool:
    """Two digit strings of one length that differ in ONE place, by a pair of
    digits a scan reads one for another."""
    a, b = re.sub(r"\D", "", str(a)), re.sub(r"\D", "", str(b))
    if len(a) != len(b) or not a:
        return False
    d = [(x, y) for x, y in zip(a, b) if x != y]
    return len(d) == 1 and d[0][1] in DIGIT_TWINS.get(d[0][0], "")


def as_figure(v, like) -> str:
    """`v` written in the shape of the figure `like` (its sign, its separators)."""
    s = str(like)
    pre = re.match(r"[-+(]*[$£€]?\s?", s).group(0)
    post = re.search(r"[)-]*$", s).group(0)
    grouped = len(re.sub(r"\D", "", s)) > 5 or "," in s
    return f"{pre}{v:,.2f}{post}" if grouped else f"{pre}{v:.2f}{post}"


#: RUN T23 R6: a block figure readers read in several ways enters the
#: equation with each of its readings, at most this many combinations per
#: block (beyond it the block decides nothing)
LEDGER_COMBOS = 16


def by_the_column(word, words, readings=(), firm=lambda w: True, values=None):
    """The figure `word` solved from its balance-forward block, or None.

    A block is a run of 3-6 figures with cents sharing a right edge, line
    after line (`LEDGER_PITCH`): its last equals its first plus or minus
    every figure between. When the figure read breaks every such equation,
    the equation is solved for it. The solution is taken only when ONE value
    is found over every block and sign pattern, it is one confusable digit
    from the figure read or from another reading of it, and every other
    figure of the block is firm (`firm(w)`: no reader read other digits).
    The page's own arithmetic points to the digit: nothing is invented.

    RUN T23 R6: with `values(w)` (the values a figure's own readings give),
    a figure that is not firm no longer drops its block: the equation is
    tried with each of its readings, and the ONE-value test above runs over
    all of them. A reader's minority reading of a neighbour cannot make the
    block prove a second value, and cannot silence the block either."""
    cents = re.compile(r"\d\.\d{2}\W*$")
    if not cents.search(str(word["text"])) or number(word["text"]) is None \
            or len(re.sub(r"\D", "", str(word["text"]))) < LEDGER_DIGITS:
        return None
    h = max(1.0, word["bottom"] - word["top"])
    mid = lambda w: (w["top"] + w["bottom"]) / 2
    col = sorted([w for w in words if (w is word or w.get("id") != word.get("id"))
                  and abs(w["x1"] - word["x1"]) < 1.2 * h and cents.search(str(w["text"]))
                  and (w is word or _value(w) is not None)], key=mid)
    k = next(i for i, w in enumerate(col) if w is word)
    lo = hi = k                                   # the block: lines in a row
    while lo > 0 and mid(col[lo]) - mid(col[lo - 1]) <= LEDGER_PITCH * h:
        lo -= 1
    while hi < len(col) - 1 and mid(col[hi + 1]) - mid(col[hi]) <= LEDGER_PITCH * h:
        hi += 1
    seen = [str(word["text"])] + [str(r) for r in readings if r and re.search(r"\d", str(r))]
    x0 = abs(number(word["text"]))
    found, holds = set(), False
    for i in range(lo, k + 1):
        for j in range(max(k, i + LEDGER_MIN - 1), min(hi, i + LEDGER_MAX - 1) + 1):
            blk = col[i:j + 1]
            choices = []
            for w in blk:
                if w is word:
                    choices.append([None])
                elif firm(w):
                    choices.append([_value(w)])
                elif values is None:
                    choices = None
                    break
                else:
                    sg = -1 if (_value(w) or 0) < 0 else 1     # the sign the figure is printed with
                    choices.append(sorted({round(sg * abs(v), 2) for v in values(w) or () if v is not None}))
            if choices is None or not all(choices):
                continue
            combos = 1
            for c in choices:
                combos *= len(c)
            if combos > LEDGER_COMBOS:
                continue
            u = k - i
            others = [n for n in range(1, len(blk) - 1) if n != u]
            for vals in itertools.product(*choices):
                for signs in range(1 << len(others)):
                    s = sum(vals[n] * (1 if signs >> b & 1 else -1) for b, n in enumerate(others))
                    if u == 0:
                        x = vals[-1] - s
                    elif u == len(blk) - 1:
                        x = vals[0] + s
                    else:
                        x = vals[-1] - vals[0] - s
                    x = round(abs(x), 2)
                    if abs(x - x0) < 0.005:
                        holds = True
                    elif x >= 1 and any(one_digit_apart(f"{x:.2f}", r) for r in seen):
                        found.add(x)
    if holds or len(found) != 1:
        return None
    return as_figure(found.pop(), word["text"])


# ── RUN T23 R6 (owner S1.3): a date out of order in a sorted date column ────
#: a column is taken for sorted only on this many firm dates (two dates are
#: always in order; a count, not a value of any document)
DATE_ORDER_MIN = 4
_DATE = re.compile(r"(\d{1,4})([/.-])(\d{1,2})\2(\d{1,4})")


def _date_key(t, order):
    """(year, month, day) of a numeric date read as `order` ('md' or 'dm';
    a year written first is always y-m-d), or None."""
    m = _DATE.fullmatch(str(t).strip())
    if not m or not a_date(m.group(0)):
        return None
    a, b, c = int(m[1]), int(m[3]), int(m[4])
    y, mo, d = (a, b, c) if len(m[1]) == 4 else (c, a, b) if order == "md" else (c, b, a)
    return (y, mo, d) if 1 <= mo <= 12 and 1 <= d <= 31 else None


def _twins_of(t):
    """Every text one confusable digit from `t` (the digit printed, read as
    the digit `t` holds): `DIGIT_TWINS[printed]` holds the digit read."""
    s = str(t).strip()
    for i, ch in enumerate(s):
        if ch.isdigit():
            for d, read in DIGIT_TWINS.items():
                if ch in read:
                    yield s[:i] + d + s[i + 1:]


def by_the_order(word, words, readings=(), firm=lambda w: True):
    """The date `word` put back in the order of its column, or None.

    A date column is the numeric dates sharing the word's left or right edge
    (within 1.2 word heights) on the page. It is sorted when its firm dates
    (`firm(w)`, at least `DATE_ORDER_MIN`) never turn back. A doubtful date
    that falls outside the span of its nearest firm neighbours above and
    below is out of order; it is replaced only by the ONE date one
    confusable digit from it (or from a reading of the same shape) that
    exists and falls inside that span. A date written day/month and
    month/day both: every reading of the column that sorts it must agree.
    A date in order is never touched; nothing is taken from a neighbour."""
    t = str(word["text"]).strip()
    if not _DATE.fullmatch(t) or not a_date(t):
        return None
    h = max(1.0, word["bottom"] - word["top"])
    mid = lambda w: (w["top"] + w["bottom"]) / 2
    col = sorted([w for w in words if w is word or (
        w.get("id") != word.get("id") and _DATE.fullmatch(str(w["text"]).strip())
        and (abs(w["x0"] - word["x0"]) < 1.2 * h or abs(w["x1"] - word["x1"]) < 1.2 * h))], key=mid)
    k = next(i for i, w in enumerate(col) if w is word)
    above = [w for w in col[:k] if abs(mid(w) - mid(word)) >= 0.6 * h]
    below = [w for w in col[k + 1:] if abs(mid(w) - mid(word)) >= 0.6 * h]
    if not above or not below or not firm(above[-1]) or not firm(below[0]):
        return None
    sure = [w for w in col if w is not word and firm(w)]
    if len(sure) < DATE_ORDER_MIN:
        return None
    shape = lambda s: re.sub(r"\d", "9", s)
    seen = [t] + [str(r).strip() for r in readings if r and shape(str(r).strip()) == shape(t)]
    cands = {c for r in seen for c in _twins_of(r) if c != t}
    picks = []
    for order in ("md", "dm"):
        keys = [_date_key(w["text"], order) for w in sure]
        if None in keys:
            continue
        steps = [b > a for a, b in zip(keys, keys[1:]) if a != b]
        if len(set(steps)) > 1:
            continue                                   # not sorted read this way
        lo, hi = sorted((_date_key(above[-1]["text"], order), _date_key(below[0]["text"], order)))
        x = _date_key(t, order)
        if x is None or lo <= x <= hi:
            return None                                # in order (or no date) this way: never touched
        picks.append({c for c in cands if (_date_key(c, order) or (0,)) >= lo
                      and _date_key(c, order) is not None and _date_key(c, order) <= hi})
    if not picks or any(p != picks[0] for p in picks) or len(picks[0]) != 1:
        return None
    return picks[0].pop()
