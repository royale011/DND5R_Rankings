"""Bind the available menu to its actual chapter and assessment target.

This is a scheduling index for the existing opening condition. It grants
neither access to a preselected spell in a different environment nor a
terminal score. Further source and combat dependencies remain local.
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from strength.adventure import current_openings, local_mix
from strength.adventure import mission_registry as tasks
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

HERE = ROOT / "strength/adventure"
PUBLIC = ROOT / "docs/work-notes/chapter-menu-20261227"
BANK = ROOT / "docs/work-notes/new-targets-20261226"
SHEETS = current_openings.FAMILIES.parent
CARDS = ROOT / "docs/work-notes/tier-adventure-days/cards.json"
CONDITION = "same/0/0"
EXTRA = {
    ("hotdq", 0): 1,
    ("skt", 0): 2,
}


def location(t):
    leaf = t.source.split("#")
    require(
        len(leaf) == 2 and leaf[0] == f"adventure/adventure-{t.book}.json",
        "wrong volume",
    )
    i = re.fullmatch(r"/adventureData/0/data/(\d+)(?:/entries/.*)?", leaf[1])
    require(i and digest(read(*leaf)) == t.source_digest, "missing original pointer")
    p = int(i.group(1))
    chapter = EXTRA.get((t.book, p), p)
    return leaf[0], p, chapter


def chapter(day, items):
    path, entry, primary = location(day)
    chapters = [primary]
    if day.key in items:
        card = items[day.key]
        require(
            card["book"].lower() == day.book and day.kind == "registered", "other card"
        )
        if day.key == "4E":
            require(day.level - 9 == primary, "skipped level")
        else:
            require(card["chapter"] == primary, "unmatched original")
        plan = digest(card)
    else:
        require(day.kind == "pilot", "missing cue")
        plan = day.signature
    if day.key == "4E" and day.level in (18, 19):
        chapters.extend([2, 9, 10])
    if day.key == "4E" and day.level == 20:
        chapters.append(10)
    if day.key in ("4B", "trapdoor", "guardians"):
        chapters.extend([6, 7])
    # The cue can come from a campaign overview or dramatis personae.
    # Preserve it, but never treat it as a digest of the encounter.
    chapters = sorted(set(chapters + [entry]))
    refs = [f"/adventureData/0/data/{z}" for z in chapters]
    rows = []
    for n, p in zip(chapters, refs, strict=True):
        body = read(path, p)
        require(
            type(body) is dict and bool(body.get("entries")) and body.get("name"),
            "empty chapter",
        )
        rows.append(
            {
                "level": day.level,
                "day": day.key,
                "main": n == primary,
                "role": "anchor"
                if n == entry and n != primary
                else "main"
                if n == primary
                else "continuity",
                "pointer": path + "#" + p,
                "name": body["name"],
                "body": digest(body),
                "rankEligible": False,
            }
        )
    scripts = [day.proof, "mission_registry.py"]
    if day.kind == "registered":
        scripts += ["review_goals.mjs", "passage_targets.json"]
    proof = {k: sha((HERE / k).read_bytes()) for k in sorted(set(scripts))}
    return rows, digest([day.signature, plan, rows, proof])


def coverage(levels, families, schedule, items):
    expected = tasks.targets()
    rows = []
    chapters = []
    signed = {}
    by = defaultdict(list)
    for entry in levels:
        l = int(entry["level"])
        require(
            l not in signed
            and 1 <= l <= 20
            and local_mix.fingerprint(entry["signature"])
            and entry["rankEligible"] == "False",
            "missing level binding",
        )
        signed[l] = entry
    members = set()
    for t in families:
        l = int(t["level"])
        key = t["identity"], t["variant"], l
        require(
            key not in members
            and local_mix.fingerprint(t["digest"])
            and t["rankEligible"] == "False",
            "ambiguous growth",
        )
        by[l].append(t)
        members.add(key)
    require(set(signed) == set(by) == set(range(1, 21)), "partial careers")
    seen = set()
    for q in schedule:
        l, k = int(q["level"]), q["day"]
        require((l, k) not in seen and (l, k) in expected, "wrong day")
        seen.add((l, k))
        goal = expected[l, k]
        group = by[l]
        require(
            int(q["roleRoutes"]) == len(group) == int(signed[l]["n"]) - 1
            and int(q["families"]) == sum(int(t["families"]) for t in group)
            and q["sameOpening"]
            == digest(
                [
                    goal.signature,
                    [[t["identity"], t["variant"], t["digest"]] for t in group],
                ]
            )
            and q["rankEligible"] == "False",
            "stale or partial roster",
        )
        links, body = chapter(goal, items)
        chapters.extend(links)
        stamp = digest([CONDITION, body, q["sameOpening"], signed[l]["signature"]])
        rows.append(
            {
                "level": l,
                "day": k,
                "chapter": next(s["name"] for s in links if s["main"]),
                "anchor": goal.source_digest,
                "condition": CONDITION,
                "signature": goal.signature,
                "version": body,
                "menu": q["sameOpening"],
                "opening": stamp,
                "memberRoutes": len(group),
                "profiles": q["families"],
                "units": goal.units,
                "rankEligible": False,
            }
        )
    require(
        seen == set(expected)
        and len({t["opening"] for t in rows}) == len(rows)
        and sum(t["memberRoutes"] for t in rows) == 29479
        and sum(int(t["profiles"]) for t in rows) == 173323,
        "incomplete issue",
    )
    return rows, chapters


def tables():
    current_openings.build()
    cards = json.loads(CARDS.read_text(encoding="utf-8-sig"))["cards"]
    items = {str(row["tier"]) + row["id"]: row for row in cards}
    require(len(items) == len(cards) == 20, "original scope")
    records, chapters = coverage(
        data(current_openings.PUBLIC / "levels.csv"),
        data(current_openings.FAMILIES),
        data(SHEETS / "schedule.csv"),
        items,
    )
    return {"scope": records, "chapters": chapters}


def run(out=None):
    measured = tables()
    meta = {
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
        "index": sha((current_openings.PUBLIC / "evidence.json").read_bytes()),
        "plan": sha((BANK / "selection.csv").read_bytes()),
    }
    if out is None:
        stored = json.loads((PUBLIC / "evidence.json").read_bytes())
        links = stored.pop("tables")
        require(stored == meta, "stale assignment")
        for (name, n, h), (k, rows) in zip(links, measured.items(), strict=True):
            require(
                name == k + ".csv"
                and len(rows) == n
                and h == sha((PUBLIC / name).read_bytes())
                and data(PUBLIC / name)
                == [{i: str(t) for i, t in row.items()} for row in rows],
                "chapter or membership changed",
            )
        return measured
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external directory",
    )
    out.mkdir()
    meta["tables"] = [save(out, k, t) for k, t in measured.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["tables"])


def assignment(identity, variant, level, day):
    """Recheck this dispatch against the recorded version. No hidden
    event or target location is provided to a player-side policy."""
    require(type(level) is int and type(variant) is str, "invalid selector")
    selected = [q for q in run()["scope"] if (q["level"], q["day"]) == (level, day)]
    require(len(selected) == 1, "different task or level")
    members = [
        q
        for q in data(current_openings.FAMILIES)
        if (q["identity"], q["variant"], int(q["level"])) == (identity, variant, level)
    ]
    require(len(members) == 1, "not an admitted role route")
    return digest([selected[0]["opening"], identity, variant, members[0]["digest"]])


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
