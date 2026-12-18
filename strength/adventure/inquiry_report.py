"""Reproduce paired eligibility and procedure diagnostics. No task or tier weights."""

import csv
import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.storage import ROOT

from .chain_catalog import read, require
from .dynasty_contact import contacts, permits, reader, registers
from .dynasty_evidence import after_gate
from .dynasty_exit import alternatives
from .goldwarren_inquiry import Brief, decide
from .goldwarren_routes import survey, timelines
from .inquiry_cards import join, other_seats
from .inquiry_paths import routes
from .live_pilot import sha
from .margin_review import LABELS, classify
from .social_report import percent
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "inquiry_sources.json"
UNITS = {"wait", "noDropWait", "bothWait", "actions", "heldWait", "casts", "turns"}
SUPPORT = ("Ref", "Bard")
CHANGES = {
    7: (
        ("paper", "supported"),
        ("paper", "dim"),
        ("paper", "kirinaFirst"),
        ("kirinaFirst", "separateRecovery"),
        ("paper", "reach"),
        ("reach", "dash"),
        ("spentBonus", "reach"),
        ("supported", "bothSources"),
        ("supported", "noMiner"),
        ("supported", "noAttack"),
        ("supported", "hostile"),
        ("plainDoubt", "doubt"),
    ),
    13: (
        ("touch", "relay"),
        ("touch", "twoTurns"),
        ("twoTurns", "twoDim"),
        ("grateOnce", "grateThree"),
        ("kept", "lostPapers"),
        ("noScale", "kept"),
    ),
}


def sources():
    d = json.loads(PINS.read_bytes())
    require(sha((HERE / "social_sources.json").read_bytes()) == d["previous"], "social inputs changed")
    require(len({(p, r) for p, r, _ in d["rules"]}) == 93 and len(d["extensions"]) == 8, "missing source")
    for file, ptr, h in d["rules"]:
        require(digest(read(file, ptr)) == h, "source changed: " + file + ptr)
    for file, group, index, h in d["extensions"]:
        p = (ROOT / file).resolve()
        require(
            p.is_relative_to(ROOT / "5etools-homebrew")
            or p.is_relative_to(ROOT / "5etools-unearthed-arcana"),
            "wrong publication",
        )
        require(digest(json.loads(p.read_bytes())[group][index]) == h, "expansion changed: " + file)
    return d


def examples():
    rows = []
    for name, c in timelines().items():
        for with_copy in (False, True):
            b = Brief(True, False, with_copy, True, True, c.prior_description)
            res = decide(b, c.window, c.witness, c.examiner, simbon=True, refuted=None)
            r = res.receipt
            rows.append(
                {
                    "condition": name,
                    "copy": int(with_copy),
                    "deadline": c.window.deadline,
                    "leaves": c.window.leaves,
                    "ready": c.witness.ready,
                    "action": res.action,
                    "checkedBy": r.verifier,
                    "spoke": r.spoke,
                    "finished": r.finished,
                    "received": r.received,
                    "status": r.status,
                    "hearing": res.hearing,
                    "result": res.result,
                }
            )
    return rows


@lru_cache(None)
def chapter(seats, near, reach, rubble, gate):
    if gate:
        return after_gate(seats, gate)
    return survey(seats, near, reach, rubble)


def profile(players, others, level, geometry):
    sums = Counter()
    costs = {k: v["travel"] for k, v in geometry.items()}
    moves = (0, 0, 0, costs["gate"]) if level == 13 else (costs["near"], costs["reach"], costs["rubble"], 0)
    for seat, w in players.items():
        for other, v in others.items():
            result = chapter((seat, *other_seats(level), other), *moves)
            for key, p in result.items():
                require(p >= 0 and (p <= 1 or key in UNITS), "range error: " + key)
                sums[key] += w * v * p
    if level == 7:
        require(sums["supported"] > 0, "undefined conditional waiting time")
        sums["heldWait"] = sums["wait"] / sums["supported"]
    return dict(sums)


def rates(groups, geometry):
    for (key, role, var, level), players in sorted(groups.items()):
        for anchor in SUPPORT:
            allies = groups[anchor, "base" if anchor == "Bard" else "replacement", "", level]
            yield (level, anchor, role, key, var), profile(players, allies, level, geometry)


def contact_rows(groups, lists):
    for (key, role, var, level), players in sorted(groups.items()):
        if level != 13:
            continue
        readers = {reader(key, role, var, level, s, lists) for s in players}
        require(len(readers) == 1, "split hand before comparing readers")
        (person,) = readers
        known = sum((w for s, w in players.items() if s.sending), F(0))
        require(person.cast is not None or not known, "resolve observed Sending: " + key)
        strict = reader(key, role, var, level, next(iter(players)), lists, strict_multiclass=True)
        for anchor in SUPPORT:
            trial = contacts(person, anchor)
            yield dict(
                identity=key,
                role=role,
                variant=var,
                anchor=anchor,
                basis=person.basis,
                active=percent(known),
                personal="" if person.cast is None else percent(person.cast),
                stricter="" if strict.cast is None else percent(strict.cast),
                **{k: percent(v) for k, v in trial.items()},
            )


