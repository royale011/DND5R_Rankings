"""Read-only, fixed-width numerical index. The authoritative SQLite tables are retained."""

from __future__ import annotations

import hashlib
import mmap
import os
import sqlite3
import struct
import tempfile
from contextlib import contextmanager
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.storage import checksum

FACES = 129
WIDTH = FACES * 8
NAMES = ("level_basis", "tier_basis")
MAGIC = b"D5VEC01\0"
HEADER = struct.Struct("<8sIIII32s")
ID = struct.Struct("<I")
META = struct.Struct("<BB")
DOUBLE = struct.Struct(f"<{FACES}d")


def slot(subject, level, area, team):
    if not (
        type(subject) is int
        and subject >= 1
        and type(level) is int
        and 1 <= level <= 20
        and type(area) is int
        and 0 <= area < 2
        and type(team) is int
        and 0 <= team < 2
    ):
        raise KeyError((subject, level, area, team))
    return ((subject - 1) * 20 + level - 1) * 4 + area * 2 + team


@contextmanager
def connection(db, fast=False):
    conn = sqlite3.connect(
        Path(db).resolve().as_uri() + "?mode=ro&immutable=1", uri=True
    )
    try:
        if fast:
            conn.execute("pragma mmap_size=268435456")
            conn.execute("pragma cache_size=-98304")
        yield conn
    finally:
        conn.close()


def all_rows(db):
    return db.execute(
        "SELECT subject, level, environment, team, layout, values_f64le FROM level_basis ORDER BY subject, level, environment, team"
    )


def build(db, folder, *, share):
    # Construct a new side file. Never write to the source database.
    f = Path(db).resolve()
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    source = checksum(f)
    with connection(f) as con:
        require(
            dict(con.execute("SELECT layout,count(*) FROM coordinate GROUP BY layout"))
            == {i: FACES for i in range(1, 5)},
            "changed layout",
        )
        upper, count = con.execute(
            "SELECT max(subject),count(*) FROM level_basis"
        ).fetchone()
        require(
            0 < upper <= 1_000_000 and 0 < count <= 80 * upper,
            "outside supported density",
        )
        index = bytearray(upper * 80 * ID.size)
        known = {}
        storage = bytearray()
        prior = -1
        unique = 0
        added = 0
        for sid, l, e, t, layout, raw in all_rows(con):
            i = slot(sid, l, e, t)
            require(
                prior < i and 1 <= layout <= 4 and len(raw) == WIDTH,
                "coordinate schema",
            )
            prior = i
            here = known.get(raw, 0)
            if not here:
                unique += 1
                here = unique
                require(here < 2**29, "wide addressing required")
                if share:
                    known[raw] = here
                storage.extend(raw)
            ID.pack_into(index, i * 4, (here << 3) | layout)
            added += 1
        require(added == count, "partial ledger")
    head = HEADER.pack(MAGIC, upper, count, unique, FACES, bytes.fromhex(source))
    require(checksum(f) == source, "inputs must be immutable")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=target, prefix=".new-", delete=False
        ) as out:
            tmp = Path(out.name)
            for part in (head, index, storage):
                out.write(part)
            out.flush()
            os.fsync(out.fileno())
        stamp = checksum(tmp)
        path = target / (stamp + ".vec")
        if path.exists():
            require(checksum(path) == stamp, "conflicting file")
        else:
            os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return path, {
        "source": source,
        "rows": count,
        "capacity": upper * 80,
        "stored": unique,
        "share": share,
        "sha256": stamp,
        "bytes": path.stat().st_size,
    }


class Reader:
    def __init__(self, path, source, digest):
        try:
            with Path(path).open("rb") as f:
                m = self.buf = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
            require(hashlib.sha256(m).hexdigest() == digest, "changed body")
            magic, self.upper, self.count, self.unique, fields, parent = (
                HEADER.unpack_from(m)
            )
            self.start = HEADER.size + self.upper * 80 * 4
            require(
                magic == MAGIC
                and fields == FACES
                and parent.hex() == source
                and 0 < self.unique <= self.count <= self.upper * 80
                and len(m) == self.start + self.unique * WIDTH,
                "stale source, unknown shape or truncated data",
            )
        except BaseException:
            self.close()
            raise

    def close(self):
        if hasattr(self, "buf"):
            self.buf.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def address(self, s, l, e, t):
        i = slot(s, l, e, t)
        if s > self.upper:
            raise KeyError((s, l, e, t))
        token = ID.unpack_from(self.buf, HEADER.size + 4 * i)[0]
        if not token:
            raise KeyError((s, l, e, t))
        layout = token & 7
        chunk = token >> 3
        require(1 <= layout <= 4 and 1 <= chunk <= self.unique, "unsupported cell")
        return layout, self.start + (chunk - 1) * WIDTH

    def blob(self, *key):
        layout, start = self.address(*key)
        return layout, self.buf[start : start + WIDTH]

    def values(self, *key):
        layout, start = self.address(*key)
        return layout, DOUBLE.unpack_from(self.buf, start)


def verified(path, meta, db):
    require(meta["source"] == checksum(db), "changed release")
    with Reader(path, meta["source"], meta["sha256"]) as r, connection(db) as conn:
        count = 0
        used = set()
        for sid, l, e, t, layout, raw in all_rows(conn):
            key = sid, l, e, t
            require(
                r.blob(*key) == (layout, raw)
                and r.values(*key) == (layout, DOUBLE.unpack(raw)),
                "different vector",
            )
            count += 1
            used.add(slot(*key))
        require(count == r.count == len(used), "partial index")
        for i in range(r.upper * 80):
            require(
                (i in used) == bool(ID.unpack_from(r.buf, HEADER.size + i * 4)[0]),
                "phantom slot",
            )
    return count
