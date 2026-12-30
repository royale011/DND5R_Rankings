"""Audit the saved full roster, including opportunities that never reached a party member."""

import csv
import gzip
import json
from collections import Counter, defaultdict
from itertools import product

from . import interpret_bank as bank
from . import interpret_cards as cards
from . import interpret_options as tools
from . import interpret_results as results
from .chain_catalog import require
from .grid_policy import MODES, consistent
from .live_pilot import sha
from .timely_review import REF, identity
from .validation import digest

SEATS = (
    "safe",
    "dead",
    "patrol",
    "patrolDead",
    "trip",
    "actor",
    "present",
    "slots",
    "cast",
    "scroll",
    "station",
    "joined",
    "laterSlot",
    "laterScroll",
    "roadClear",
)
BATCHES = (762713, 762721)
PAIRS = (
    ("ordinary", "language"),
    ("ordinary", "tool"),
    ("ordinary", "urgent"),
    ("tool", "urgent"),
    ("language", "tool"),
)
REVIEW = (
    "activation",
    "spellPayments",
    "slotRanks",
    "directTalk",
    "personalPass",
    "othersCovered",
    "unusedSetup",
)


def csvrows(path):
    with path.open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))


def catalogue(root, folder, keys, tables):
    data = json.loads((folder / "sums.json").read_bytes())
    cards.match(root, data)
    counts = defaultdict(Counter)
    for n, v, _, lang, pools in data:
        c = counts[n, v]
        c["cards"] += 1
        c["languageKeys"] += bool(lang)
        for pool, spells in zip(cards.POOLS, pools, strict=True):
            c.update(pool + "/" + s for s in spells)
    require(len(counts) == len(keys) == 548 and keys[0] == REF, "invalid roster")
    cols = sorted({col for c in counts.values() for col in c})
    for k in keys:
        c = counts[k[0], k[2]]
        require(c["cards"], "missing inventory")
        tables["availability"].append({**identity(k), **{col: c[col] for col in cols}})
    return digest(data)


def member_data(folder, s, h):
    record = json.loads(gzip.decompress((folder / f"{s}.json.gz").read_bytes()))
    require(record[0] == s and digest(record) == h, "unregistered result")
    return record


def activations(row, name, style, hero, m):
    power = getattr(tools.role(name, style), "power", "none")
    _, note, events, _, queue = row
    use = note.get("activation")
    counts = Counter()
    speaker = hero if power in ("mind", "language", "polyglot") else None
    if use:
        t, owner, ability, speaker, at, pt, centaur, slots, end, paid, hours = use
        require(
            power == ability
            and owner == hero
            and style in ("tool", "urgent")
            and not any(t == a and owner == b for a, _, b, *_ in events)
            and note.get("call")
            and (t, queue.index(owner)) >= (note["call"][0], queue.index(note["call"][1]))
            and (
                "operator" not in note
                or (t, queue.index(owner)) < (note["round"], queue.index(note["operator"]))
            ),
            "invalid setup action",
        )
        require(
            ability in ("tongues", "speech", "whispers"),
            "free connection charged",
        )
        if power == "tongues":
            require(3 <= paid <= len(slots) and slots[paid - 1] > 0 and speaker in range(4), "unpaid spell")
            slots = slots.copy()
            slots[paid - 1] -= 1
            consistent(results.audit.board.range_ok(m, at, pt, 1, 5), "touch")
        else:
            require(not paid and speaker == hero and at == pt, "unearned speaker")
        consistent(results.audit.board.range_ok(m, at, centaur, 2, 60), "activation")
        require(end == slots and (1 <= hours <= 10 if power == "whispers" else not hours), "wrong resource")
        counts.update(
            activation=1, spellPayments=int(paid > 0), slotRanks=paid, othersCovered=int(speaker != hero)
        )
    for t, idx, i, kind, _, listeners, data in events:
        if kind == "request" and listeners[0][0] == 6:
            require(
                i == speaker and (not use or (t, idx) > (use[0], queue.index(hero))), "unearned translation"
            )
            counts.update(directTalk=1, personalPass=int(i == hero and data[-1]))
    counts["unusedSetup"] = int(bool(use) and not counts["directTalk"])
    return counts, speaker


