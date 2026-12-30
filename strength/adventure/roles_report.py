"""Validate matched openings and transitions before emitting diagnostic evidence. No score writer."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as table
from . import relay_air
from . import relay_report as prior
from . import roles_chapter as tower
from . import roles_evidence as proofreader
from . import roles_exit as route
from . import roles_mine as mine
from . import roles_trials as day
from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .roles_loadout import BUILDS, SUBS, choose
from .validation import digest

HERE = Path(__file__).parent
DATA = ROOT / "docs/work-notes/relay-20261219"
REF = ("Ref", "replacement", "")
BITS = (
    "road",
    "pending",
    "originalDead",
    "stable",
    "stopped",
    "deployed",
    "returned",
    "lost",
    "yard",
    "dead",
    "dying",
    "up",
)
MEASURES = ("trail", "road", "court", "joined", "only", "both", "alone", "deadHero", "otherDead", "lost")
SPECS = HERE / "roles_sources.json"


def verify():
    prior.verify()
    pins = json.loads(SPECS.read_bytes())
    for path, value in pins["files"].items():
        require(sha((ROOT / path).read_bytes()) == value, "dependent file changed: " + path)
    pointers = pins["objects"]
    require(len({(k, p) for k, p, _ in pointers}) == len(pointers), "duplicate rule")
    for f, k, h in pointers:
        require(digest(read(f, k)) == h, "revisit " + f + k)
    return pins


def validate(r, pos):
    require(
        set(r) == set(day.FIELDS) and all(type(n) is int and n >= 0 for n in r.values()), "partial record"
    )
    a, b, c = r["road"], r["pending"], r["originalDead"]
    require((a | b | c) == 7 and not (a & b or a & c or b & c) and not a & ~7, "militia duplicated")
    require(
        not r["stable"] & ~a
        and not r["stopped"] & ~b
        and not r["deployed"] & ~a
        and not (r["lost"] | r["returned"]) & ~r["deployed"]
        and not r["lost"] & r["returned"],
        "duplicate help",
    )
    require(
        1 >= r["trail"] >= r["continued"] >= r["court"] >= r["roof"] >= r["joined"]
        and (not a or r["trail"])
        and (not b or not r["trail"]),
        "incomplete timeline",
    )
    require(
        r["legacy"] >= a.bit_count() + r["stopped"].bit_count() and r["legacy"] <= (a | b).bit_count(),
        "inflated rescue",
    )
    require(
        r["only"] + r["both"] == int(bool(a))
        and r["both"] + r["alone"] == r["joined"]
        and r["both"] == int(bool(a) and r["joined"]),
        "duplicate outcome",
    )
    require(
        r["deadHero"] == (r["dead"] >> pos) & 1
        and not r["dead"] & r["dying"]
        and not (r["dead"] | r["dying"]) & r["up"]
        and r["liveHero"] + r["deadHero"] + ((r["dying"] >> pos) & 1) == 1,
        "unknown or offsite death",
    )
    require(
        r["ownSlots"] <= r["slots"] and r["yard"] < 8 and ((r["dead"] | r["up"] | r["dying"]) < 16),
        "out of bounds",
    )
    v = Counter({k: n.bit_count() if k in BITS else n for k, n in r.items()})
    v.update(
        n=1,
        otherDead=v["dead"] - v["deadHero"],
        anyRescue=int(bool(a)),
        allRescued=int(a == 7),
        rescuedWithoutAlliance=v["road"] * (1 - r["joined"]),
        excess=v["legacy"] - v["road"],
        after=v["road"] - v["lost"],
    )
    return v


def label(k):
    return dict(zip(("identity", "role", "variant"), k, strict=True))


def aggregate(raw, keys, modes, arm, tables, check):
    totals = defaultdict(Counter)
    usage = defaultdict(Counter)
    paired = defaultdict(Counter)
    events = defaultdict(bytearray)
    executed = 0
    examples = []
    for (seed, seats, trio), n, data in day.rows(raw, arm, keys, modes):
        b, j = divmod(seed, 10000)
        executed += n * len(modes)
        if seed in check:
            require(data == check.pop(seed), "cached outcomes or events differ")
        position = seats.index(0)
        counted = {}
        for (k, tag, m), (r, actions) in data.items():
            index = k, tag, m, b
            row = validate(r, position)
            counted[k, tag, m] = row
            totals[index].update(row)
            usage[index].update(actions)
            events[index].extend(day.encode(r))
            for key in ("trail", "court", "roof", "joined", "anyRescue", "deadHero"):
                totals[index][key + "Bits"] |= row[key] << j
        for (k, tag, m), r in counted.items():
            parent = REF, tag if tag != "without" else "cover", m
            if k == REF:
                continue
            for comparison, other in (
                ("ordinary", parent),
                ("disabled", (k, "without", m)),
                ("base", ((k[0].split("/")[0], "base", ""), "cover", m)),
            ):
                if comparison != "ordinary" and (
                    arm != "compare"
                    or tag != "cover"
                    or other not in counted
                    or (comparison == "base" and k[0] not in SUBS)
                ):
                    continue
                reference = counted[other]
                cell = paired[k, m, tag, comparison, b]
                cell["n"] += 1
                for metric in MEASURES:
                    d = r[metric] - reference[metric]
                    cell[metric + "Extra"] += max(d, 0)
                    cell[metric + "Fewer"] += max(-d, 0)
                    cell[metric + "Up"] += d > 0
                    cell[metric + "Down"] += d < 0
                left = data[k, tag, m][0]["road"]
                right = data[other][0]["road"]
                cell["differentPeople"] += (left ^ right).bit_count()
                cell["sameCountChangedIDs"] += left != right and left.bit_count() == right.bit_count()
                if (
                    m == "square"
                    and comparison == "disabled"
                    and r["only"]
                    and r["road"] > reference["road"]
                    and not reference["joined"]
                ):
                    examples.append((k, seed, r["road"], reference["road"]))
        if arm == "whole":
            for m in modes:
                values = [r for (k, tag, mm), r in counted.items() if k != REF and mm == m]
                tables["openings"].append(
                    dict(
                        seed=seed,
                        seat=position,
                        team="/".join(trio),
                        mode=m,
                        **{
                            key: sum(r[key] for r in values)
                            for key in ("anyRescue", "road", "joined", "only", "both", "pending", "excess")
                        },
                    )
                )
    require(not check, "unverified sample")
    for (k, tag, m, b), r in sorted(totals.items()):
        row = dict(study=arm, **label(k), plan=tag, mode=m, batch=b)
        ref = totals[REF, tag if tag != "without" else "cover", m, b]
        require(r["n"] == ref["n"] == 286, "missing teammate")
        tables["stages"].append({**row, **r, **{s + "Net": r[s] - ref[s] for s in MEASURES}})
        tables["events"].append({**row, "bytes": bytes(events[k, tag, m, b]).hex()})
        for action, num in sorted(usage[k, tag, m, b].items()):
            tables["abilities"].append({**row, "action": action, "count": num})
    for (k, m, tag, comparison, b), counter in sorted(paired.items()):
        tables["paired"].append(
            dict(study=arm, **label(k), mode=m, plan=tag, comparison=comparison, batch=b, **counter)
        )
    return totals, usage, executed, examples


def combined(raw):
    d = defaultdict(Counter)
    for (k, tag, m, b), r in raw.items():
        d[k, tag, m].update({x: v for x, v in r.items() if not x.endswith("Bits")})
    return d


def heading(tables, tally, modes):
    pooled = combined(tally)
    for (k, tag, m), r in sorted(pooled.items()):
        ref = pooled[REF, tag, m]
        require(r["n"] == 572 and r["n"] == ref["n"], "incomplete coverage")
        tables["routes"].append(dict(**label(k), mode=m, **r, **{s + "Net": r[s] - ref[s] for s in MEASURES}))
    for m in modes:
        for name in ("joined", "anyRescue"):
            top = max((r for r in tables["openings"] if r["mode"] == m), key=lambda r: r[name])
            b, j = divmod(top["seed"], 10000)
            cohort = [k for k, t, n in pooled if k != REF and n == m]
            totals = Counter(pooled[k, "cover", m][name] for k in cohort)
            sole = sum(
                1
                for k in cohort
                if pooled[k, "cover", m][name] == 1 and (tally[k, "cover", m, b][name + "Bits"] >> j) & 1
            )
            tables["concentration"].append(
                {
                    "mode": m,
                    "result": name,
                    "routes": len(cohort),
                    "none": totals[0],
                    "once": totals[1],
                    "peak": top[name],
                    "seed": top["seed"],
                    "total": sum(n * v for n, v in totals.items()),
                    "sole": sole,
                }
            )
    return pooled


def shared(cards, cost, totals, usage, tables):
    groups = defaultdict(list)
    for key, w in sorted(cards.items()):
        k = key[:3]
        tag = tuple((day.hand_group(h, cost, choose(k[0], h)), n) for h, n in w.items())
        groups[tag].append(k)
    for ids in groups.values():
        for k in ids:
            if len(ids) > 1:
                for kk, tag, m, b in totals:
                    if kk == k:
                        require(
                            totals[kk, tag, m, b] == totals[ids[0], tag, m, b]
                            and usage[kk, tag, m, b] == usage[ids[0], tag, m, b],
                            "identical hand drifted",
                        )
            tables["coverage"].append(
                dict(
                    **label(k),
                    group=ids[0][0],
                    size=len(ids),
                    newActions=SUBS.get(k[0], BUILDS.get(k[0], "")),
                    complete="no",
                )
            )
    return len(groups)


def chapter(rows, keys, modes, tables):
    result = {}
    for k, tag, m, b, cell in rows:
        key = tuple(k), tag, m, b
        require(key not in result and cell["bits"] == (1 << 286) - 1, "duplicate or incomplete engine trial")
        r = Counter(cell)
        for name in tower.BINARY:
            r[name] = cell[name].bit_count()
        r["only"] = r["collected"] - r["rodOut"]
        r["outsideAlone"] = r["rodOut"] - r["allOut"]
        r["rodPending"] = int((cell["collected"] & cell["rescuePending"]).bit_count())
        require(
            0 <= r["rodPending"] <= r["only"]
            and 0 <= r["allOut"] <= r["rodOut"] <= r["collected"] <= r["trigger"] <= 286,
            "unearned delivery",
        )
        result[key] = r
    require(set(result) == set(product(keys, tower.PLANS, modes, day.HOLD)), "missing comparison")
    for (k, tag, m, b), r in result.items():
        ref = result[REF, tag, m, b]
        tables["engine"].append(
            dict(
                **label(k),
                plan=tag,
                mode=m,
                batch=b,
                **{
                    name: r[name]
                    for name in (
                        "n",
                        *tower.BINARY,
                        *tower.TOTALS,
                        "ownDown",
                        "everDown",
                        "only",
                        "outsideAlone",
                        "rodPending",
                    )
                },
                **{t + "Net": r[t] - ref[t] for t in ("collected", "rodOut", "allOut", "rescuePending")},
            )
        )
        for key, v in r.items():
            if key.startswith("use/"):
                tables["abilities"].append(
                    dict(study="engine", **label(k), plan=tag, mode=m, batch=b, action=key, count=v)
                )
    return result


def hearing(raw, tables):
    results = {}
    for k, tag, b, values in raw:
        key = tuple(k), tag, "none", b
        require(key not in results, "duplicate social row")
        d = dict(zip(mine.COLUMNS, map(F, values), strict=True))
        require(
            all(0 <= q <= 286 for q in d.values())
            and d["both"] + d["only"] == d["admit"]
            and d["both"] + d["independent"] == d["order"],
            "unsupported evidence",
        )
        if tag.startswith("papers"):
            require(d["order"] == 286, "lost support")
        results[key] = d
    identities = {k for k, *_ in results}
    require(
        len(identities) == 566 and set(results) == set(product(identities, mine.SCENES, ("none",), day.HOLD)),
        "incomplete conversations",
    )
    for (k, tag, _, b), r in sorted(results.items()):
        ref = results[REF, tag, "none", b]
        tables["mine"].append(
            dict(**label(k), plan=tag, batch=b, **r, **{t + "Net": r[t] - ref[t] for t in ("admit", "order")})
        )
    return results


def changes(origin, source, comparisons, fields, batches, tables):
    # Avoid rounding near zero. 'Opposite' refers to comparing two plans
    # for a single subject, not to two different baselines for one class.
    counts = Counter()
    for a, z in comparisons:
        for k, tag, m, b in sorted(source):
            if tag != a or b != batches[0] or k == REF:
                continue
            for metric in fields:

                def differences(key, z=z, m=m, metric=metric, a=a):
                    return [source[key, z, m, c][metric] - source[key, a, m, c][metric] for c in batches]

                own = differences(k)
                ref = differences(REF)
                labels = [
                    classify((x, x), (y, y)) for x, y in zip([*own, sum(own)], [*ref, sum(ref)], strict=True)
                ]
                counts[labels[-1]] += 1
                if labels[-1].startswith("opposite"):
                    tables["opposite"].append(
                        dict(
                            study=origin,
                            **label(k),
                            mode=m,
                            prior=a,
                            next=z,
                            metric=metric,
                            first=own[0],
                            refFirst=ref[0],
                            second=own[1],
                            refSecond=ref[1],
                            netChange=sum(own) - sum(ref),
                            direction=labels[-1],
                            both=int(len(set(labels)) == 1),
                        )
                    )
    tables["history"].append(
        {"scope": "roles-" + origin, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
    )


def before(current, modes):
    prior_values = {}
    with gzip.open(DATA / "ledger.csv.gz", "rt", encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            if r["mode"] in modes:
                key = ((r["identity"], r["role"], r["variant"]), "previous", r["mode"], int(r["batch"]))
                prior_values[key] = {k: int(r[k]) for k in ("trail", "continued", "court", "joined")}
    require(len(current) == len(prior_values), "missing predecessor")
    return {**prior_values, **current}


def build(inputs, health, old, whole, check, compare, chapter_dir, mine_file, flights, rescue, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(), "use new external location"
    )
    pins = verify()
    cards = day.trials.load(inputs, day.trials.SIGNATURE)
    counts = day.profile.catalogue(health, cards)
    all_keys = [k for k, _ in day.pick(cards, "whole")]
    small = [k for k, _ in day.pick(cards, "compare")]
    panels, selection = day.trials.day.fields()
    layouts, route_pick = route.maps()
    require(selection == route_pick and layouts.keys() == panels.keys(), "use the same accepted measurements")
    tables = defaultdict(list)
    with (DATA / "history.csv").open(encoding="utf-8-sig") as fp:
        tables["history"].extend(csv.DictReader(fp))

    def load(k, f):
        data = json.loads(f.read_bytes())
        require(digest(data) == pins["measurements"][k], "unapproved result " + k)
        return data

    require(digest(json.loads((old / "whole.json").read_bytes())) == relay_air.CENSUS, "legacy pass changed")
    raw = load("check", check / "sums.json")
    proof = {s[0]: d for s, n, d in day.rows(raw, "check", all_keys, panels)}
    primary = load("whole", whole / "sums.json")
    tally, usage, total, _ = aggregate(primary, all_keys, panels, "whole", tables, proof)
    heading(tables, tally, panels)
    size = shared(cards, counts, tally, usage, tables)
    paired = load("compare", compare / "sums.json")
    cases, _, matched, examples = aggregate(paired, small, panels, "compare", tables, {})
    proofreader.mercy(load("rescue", rescue / "sums.json"), paired, tables, panels, small)
    for (k, tag, m, b), r in cases.items():
        if tag == "assist":
            for goal in ("trailBits", "road", "pending", "anyRescueBits", "originalDead", "continued"):
                require(r[goal] == cases[k, "cover", m, b][goal], "future choice changed the road")
    for seed, _, data in day.rows(paired, "compare", small, panels):
        for (k, tag, m), (r, v) in data.items():
            if tag == "assist":
                cover = data[k, "cover", m][0]
                require(
                    all(
                        r[f] == cover[f]
                        for f in (
                            "road",
                            "pending",
                            "stable",
                            "stopped",
                            "originalDead",
                            "deployed",
                            "prayer",
                            "trail",
                            "continued",
                        )
                    ),
                    "paired start differed",
                )
    chambers = chapter(load("chapter", chapter_dir / "chapter.json"), small, panels, tables)
    social = hearing(load("mine", mine_file), tables)
    journey = proofreader.entries(
        load("passage", flights / "passage.json"), all_keys, panels, tables, chambers
    )
    proofreader.inventory(all_keys, usage, tables, selection["primary"])
    spot = list(
        proofreader.examples(paired, day.pick(cards, "compare"), panels, cards, counts, selection["primary"])
    )
    changes(
        "passage",
        journey,
        [
            ("shaft", "joint"),
            ("shaft", "portal"),
            ("shaft", "outside"),
            ("shaft10", "portal10"),
            ("portal", "outside"),
            ("formed", "formedPortal"),
            ("formed", "formedOutside"),
            ("formedPortal", "formedOutside"),
        ],
        ("collected", "allOut", "rodOut"),
        day.HOLD,
        tables,
    )
    changes(
        "return",
        journey,
        [
            ("shaft", "portal"),
            ("shaft", "outside"),
            ("shaft10", "portal10"),
            ("portal", "outside"),
            ("formed", "formedPortal"),
            ("formed", "formedOutside"),
            ("formedPortal", "formedOutside"),
        ],
        ("readyWithin8", "portal"),
        day.HOLD,
        tables,
    )
    changes(
        "day",
        before(tally, panels),
        [("previous", "cover")],
        ("trail", "continued", "court", "joined"),
        day.trials.FRESH,
        tables,
    )
    changes(
        "support",
        cases,
        [("cover", "assist")],
        ("court", "joined", "deadHero", "otherDead", "lost"),
        day.HOLD,
        tables,
    )
    changes(
        "engine",
        chambers,
        [
            ("print", "modern"),
            ("print", "mouth"),
            ("mouth", "modernMouth"),
            ("mouth", "id"),
            ("mouth", "mouthFirst"),
            ("mouthFirst", "deep"),
            ("mouth", "noMagic"),
            ("stop", "print"),
            ("stopModern", "modern"),
        ],
        ("collected", "rodOut", "allOut", "rescuePending"),
        day.HOLD,
        tables,
    )
    changes(
        "mine",
        social,
        [
            ("plain", "duty"),
            ("spent", "duty"),
            ("plainSpent", "plain"),
            ("duty", "papers"),
            ("papersSpent", "papers"),
        ],
        ("admit", "order"),
        day.HOLD,
        tables,
    )
    out.mkdir()
    examples_file = out / "examples.json"
    examples_file.write_text(
        json.dumps(spot, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8"
    )
    receipts = []
    for name, rows in sorted(tables.items()):
        receipts.append(
            table.save(
                out,
                name,
                rows,
                compress=name
                in {
                    "events",
                    "features",
                    "passage",
                    "stages",
                    "paired",
                    "mine",
                    "abilities",
                    "engine",
                    "opposite",
                },
            )
        )
    summary = {
        "eligible": False,
        "examples": [len(spot), sha(examples_file.read_bytes())],
        "selection": selection,
        "signatures": sha(SPECS.read_bytes()),
        "inputs": size,
        "executed": total,
        "independent": matched,
        "checked": len(raw) * len(all_keys) * len(panels),
        "routes": len(all_keys),
        "independentRoutes": len(small),
        "records": len(primary) * len(all_keys) * len(panels),
        "fields": day.FIELDS,
        "receipts": receipts,
        "programs": {
            f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("roles_*")) if f.suffix in (".py", ".mjs")
        },
    }
    (out / "audit.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return summary["executed"], len(examples)


if __name__ == "__main__":
    files = list(map(Path, sys.argv[1:]))
    print(build(files[:8], *files[8:]))
