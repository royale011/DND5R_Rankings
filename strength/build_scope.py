"""Admission is a projection of the printed careers, independent of measured scores.

Source receipts and signed matrices include older, unspecified character concepts.
Never rewrite these receipts or silently assign a subclass to make a route eligible.
"""
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
import json

from .damage.named_rules import PLANS
from .reviews.builds import manuscript_index


@dataclass(frozen=True)
class Career:
    identity: str
    variant: str
    classes: tuple[str, ...]
    missing: tuple[str, ...]

    @property
    def eligible(self):
        return len(set(self.classes)) > 1 and not self.missing

    @property
    def key(self):
        if self.variant == "default":
            return self.identity
        return json.dumps([self.identity, self.variant], ensure_ascii=False, separators=(",", ":"))


def classify(identity, variant, classes, choices):
    # All the classes in these 2024 careers select their subclass at class level 3.
    # A one- or two-level dip does not require an invented subclass.
    if len(classes) != 20 or any(not isinstance(c, str) or not c for c in classes):
        raise ValueError(("incomplete named career", identity, variant))
    missing = tuple(c for c, n in sorted(Counter(classes).items()) if n >= 3 and not choices.get(c))
    return Career(identity, variant, tuple(classes), missing)


def catalog():
    """Check the original hashes and all intermediate class counts before filtering."""
    routes = {}
    with closing(manuscript_index()) as db:
        for row in db.execute("SELECT * FROM build_level ORDER BY identity,variant,level"):
            key = row["identity"], row["variant"]
            path = routes.setdefault(key, [])
            path.append(row["added_class"])
            if row["level"] != len(path) or json.loads(row["class_levels"]) != dict(Counter(path)):
                raise ValueError(("unverified class progression", key, row["level"]))
        if {k for k,v in routes if v == "default"} != {r[0] for r in db.execute("SELECT identity FROM build")}:
            raise ValueError("missing manuscript main route")
    return {(k,v): classify(k, v, path, PLANS[k.split("：",1)[1]]["subclasses"])
            for (k,v), path in routes.items()}


def admitted(routes=None):
    if routes is None:
        routes = catalog()
    return {key: row for key,row in routes.items()
            if row.eligible and routes[row.identity, "default"].eligible}


def summary(routes):
    rows = admitted(routes)
    return dict(manuscripts=len({k for k,v in rows}), careers=len(rows), scores=4*len(rows),
                eligible=[dict(identity=k,variant=v) for k,v in sorted(rows)])
