"""Resolve the project's published checklist to actual class and feature records."""
from dataclasses import dataclass
from functools import lru_cache

from ..model import CLASSES, ROOT, read
from tools.rebuild_official_review_checklist import SOURCE_CATEGORY_OVERRIDES


@dataclass
class Spec:
    cls: str
    name: str
    source: str
    short: str
    cn: str
    features: tuple
    record: dict
    file_class: str

    @property
    def key(self):
        return f"{self.cls}/{self.name}/{self.source}"

    @property
    def display(self):
        return self.cn + ("（EGW）" if self.source == "EGW" and not self.cn.endswith("（EGW）") else "")

    @property
    def source_file(self):
        if self.source=="DnDBeyondDrops":
            from dpr.published_sources import DROPS_PATH
            return DROPS_PATH.relative_to(ROOT).as_posix()
        return f"5etools-src/data/class/class-{self.file_class}.json"


HEROES = {"Oath of the Ebon Blade": "deathknight", "Demon Hunter": "demonhunter"}
# The checklist keeps this row as a publication-history pointer.
SUPERSEDED = {
    "Wizard/Bladesinging/TCE": "Wizard/Bladesinger/FRHoF",
    "Fighter/Purple Dragon Knight (Banneret)/SCAG": "Fighter/Banneret/FRHoF",
    "Warlock/The Celestial/XGE": "Warlock/Celestial Patron/XPHB",
}


def resolved(row, records):
    """Restore inherited text from a 5etools compatibility record."""
    parent = row.get("_copy")
    if not parent:
        return row
    keys = ("name", "source", "className", "classSource", "subclassSource", "subclassShortName", "level")
    matches = [r for r in records if all(r.get(k) == parent[k] for k in keys if k in parent)]
    if len(matches) != 1:
        raise ValueError(("ambiguous source", parent, len(matches)))
    result = dict(resolved(matches[0], records))
    result.update({k: v for k, v in row.items() if k != "_copy"})
    return result


@lru_cache(None)
def catalog(include_superseded=False):
    out = {}
    from strength.damage.rebuild_inputs import seed
    lines=[f"| - [x] | | {row.name_en} | {row.name_cn} | {row.source} | |" for row in seed()]
    if include_superseded:
        # Two old feature registries are still used as compatibility lookup
        # tables. Their records cannot enter the current calculation roster.
        lines.extend(("| - [x] | | Fighter - Purple Dragon Knight (Banneret) | 战士 - 紫龙骑士 | SCAG | |",
                      "| - [x] | | Warlock - The Celestial | 魔契师 - 天界 | XGE | |"))
    for line in lines:
        col = [c.strip() for c in line.split("|")]
        if len(col) < 8 or not col[1].startswith("- [") or " - " not in col[3]:
            continue
        cls, name = col[3].split(" - ", 1)
        src = col[5]
        if not include_superseded and f"{cls}/{name}/{src}" in SUPERSEDED:
            continue
        if cls not in CLASSES or SOURCE_CATEGORY_OVERRIDES.get(src) != "official":
            continue
        file_class = HEROES.get(name, cls.lower())
        if src=="DnDBeyondDrops":
            from dpr.published_sources import drops
            data=drops()
        else:
            data = read(f"class/class-{file_class}.json")
        rows = [r for r in data["subclass"] if r["name"] == name and r["source"] == src]
        if not rows:
            raise ValueError((cls, name, src))
        row = max(rows, key=lambda r: (r["classSource"] in ("XPHB", "EFA"), not r.get("_copy")))
        owner = row["classSource"]
        row = resolved(row, data["subclass"])
        short = row["shortName"]
        features = {}
        for f in sorted(data["subclassFeature"], key=lambda f: f["classSource"] == owner):
            if f["subclassSource"] != src or f["subclassShortName"] != short:
                continue
            full = resolved(f, data["subclassFeature"])
            features[full["name"], max(3, full["level"])] = full
        if not features:
            raise ValueError(("missing feature text", cls, name, src))
        spec = Spec(cls, name, src, short, col[4].split(" - ", 1)[1],
                    tuple(sorted(((level, f) for (_, level), f in features.items()),
                                 key=lambda pair: pair[0])), row, file_class)
        if spec.key in out:
            raise ValueError(("duplicate", spec.key))
        out[spec.key] = spec
    if missing := set(SUPERSEDED.values()) - out.keys():
        raise ValueError(("missing current edition", missing))
    return tuple(out.values())
