"""Staff observations at V13. Raw clocks and original-party campaign outcomes stay separate."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import bayvisit_report as old
from . import artwing_batch as batch
from . import artwing_check as audit
from . import artwing_detour as detour
from . import artwing_retest as post
from . import artwing_roles_trial as roles
from . import artwing_support as help_rules
from . import artwing_tie as tie
from . import grid_policy
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

SOURCES = {
    "speaker-grasp-service-mundane": [
        "83b17c1e20a47e10e541bb89b116f76c98dd7c345be0d202a8e9d743b12cb721",
        192,
    ],
    "speaker-none-service-mundane": [
        "91dbbffa0f0c635a0b22c2e529d00ffbc995d7f2827fd81db5f9972f3daa1ed3",
        192,
    ],
    "after-grasp-service-mundane": [
        "306024cddc6fe6563c0f782028cdb52b7715b7e12d70128146932352a37074e5",
        640,
    ],
    "after-grasp-service-wand": [
        "9d117daf3aab49ff004b12c18d7148525e3bcd7651ae9fdaf119e18896220c21",
        128,
    ],
    "replies-grasp-service-mundane": [
        "306024cddc6fe6563c0f782028cdb52b7715b7e12d70128146932352a37074e5",
        232,
    ],
    "replies-grasp-service-wand": [
        "9d117daf3aab49ff004b12c18d7148525e3bcd7651ae9fdaf119e18896220c21",
        40,
    ],
    "replies-none-service-mundane": [
        "4123b32b8705055b36078bbdaaf9805117e4cf19862a5d8ff1d8f7d5c37569ff",
        32,
    ],
    "visitor-grasp-service-mundane": [
        "59f102601a76643659ba9d693d1ec6e7d2ca3105f0deb97291857e0cc0b0dc2f",
        1728,
    ],
    "visitor-grasp-service-wand": [
        "ce2fd318f4357092443804d079fe885a46e9877dbea234e330a35249aed3694d",
        288,
    ],
    "visitor-none-service-mundane": [
        "86c42ed0a3c9669d7eb0c1621a9c78e1bb76dd5a2c7f9d88f1cb5a0ab180ce88",
        1728,
    ],
    "visitor-none-service-wand": [
        "e92d2f81d154021480d5bb6c1c7c90534a86a676ec1781b55d496aebe04f1335",
        288,
    ],
}
PUBLIC = ROOT / "docs/work-notes/gallery-20261225"
TAPE = "meetings.jsonl.xz"
HERE = Path(__file__).parent


def program(root, tag):
    label = "bay-" + tag.split("-", 1)[1]
    build = (
        batch.ed.build
        if tag.startswith("visitor-")
        else roles.build
        if tag.startswith("speaker-")
        else help_rules.build
    )
    code = build(root, label)
    require(code.name == SOURCES[tag][0], "different build " + tag)
    return code, batch.ed.driver(label)


def run(root, n, launch=True):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "temporary path")
    batch.parent.prior.full.gem.earlier.prepare(root, n)
    if not launch:
        for name in SOURCES:
            program(root, name)
        return
    batch.run(root, n)
    roles.run(root, n)

    def lookup(label, q, extra=False):
        tag = post.help_tag(label) if extra else batch.tag(label)
        return json.loads((root / tag / (digest(q) + ".json")).read_bytes())

    openings = list(batch.cases())
    for group in ("replies", "after"):
        items = defaultdict(dict)
        if group == "replies":
            for _, _, _, _, label, _, packet in help_rules.cases(openings, lookup):
                items[post.help_tag(label)][digest(packet)] = packet
        else:
            for _, _, _, _, _, label, packet, *_ in post.cases(openings, lookup):
                items[post.rerun_tag(label)][digest(packet)] = packet
        for name, rows in items.items():
            code, driver = program(root, name)
            batch.museum_credit.execute(
                root, n, code, name, driver, list(rows.values())
            )


def metadata():
    files = [
        Path(m.__file__)
        for m in [
            batch,
            batch.ed,
            audit,
            detour,
            post,
            help_rules,
            roles,
            tie,
            tie.kit,
            tie.night_rope,
            detour.lane,
            detour.room,
            detour.night_watch,
        ]
    ]
    files.extend(
        [Path(__file__), HERE / "artwing_guest.js.inc", HERE / "artwing_visit.js.inc"]
    )
    return {
        "schema": "museum-guest-v1",
        "rankEligible": False,
        "materials": digest(batch.ed.facts()),
        "programs": SOURCES,
        "parent": sha((old.PUBLIC / "evidence.json").read_bytes()),
        "scripts": {x.name: sha(x.read_bytes()) for x in files},
    }


def prior_stops():
    history = {}
    tape = old.PUBLIC / old.TAPE
    require(
        sha(tape.read_bytes())
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["tape"],
        "unverified earlier episode",
    )
    with lzma.open(tape) as stream:
        for line in stream:
            tag, key, v = json.loads(line)
            if v["route"]["why"] in ("contact", "blocked"):
                require((tag, key) not in history, "duplicate opening")
                history[tag, key] = v
    require(len(history) == 2240, "wrong exposure")
    return history


def facts(v, tag, key, case, arm, oldkey):
    seed, n, mode, plan = key
    x = v["storage"]
    speaker = audit.events(v, "appeal")
    offer = speaker[0] if speaker else {}
    s = x["response"]
    r = v["route"]["why"]
    return {
        "mode": mode,
        "case": case,
        "arm": arm,
        "plan": plan,
        "seed": seed,
        "repeat": n,
        "set": tag,
        "old": oldkey,
        "stamp": digest(v["q"]),
        "first": x["contact"]["at"] if x["contact"] else None,
        "speaker": offer.get("actor"),
        "mod": offer.get("basis", {}).get("modifier"),
        "roll": offer.get("face"),
        "bonus": offer.get("extra", 0),
        "answered": int(bool(offer.get("success"))),
        "result": r,
        "at": v["at"],
        "lastLook": x["lastLook"]["at"],
        "wearing": int(x["fitted"]),
        "ac": x["armor"],
        "guide": s["guide"],
        "runner": s["runner"],
        "launch": int(r == "route observation"),
        "stalls": int(r == "V15"),
        "heard": int(bool(audit.events(v, "report"))),
        "arrived": int(bool(audit.events(v, "guard-arrives"))),
        "called": int(bool(audit.events(v, "shout"))),
        "delivery": int(v["award"]["handoff"] == 75),
        "safe": int(v["award"]["free"] == 25),
        "hp": v["body"][-1][2],
    }


def events_equal(a, b):
    x = audit.events(a, "appeal")[0]
    y = audit.events(b, "appeal")[0]
    return all(
        x[i] == y[i] for i in ("at", "actor", "face", "total", "success", "basis")
    )


def calculate(load):
    meta = metadata()
    earlier = prior_stops()
    opening = list(batch.cases())
    ref = {
        (int(t["seed"]), int(t["repeat"]), t["mode"], t["plan"], t["arm"]): t
        for t in old.data(old.previous.PUBLIC / "party.csv.gz")
    }
    records = {}
    requests = {}
    count = Counter()
    lanes = {m: {} for m in grid_policy.MODES}
    scripts = {
        tag: digest(batch.ed.driver("bay-" + tag.split("-", 1)[1])) for tag in SOURCES
    }
    base = {}
    table = []
    pairs = []

    def readback(tag, packet, kind, key, case, arm, original, route_key, late):
        identifier = digest(packet)
        require((tag, identifier) not in records, "duplicate run")
        v = load(tag, identifier, packet)
        require(
            v["q"] == packet
            and v["driver"] == scripts[tag]
            and v["edition"] == SOURCES[tag][0],
            "stale program",
        )
        records[tag, identifier] = v
        count[tag] += 1
        seed, _, mode, plan = key
        signature = (seed, plan, case, arm)
        prev, source, _oldq = base[signature, mode]
        require(earlier[prev, source] == original, "wrong staff history")
        if kind == "bard":
            # The guide changed before the first encounter. Check the original
            # Ref admission separately from the new, real Bard's interaction.
            other = base[(seed, plan, case, "skip-kit"), mode][:2]
            require(
                v["q"]["subject"] == "Ref"
                and original["storage"]["contact"]["at"]
                == v["storage"]["contact"]["at"]
                and packet["expedition"]["prep"]["resources"]["cash"] == 3500,
                "changed entry or gold",
            )
            audit.check(v, earlier[other], case)
        else:
            audit.check(v, original, case)
        item = facts(v, kind, key, case, arm, source)
        note = None
        if item["launch"]:
            idx = (*route_key, old.reference(arm, item["ac"]))
            try:
                audit.terminal((route_key, *late, v), ref[idx])
            except grid_policy.RangeConflict as error:
                note = str(error)
        name = (kind, key[0], key[1], plan, case, arm)
        require(name not in lanes[mode], "duplicate ruler")
        lanes[mode][name] = note
        table.append(item)
        return v

    for key, case, arm, _, answer, prev, source, label, q, *late in opening:
        seed, n, mode, plan = key
        ix = (seed, plan, case, arm), mode
        require(
            base.setdefault(ix, (prev, source, None))[:2] == (prev, source),
            "wrong match",
        )
        requests[key, case, arm, answer] = late
        readback(
            batch.tag(label),
            q,
            answer,
            key,
            case,
            arm,
            earlier[prev, source],
            key,
            late,
        )
    require({x[:2] for x in base.values()} == set(earlier), "omitted exposure")

    def lookup(label, q, extra=False):
        return records[(post.help_tag(label) if extra else batch.tag(label)), digest(q)]

    for method, key, case, arm, label, oldpacket, q in help_rules.cases(
        opening, lookup
    ):
        compare = (*key[:3], "none" if method == "die" else key[-1])
        prev = base[(key[0], key[-1], case, arm), key[2]][:2]
        v = readback(
            post.help_tag(label),
            q,
            method,
            key,
            case,
            arm,
            earlier[prev],
            compare,
            requests[compare, case, arm, "appeal"],
        )
        control = lookup(label, oldpacket)
        first = audit.events(control, "appeal")[0]
        other = audit.events(v, "appeal")[0]
        require(
            first["at"] == other["at"]
            and control["responseLog"][:2] == v["responseLog"][:2],
            "revised before being challenged",
        )
        if method == "die":
            require(
                not first["success"]
                and first["face"] == other["face"]
                and first["actor"] == other["actor"],
                "moved die",
            )
        pairs.append(
            {
                "mode": key[2],
                "seed": key[0],
                "case": case,
                "arm": arm,
                "policy": method,
                "plan": key[-1],
                "from": first["actor"],
                "to": other["actor"],
                "before": int(first["success"]),
                "after": int(other["success"]),
                "priorDelivery": int(control["award"]["handoff"] == 75),
                "delivery": int(v["award"]["handoff"] == 75),
            }
        )
    for k, case, arm, l, q, label, packet, *late in post.cases(opening, lookup):
        seed, n, mode, _ = k
        prev = base[(seed, "grasp", case, arm), mode][:2]
        v = readback(
            post.rerun_tag(label),
            packet,
            "reroll",
            (seed, n, mode, "grasp"),
            case,
            arm,
            earlier[prev],
            k,
            late,
        )
        frozen = lookup(l, q, True)
        require(
            all(frozen[field] == v[field] for field in ("responseLog", "gift", "check"))
            and frozen["q"]["expedition"]["prep"] == v["q"]["expedition"]["prep"]
            and all(
                frozen["storage"][field] == v["storage"][field]
                for field in ("events", "contacts", "contact", "armor", "fitted")
            )
            and [t for t in frozen["q"]["expedition"]["night"]["steps"] if t[0] <= 7506]
            == [t for t in v["q"]["expedition"]["night"]["steps"] if t[0] <= 7506],
            "changed paid setup",
        )
    alternatives = {}
    for key, case, arm, prev, src, label, rule, packet in roles.cases(opening):
        v = readback(
            roles.tag(label),
            packet,
            rule,
            key,
            case,
            arm,
            earlier[prev, src],
            key,
            requests[key, case, arm, "appeal"],
        )
        alternatives[key, case, arm, rule] = v
    for key, case, arm, _, reply, _, _, label, q, *_ in opening:
        if arm != "skip-kit" or reply != "appeal":
            continue
        control = lookup(label, q)
        for one, two in (
            (control, alternatives[key, case, "base-kit", "bard"]),
            (
                alternatives[key, case, "skip-kit", "self"],
                alternatives[key, case, "base-kit", "self"],
            ),
        ):
            require(
                all(one[k] == two[k] for k in ("at", "stone", "galleryHits"))
                and all(
                    one["night"][k] == two["night"][k]
                    for k in one["night"]
                    if k not in ("party", "steps")
                )
                and [e for e in one["night"]["steps"] if e[0] > 7506]
                == [e for e in two["night"]["steps"] if e[0] > 7506]
                and one["body"][-1] == two["body"][-1]
                and one["route"]["why"] == two["route"]["why"]
                and all(
                    one["award"][k] == two["award"][k]
                    for k in ("handoff", "free", "total")
                )
                and events_equal(one, two),
                "unexplained seat difference",
            )
    require(count == {s: n for s, (_, n) in SOURCES.items()}, "missing branch")
    route = []
    for mode in grid_policy.MODES:
        path = detour.via_stair(mode)
        lanes[mode][("stairs",)] = path
        route.extend(path)

    def audit_lane(mode, key, event):
        if key == ("stairs",):
            detour.audit(mode, key, event)
        else:
            grid_policy.consistent(not event, str(event))

    meta["distance"] = grid_policy.choose(lanes, audit_lane)
    totals = defaultdict(Counter)
    for row in table:
        for case in ("all", row["case"]):
            for arm in ("all", row["arm"]):
                key = row["mode"], row["set"], case, arm
                totals[key]["n"] += 1
                for f in (
                    "answered",
                    "launch",
                    "stalls",
                    "called",
                    "heard",
                    "arrived",
                    "delivery",
                    "safe",
                ):
                    totals[key][f] += row[f]
    group = [
        {"mode": m, "set": s, "case": c, "arm": a, **v}
        for (m, s, c, a), v in sorted(totals.items())
    ]
    odds = [
        {
            "name": name,
            "mod": mod,
            "d6": int(die),
            "success": str(audit.chance(mod, die)),
        }
        for name, mod, die in (
            ("Ranger", -1, False),
            ("Ref", 2, False),
            ("Bard", 5, False),
            ("Ranger", -1, True),
        )
    ]
    return meta, {
        "contacts": table,
        "counts": group,
        "rigs": tie.actual(),
        "odds": [
            {"role": name, "ready": str(prob), "seconds": str(time)}
            for name in ("Ref", "Bard")
            for prob, time in (
                tie.schedule(batch.parent.prior.full.gem.earlier.party()[name]),
            )
        ],
        "skill": pairs,
        "chance": odds,
        "path": route,
    }


def publish(root, out):
    require(
        not out.exists()
        and not any(x.resolve().is_relative_to(ROOT.resolve()) for x in [root, out]),
        "external work only",
    )
    for label, (code, _) in SOURCES.items():
        verify_bundle(root / "museum-code" / code, code)
        require(
            (root / (label + ".mjs")).read_text()
            == batch.ed.driver("bay-" + label.split("-", 1)[1]),
            "wrong program",
        )
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as tape:

        def load(tag, k, q):
            x = json.loads((root / tag / (k + ".json")).read_bytes())
            row = encode([tag, k, {s: v for s, v in x.items() if s != "q"}])
            require(
                len(row) < 105000 and b"/home/" not in row and b"/tmp/" not in row,
                "private path",
            )
            tape.write(row + b"\n")
            return x

        meta, tables = calculate(load)
    meta["tape"] = sha((out / TAPE).read_bytes())
    meta["files"] = [
        save(out, k, x, compress=k in ("contacts", "skill")) for k, x in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["distance"]


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    require(meta.pop("tape") == sha((folder / TAPE).read_bytes()), "trace mismatch")
    with lzma.open(folder / TAPE) as tape:

        def load(tag, k, q):
            name, key, v = json.loads(next(tape))
            require(tag == name and k == key and "q" not in v, "wrong branch")
            return v | {"q": q}

        proof, tables = calculate(load)
        require(not tape.read(1), "unpaired rows")
    files = meta.pop("files")
    require(
        proof == meta
        and {f.name for f in folder.iterdir()}
        == {TAPE, "evidence.json", *(a[0] for a in files)},
        "different inventory",
    )
    for (k, t), (n, c, h) in zip(tables.items(), files, strict=True):
        require(
            n == k + (".csv.gz" if k in ("contacts", "skill") else ".csv")
            and c == len(t)
            and sha((folder / n).read_bytes()) == h
            and data(folder / n)
            == [{s: "" if v is None else str(v) for s, v in row.items()} for row in t],
            "changed table " + k,
        )
    return proof["distance"]


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "--run":
        run(Path(args[1]), int(args[2]))
    elif len(args) == 2 and args[0] == "--cold":
        run(Path(args[1]), 1, False)
    elif len(args) == 2:
        print(publish(*map(Path, args)))
    else:
        print(verify(*map(Path, args)))