def powers(folder, bankdir, keys, tables):
    check = {m: {} for m in MODES}
    totals = defaultdict(Counter)
    book = dict(json.loads((folder / "sums.json").read_bytes()))
    selected = {j: k[0] for j, k in enumerate(keys) if k[0] in tools.CLASSES}
    require(len(selected) == len(tools.CLASSES) == 13 and len(book) == 572, "changed roles")
    for s, seats, _ in sorted(bank.trial.cases("whole")):
        hero = seats.index(0)
        _, new = member_data(folder, s, book[s])
        interventions = {(idx, m): x for idx, m, x in new}
        require(len(interventions) == len(new), "duplicate policy")
        base = json.loads(gzip.decompress((bankdir / f"{s}.json.gz").read_bytes()))
        require([s, hero] == base[:2], "wrong input")
        records = list(bank.expand(base[2]))
        for j, name in selected.items():
            for pos, m in enumerate(sorted(MODES)):
                raw = interventions.pop((j, m), None)
                orig, changed = records[j * 2 + pos]
                before = changed or orig
                require(bool(raw) == ("call" in before[1]), "discarded opening")
                if raw:
                    require(
                        tuple(raw) == tools.ENVIRONMENTS
                        and raw["either"][0] == before
                        and all(len(rows) == len(tools.STYLES) for rows in raw.values()),
                        "lost baseline",
                    )
                for env in tools.ENVIRONMENTS:
                    seen = {}
                    for ix, style in enumerate(tools.STYLES):
                        row = raw[env][ix] if raw else before
                        if type(row) == int:
                            require(row in seen, "missing origin")
                            row = seen[row]
                        seen[ix] = row
                        require(row[3:] == before[3:], "changed opening")
                        counts, speaker = activations(row, name, style, hero, m)
                        r, fault = results.audit.checked(m, row, env, hero, speaker=speaker)
                        check[m][s, name, env, style] = fault
                        r.update(counts)
                        results.add(totals, name, env + "-" + style, m, s // 10000, r)
        require(not interventions, "unknown interventions")
    pairs = [(env + "-" + x, env + "-" + y) for env in tools.ENVIRONMENTS for x, y in PAIRS]
    pairs.extend(("common-" + k, "either-" + k) for k in tools.STYLES)
    results.publish(tables, "tools", totals, BATCHES, pairs)
    for r in tables["tools"]:
        for col in REVIEW:
            r[col] = sum(totals[r["identity"], r["arm"], r["mode"], b][col] for b in BATCHES)
    return {"source": digest(sorted(book.items())), "primary": results.ruling(check)}


def classify(keys, signatures, tables):
    old = {(r["identity"], r["role"], r["variant"]): r for r in csvrows(results.old.PUBLIC / "shared.csv")}
    inputs = {
        (r["identity"], r["role"], r["variant"]): r
        for r in csvrows(results.old.PUBLIC.parent / "secure-20261219/coverage.csv")
    }
    require(len(old) == 188 and len(inputs) == 548, "prior overlap")
    out = Counter()
    by_stage = {}
    for label in ("ordinary", "mind"):
        data = {k: sha(signatures[label, k]) for k in keys}
        by_stage[label] = data
        groups = defaultdict(Counter)
        for k in keys:
            if k in old:
                groups[old[k]["series"]][data[k]] += 1
        out[label + "Split"] = sum(len(g) > 1 for g in groups.values())
        out[label + "Distinct"] = sum(v == 1 for g in groups.values() for v in g.values())
        out[label + "Patterns"] = len(set(data.values()))
    for k in keys:
        n = k
        if n not in old:
            continue
        x = old[n]
        entry = {
            **identity(k),
            "prior": x["series"],
            "priorN": x["count"],
            "inputGroup": inputs[n]["group"],
            "inputN": inputs[n]["size"],
            "clause": inputs[n]["clause"],
        }
        for label, data in by_stage.items():
            entry[label] = data[k]
            entry[label + "Matches"] = sum(
                j in old and old[j]["series"] == x["series"] and data[j] == data[k] for j in keys
            )
        tables["overlap"].append(entry)
    return dict(out)


def survey(folder, keys, tables):
    check = {m: {} for m in MODES}
    totals = defaultdict(Counter)
    signatures = defaultdict(bytearray)
    book = dict(json.loads((folder / "sums.json").read_bytes()))
    require(len(book) == 572 and len(keys) == 548, "missing openings")
    indexes = [bank.fight.FIELDS.index(k) for k in SEATS]
    calculated = rerun = 0
    for s, seats, _ in sorted(bank.trial.cases("whole")):
        _, hero, raw = member_data(folder, s, book[s])
        require(hero == seats.index(0) and len(raw) == 1096, "wrong subject")
        faults = {m: [] for m in MODES}
        previous = {}
        reps = 0
        for j, ((k, m), item) in enumerate(zip(product(keys, sorted(MODES)), raw, strict=True)):
            if type(item) == int:
                require(item in previous and not (j - item) % 2, "unpaired reuse")
                pairs = previous[item]
            else:
                first, second = item
                reps += int(second is not None)
                pairs = previous[j] = []
                for row in item:
                    if row is None:
                        pairs.append(pairs[0])
                        continue
                    require(row[3:] == first[3:], "changed opening")
                    obs, fault = results.audit.checked(m, row, bank.ARM, hero)
                    if fault:
                        faults[m].append(fault)
                    pairs.append((obs, bytes(row[0][r] for r in indexes)))
            for label, (obs, record) in zip(("ordinary", "mind"), pairs, strict=True):
                results.add(totals, k, label, m, s // 10000, obs)
                signatures[label, k].extend(record)
        for m in MODES:
            check[m][s] = next(iter(faults[m]), None)
        calculated += len(previous)
        rerun += reps
        tables["registry"].append(
            {
                "seed": s,
                "calculated": len(previous),
                "extra": reps,
                "strict": int(s in bank.trial.base.SAMPLE),
                "sha256": book[s],
            }
        )
    require(sum(x["strict"] for x in tables["registry"]) == 6, "lost audit cases")
    results.publish(tables, "roster", totals, BATCHES, [("ordinary", "mind")], ref=REF)
    return {
        "primary": results.ruling(check),
        "source": digest(sorted(book.items())),
        "initial": calculated,
        "affected": rerun,
        "fields": SEATS,
        "groups": classify(keys, signatures, tables),
    }
