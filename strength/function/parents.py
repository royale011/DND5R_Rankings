"""Prove which source-qualified parent can stand in a subclass-only comparison."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import sqlite3

from .core import LINKED, rows, PUB


@dataclass(frozen=True)
class Pair:
    parent: str
    cohort: int
    first_feature: int
    basis: str


@lru_cache(1)
def prior_pairs():
    return {r["受评身份与真实书架"]: r["使用同书目的本职对照"] for r in rows(PUB/"matched-books.csv")}


def permissions(db, key, variant):
    # Official publications are available to both decks. A printed named
    # class-exclusive grant is still a subclass feature, not a whole book.
    common={r[0] for r in db.execute("SELECT source FROM publication WHERE native=1")}
    extras={r[0] for r in db.execute(
        "SELECT source FROM shelf WHERE identity=? AND variant=? AND permission IN ('full','official_pool')", (key,variant))}
    return common|extras


def pair(store, key, lv, co):
    name=key.removesuffix(LINKED)
    if name.startswith("base:") or "/" not in name:
        raise LookupError(("there is no subclass choice on this base character",key))
    try:
        found=store.meta.execute("SELECT parent FROM inheritance WHERE child=? AND kind='same_book'",(key,)).fetchone()
    except sqlite3.OperationalError:
        found=None
    recorded=found[0] if found else prior_pairs().get(key)
    resource_path=store.root/"resource-index.sqlite3"
    if not resource_path.is_file():raise LookupError(("the source-qualified growth and shelf index is missing",key))
    variant="related" if name!=key else "same"
    with sqlite3.connect(resource_path.resolve().as_uri()+"?mode=ro",uri=True) as db:
        gate=db.execute("""SELECT min(f.level) FROM feature_gate f JOIN resource r ON r.id=f.resource_id
            WHERE f.identity=? AND r.kind='subclassFeature'""",(name,)).fetchone()[0]
        if gate is None:raise LookupError(("no signed subclass feature threshold",key))
        if recorded:
            pc=2 if recorded.startswith("base:@shelf/") else 1
            return Pair(recorded,pc,gate,"paired published shelf and ordinary/paid comparison")
        person=store.names[key];parent=person["class_name"]
        if not person["official"] or not db.execute("SELECT 1 FROM career WHERE identity=?",(name,)).fetchone():
            raise LookupError(("no separately verified same-book parent",key))
        if permissions(db,name,variant)!=permissions(db,parent,"same"):
            raise LookupError(("requires a distinct book-matched parent",key,parent))
        return Pair(parent,co,gate,"identical permitted general publications in the same physical cohort")
