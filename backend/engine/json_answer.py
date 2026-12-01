"""RUN T9 (stage 2.2): a model's JSON answer, read whatever wraps it.

Staging job 193: HTTP 200, finish STOP, a 3,239-character answer, then "no
usable template inferred". The ways a VALID answer used to become a non-dict
(read from `gemini_client._parse_json_robust` up to `shape_inference`'s
isinstance check):

  1. a LIST wrapper with more than one object (`[{...}, {...}]`): the first-{
     to last-} slice is not JSON, `json.loads` of the whole returns a list;
  2. a list holding ONE object - parsed as the object only by luck of the slice;
  3. text AROUND the JSON that itself holds a brace ("... {see note}"): the
     last-} slice runs past the object's end and fails;
  4. more than one fenced block, the first not the answer;
  5. a trailing comma before `}` / `]` (not JSON, but unambiguous);
  6. a WRAPPER key (`{"template": {...}}`, `{"result": {...}}`): a dict with
     none of the expected keys;
  7. a TRUNCATED answer (cut mid-object): never repaired - closing it would
     guess what was cut - reported as `truncated`.

`parse` tries the old steps first (an answer that parsed before parses to
the same object), then the new ones. `pick_object` unwraps 1, 2 and 6 for a
caller that names the keys it needs; an object with none of them is never
accepted.
"""
from __future__ import annotations

import json
import re
from typing import Any, Iterable, Optional, Tuple

_THINK = re.compile(r"<(think|thought)>[\s\S]*?</\1>", re.IGNORECASE)
_FENCE = re.compile(r"```(?:json|JSON)?\s*([\s\S]*?)```")
_TRAILING_COMMA = re.compile(r",(\s*[}\]])")


def _strip(raw: str) -> str:
    return _THINK.sub("", raw or "").strip()


def _top_level_starts(text: str):
    """Positions of `{` / `[` that open at nesting depth 0 (outside every
    other bracket; strings tracked only inside brackets, so an apostrophe in
    the prose around the JSON changes nothing)."""
    depth, in_str, esc = 0, False, False
    for i, ch in enumerate(text):
        if depth and in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"' and depth:
            in_str = True
        elif ch in "{[":
            if depth == 0:
                yield i
            depth += 1
        elif ch in "}]" and depth:
            depth -= 1


def _first_value(text: str) -> Optional[Any]:
    """The first complete top-level JSON object or array in `text` (text
    before and after it ignored; never a value nested inside a broken one)."""
    dec = json.JSONDecoder()
    for start in _top_level_starts(text):
        try:
            v, _end = dec.raw_decode(text, start)
        except json.JSONDecodeError:
            continue
        if isinstance(v, (dict, list)):
            return v
    return None


def _balanced(text: str) -> bool:
    depth, in_str, esc = 0, False, False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
    return depth <= 0 and not in_str


def parse(raw: str) -> Tuple[Optional[Any], str]:
    """(value, how) - value None when nothing parses; `how` names the step
    that worked, or why nothing did ("empty", "truncated", "not json")."""
    text = _strip(raw)
    if not text:
        return None, "empty"
    blocks = [b.strip() for b in _FENCE.findall(text)] or [text]
    # the OLD steps, in the old order (first fence; first { .. last }; whole)
    first = blocks[0]
    s, e = first.find("{"), first.rfind("}")
    if s != -1 and e > s:
        try:
            return json.loads(first[s:e + 1]), "slice"
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(first), "whole"
    except json.JSONDecodeError:
        pass
    # NEW: every fenced block, then the first complete value in each
    for b in blocks + ([text] if blocks != [text] else []):
        v = _first_value(b)
        if v is not None:
            return v, "first_value"
    # NEW: trailing commas
    for b in blocks:
        fixed = _TRAILING_COMMA.sub(r"\1", b)
        if fixed != b:
            v = _first_value(fixed)
            if v is not None:
                return v, "trailing_comma"
    if not _balanced(text):
        return None, "truncated"
    return None, "not json"


def pick_object(value: Any, keys: Iterable[str]) -> Tuple[Optional[dict], str]:
    """The object holding at least one of `keys` inside `value`: the value
    itself, the single object of a list, the first object of a list that has
    them, or the one dict under a wrapper key. (None, why) otherwise."""
    keys = set(keys)

    def has(d):
        return isinstance(d, dict) and bool(keys & set(d))
    if has(value):
        return value, "object"
    if isinstance(value, list):
        objs = [v for v in value if isinstance(v, dict)]
        for o in objs:
            if has(o):
                return o, "list wrapper"
            inner = [v for v in o.values() if has(v)]
            if len(inner) == 1:
                return inner[0], "list + wrapper key"
        return None, f"a list of {len(value)} item(s) with none of {sorted(keys)}"
    if isinstance(value, dict):
        inner = [(k, v) for k, v in value.items() if has(v)]
        if len(inner) == 1:
            return inner[0][1], f"wrapper key '{inner[0][0]}'"
        return None, f"an object with none of {sorted(keys)} (keys: {sorted(value)[:6]})"
    return None, f"a {type(value).__name__}, not an object"


def snippet(raw: str, n: int = 300) -> str:
    """The first `n` characters of an answer for a log line, with every run
    of 3+ digits masked (an answer repeats account numbers and SSNs; the
    shape of the answer is what the log needs)."""
    t = re.sub(r"\d{3,}", lambda m: "#" * len(m.group(0)), str(raw or "")[:n])
    return t.replace("\n", "\\n")