def escape_rows(groups):
    for (key, role, var, level), players in sorted(groups.items()):
        if level != 13 or role == "replacement":
            continue
        trial = Counter()
        for seat, w in players.items():
            for name, p in alternatives(seat).items():
                trial[name] += w * p
        yield {"identity": key, "role": role, "variant": var, **{k: value(k, p) for k, p in trial.items()}}


def value(n, x):
    return percent(x / 100) if n in UNITS else percent(x)


def compare(tables, selection):
    out = {"mine": [], "palace": [], "differences": [], "directions": [], "opposite": []}
    primary = selection["primary"]
    samples = tables[primary]
    counters = Counter()
    for seat, row in samples.items():
        level, anchor, role, key, var = seat
        subject = {"anchor": anchor, "role": role, "identity": key, "variant": var}
        replacement = (level, anchor, "replacement", "Ref", "")
        ref = samples[replacement]
        entries = subject.copy()
        for k, v in row.items():
            entries[k] = value(k, v)
            entries[k + "Net"] = value(k, v - ref[k])
            if selection["quarantined"]:
                continue
            left, right = tables["square"], tables["alternating"]
            other = right[seat][k]
            control = right[replacement][k]
            if left[seat][k] != other or left[replacement][k] != control:
                out["differences"].append(
                    dict(
                        level=level,
                        **subject,
                        metric=k,
                        square=value(k, v),
                        alternating=value(k, other),
                        squareRef=value(k, ref[k]),
                        alternatingRef=value(k, control),
                    )
                )
        out["mine" if level == 7 else "palace"].append(entries)
        if role == "replacement":
            continue
        for old, new in CHANGES[level]:
            own = row[new] - row[old]
            base = ref[new] - ref[old]
            sign = classify((own, own), (base, base))
            counters[level, anchor, old, new, sign] += 1
            if sign.startswith("opposite"):
                out["opposite"].append(
                    dict(
                        level=level,
                        **subject,
                        start=old,
                        end=new,
                        party=percent(own),
                        reference=percent(base),
                        net=percent(own - base),
                    )
                )
    for lv, a, f, t in sorted({k[:4] for k in counters}):
        out["directions"].append(
            dict(level=lv, anchor=a, start=f, end=t, **{k: counters[lv, a, f, t, k] for k in LABELS})
        )
    return out


def history(directions):
    prior = ROOT / "docs/work-notes/social-20261218/history.csv"
    with prior.open(encoding="utf8") as handle:
        summary = list(csv.DictReader(handle))
    require(
        len(summary) == 8 and not any(r["scope"].startswith("inquiry-") for r in summary),
        "unknown prior coverage",
    )
    for level in (7, 13):
        for anchor in SUPPORT:
            subset = [r for r in directions if (r["level"], r["anchor"]) == (level, anchor)]
            nums = {k: sum(r[k] for r in subset) for k in LABELS}
            summary.append({"scope": f"inquiry-{level}-{anchor}", "n": sum(nums.values()), **nums})
    return summary


def write_tables(tables, out):
    records = {}
    for name, rows in tables.items():
        if not rows:
            continue
        f = out / (name + ".csv")
        with f.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        records[f.name] = [len(rows), sha(f.read_bytes())]
    return records


def report(root, body, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "use empty external directory")
    pins = sources()
    spells = registers(root)
    require(digest(spells) == pins["access"], "recheck spell membership")
    groups = join(root, body, pins["bodies"])
    paths, pick = routes()
    tables = {mode: dict(rates(groups, g)) for mode, g in paths.items() if mode not in pick["quarantined"]}
    results = compare(tables, pick)
    results.update(
        timelines=examples(),
        history=history(results["directions"]),
        exit=list(escape_rows(groups)),
        contact=list(contact_rows(groups, permits(spells))),
    )
    out.mkdir()
    files = write_tables(results, out)
    code = (
        "inquiry_report.py",
        "inquiry_cards.py",
        "inquiry_paths.py",
        "inquiry_paths.mjs",
        "goldwarren_inquiry.py",
        "goldwarren_floor.py",
        "goldwarren_routes.py",
        "dynasty_evidence.py",
        "dynasty_contact.py",
        "dynasty_exit.py",
        "social_roster.py",
        "social_actions.py",
        "social_evidence.py",
        "grid_geometry.mjs",
        "grid_policy.py",
        "field_challenges.py",
        "margin_review.py",
    )
    audit = {
        "hands": len(groups),
        "geometry": paths,
        "selection": pick,
        "inputs": sha(PINS.read_bytes()),
        "files": files,
        "code": {name: sha((HERE / name).read_bytes()) for name in code},
    }
    (out / "audit.json").write_text(json.dumps(audit, sort_keys=True, indent=2) + "\n", encoding="utf8")
    return files


if __name__ == "__main__":
    print(report(*map(Path, sys.argv[1:])))
