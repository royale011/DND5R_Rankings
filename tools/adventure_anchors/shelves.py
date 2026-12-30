"""Batch identical JSON layouts, never values between distinct characters.
No pickle, mutable cache, numeric rounding or evaluation of untrusted code.
"""

import json
import struct
from collections import defaultdict

from strength.adventure.chain_catalog import require

LIMIT = 8 << 20
MAX_NODES = 3 * LIMIT // 4
MAX_WIDTH = 65536


def literals(v):
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def shape(values):
    """Represent columns of same shape. Keep field order for exact JSON reads."""
    if len(values) < 6:
        return ["J", values]
    a = values[0]
    if type(a) is dict and all(type(q) is dict for q in values):
        bins = defaultdict(list)
        seq = []
        keys = {}
        for q in values:
            tag = tuple(q)
            if tag not in keys:
                keys[tag] = len(keys)
            seq.append(keys[tag])
            bins[tag].append(q)
        if len(bins) > len(values) // 4:
            return ["J", values]
        packets = []
        for group, rows in bins.items():
            packets.append([group, [shape([q[k] for q in rows]) for k in group]])
        return ["O", seq, packets]
    if type(a) is list and all(type(q) is list for q in values):
        counts = [len(q) for q in values]
        if min(counts) == max(counts) and counts[0] <= 24:
            return ["T", len(values), [shape(list(c)) for c in zip(*values, strict=True)]]
        return ["V", counts, shape([x for row in values for x in row])]
    if type(a) is int and len(values) >= 32 and all(type(x) is int for x in values):
        lo = min(values)
        high = max(values) - lo
        if high == 0:
            return ["C", len(values), lo]
        if high < 2**32 and -(2**53) < lo < 2**53:
            width = 1 if high <= 255 else 2 if high <= 65535 else 4
            raw = struct.pack(
                "<" + str(len(values)) + {1: "B", 2: "H", 4: "I"}[width], *(x - lo for x in values)
            )
            return ["I", lo, width, raw.hex()]
    return ["J", values]


def restore(code, budget=None):
    if budget is None:
        budget = [MAX_NODES]

    def charge(n):
        require(type(n) is int and 0 <= n <= budget[0], "unbounded column")
        budget[0] -= n

    tag, *args = code
    if tag == "J":
        (rows,) = args
        require(type(rows) is list, "literal")
        charge(len(rows))
        return rows
    if tag == "C":
        n, x = args
        charge(n)
        require(type(x) is int, "constant type")
        return [x] * n
    if tag == "I":
        lo, width, b = args
        require(type(lo) is int and width in (1, 2, 4) and len(b) <= 2 * LIMIT, "integer metadata")
        raw = bytes.fromhex(b)
        charge(len(raw) // width)
        return [v + lo for (v,) in struct.iter_unpack("<" + {1: "B", 2: "H", 4: "I"}[width], raw)]
    if tag == "T":
        n, columns = args
        charge(n)
        require(len(columns) <= 24, "width")
        result = [[] for _ in range(n)]
        for col in columns:
            for dest, val in zip(result, restore(col, budget), strict=True):
                dest.append(val)
        return result
    if tag == "V":
        lengths, flat = args
        charge(len(lengths))
        v = restore(flat, budget)
        at = 0
        out = []
        for n in lengths:
            require(type(n) is int and 0 <= n <= len(v) - at, "fragment")
            out.append(v[at : at + n])
            at += n
        require(at == len(v), "unaccounted values")
        return out
    require(tag == "O", "invalid field tag")
    seq, groups = args
    charge(len(seq))
    require(all(type(k) is int and 0 <= k < len(groups) for k in seq), "unknown schema")
    slots = defaultdict(list)
    rows = [{} for _ in seq]
    for i, k in enumerate(seq):
        slots[k].append(i)
    require(len(slots) == len(groups), "unused group")
    for number, (fields, columns) in enumerate(groups):
        require(
            len(fields) == len(set(fields)) <= MAX_WIDTH and all(type(k) is str for k in fields),
            "invalid fields",
        )
        for key, col in zip(fields, columns, strict=True):
            for j, x in zip(slots[number], restore(col, budget), strict=True):
                rows[j][key] = x
    return rows


def flat(group):
    return b"\n".join(group)


def transform(group):
    raw = flat(group)
    require(0 < len(raw) <= LIMIT and all(v and b"\n" not in v for v in group), "bad frame")
    try:
        rows = [json.loads(x) for x in group]
        if any(literals(r) != x for r, x in zip(rows, group, strict=True)):
            return None  # Keep other JSON spellings verbatim.
        out = literals(shape(rows))
    except (ValueError, OverflowError, RecursionError):
        return None
    if len(out) > LIMIT:
        return None
    return out


def undo(raw):
    require(0 < len(raw) <= LIMIT, "size")
    return flat([literals(row) for row in restore(json.loads(raw))])
