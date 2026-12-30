"""Rebuild native jobs from the sealed first trip and compare every prefix."""

import json

from . import vigil_contrast as contrast
from . import vigil_edition as edition
from . import vigil_hands as hands
from . import vigil_notice as attention
from . import vigil_partners as partners
from . import vigil_prepare as medicine
from . import vigil_sprint as fast
from . import vigil_trials as main
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

PUBLIC = main.ORIGIN.with_name("vigil-20261216")
PHASES = ("main", "notices", "shared", "healed", "quick", "hands", "contrast")


def schedules():
    original = list(main.groups())
    yield "main", digest(main.protocol(original)), [
        (m, None, uid, None, list(main.batch(rows))) for m, uid, rows in original
    ]
    yield "notices", sha((HERE / "vigil_notice.py").read_bytes()), [
        (m, None, uid, None, list(attention.choose(rows))) for m, uid, rows in original
    ]
    yield "quick", fast.version(), [
        (m, None, uid, None, list(fast.choose(rows))) for m, uid, rows in original
    ]
    yield "hands", hands.version(), [
        (m, None, uid, None, list(fast.choose(rows))) for m, uid, rows in original
    ]
    paired = list(partners.schedule())
    trials = [(m, ref, uid, chart, rows) for m, ref, uid, chart, native, rows in paired]
    yield "shared", digest(partners.plan(paired)), trials
    yield "healed", digest(medicine.protocol(paired)), trials
    yield "contrast", contrast.version(paired), list(contrast.schedule(paired))


def restore(arrival, first, tag, origin, side):
    pre = origin["prior"] if side is None else origin
    opening = main.parent.reproduce(pre, tag)
    if side is not None:
        opening.update(next=arrival[0], last=arrival[1])
    return {"prior": opening, "after": first}


def read(work):
    codes = {}
    data = {}
    runs = {}
    offsets = {}

    def index(value):
        return offsets.setdefault(encode(value), len(offsets))

    for phase, version, groups in schedules():
        path = work / phase
        tag, heads = json.loads((path / "complete.json").read_bytes())
        require(tag == version, "different " + phase)
        data[phase] = [tag, heads]
        saved = runs[phase] = []
        for (m, side, parent, chart, jobs), hdr in zip(groups, heads, strict=True):
            engine, pins = hdr[-2:]
            for uid in hdr[-3:-1] if phase == "shared" else [engine]:
                codes[uid] = verify_bundle(path / uid, uid)
            for i, pin in zip(range(0, len(jobs), 60), pins, strict=True):
                a, b, rows = json.loads((path / f"{engine}-{i}.json").read_bytes())
                batch = jobs[i : i + 60]
                require(
                    pin == [a, b]
                    and b == digest(rows)
                    and a == digest([q for _, _, q, _ in batch]),
                    "corrupt raw arm",
                )
                for (arm, condition, q, original), r in zip(batch, rows, strict=True):
                    first = r["first"]
                    prev = first["prior"]
                    stamp = prev["initial"]["prior"]
                    extra = [prev["next"], prev["last"]] if side is not None else []
                    require(
                        first == restore(extra, first["after"], stamp, original, side),
                        "altered opening",
                    )
                    saved.append(
                        [
                            m,
                            side,
                            arm,
                            condition,
                            prev["seed"],
                            stamp,
                            index([extra, first["after"]]),
                            index(r["after"]),
                        ]
                    )
    return {"programs": codes, "runs": data}, runs, [json.loads(s) for s in offsets]


def remove_stow(pre):
    """Match earlier ids after removing just the paid storage interaction."""
    action, *rest = pre["actions"]
    actor, key, op, ch, t, end, tool, other, changes = action
    require(
        [actor, op, ch, t, end, tool, other, changes]
        == [
            "wizard",
            "stow",
            "free",
            pre["initial"]["at"],
            pre["initial"]["at"],
            "wizard-crowbar",
            None,
            [],
        ]
        and t + 6 <= pre["record"]["started"]["at"]
        and key.startswith("a")
        and key[1:].isdecimal(),
        "unpaid preparation",
    )
    earlier = {x[1]: "a" + str(int(x[1][1:]) - 1) for x in rest}
    require(
        key in earlier.values() and all(int(k[1:]) > int(key[1:]) for k in earlier),
        "id ordering",
    )

    # The extra turn also emits its own start and close before a later fall.
    for *_, token in pre["falls"]:
        require(token.startswith("w") and token[1:].isdecimal(), "unknown fall")
        earlier[token] = "w" + str(int(token[1:]) - 2)

    def rename(z):
        if isinstance(z, list):
            return list(map(rename, z))
        if isinstance(z, dict):
            return {k: rename(v) for k, v in z.items()}
        return earlier.get(z, z) if isinstance(z, str) else z

    return rename(dict(pre, actions=rest))


def initial(old, v, post):
    # The original pilot took its last snapshot after first aid. New enemies
    # may act during care, so check departure, the aid and the elapsed time.
    require(
        v["stage"] == "departed"
        and not v["aid"]
        and v["end"]["at"] == old["record"]["ending"]["at"]
        and v["end"]["gems"] == old["end"]["gems"]
        and all(
            v[k] == a
            for k, a in old.items()
            if k not in ("stage", "end", "record", "actions", "debits", "aid")
        ),
        "different exit",
    )
    require(
        dict(v["record"], combat=None) == dict(old["record"], combat=None),
        "changed decisions",
    )
    a = v["record"]["combat"]
    b = old["record"]["combat"]
    require(dict(a, final=None) == dict(b, final=None), "different combat before exit")
    for u, w in zip(a["final"], b["final"], strict=True):
        if u != w:
            require(
                post["aid"]
                and u[0] == w[0] in ("rogue", "warlock")
                and u[4]
                and w[4]
                and u[-1] == w[-1],
                "changed foe",
            )
    med = [[*a[:7], None, a[7]] for a in post["entries"] if a[2].startswith("perch-")]
    ids = {t[1] for t in med}
    require(
        v["actions"] + med == old["actions"]
        and v["debits"] + [d for d in post["debits"] if d[1] in ids] == old["debits"]
        and post["aid"] == old["aid"]
        and all(post["shore"][k] == old["end"][k] for k in ("at", "people")),
        "different first aid",
    )


def unpack(meta, series, pool):
    base = json.loads((main.ORIGIN / "inputs.json").read_bytes())["index"]["programs"]
    programs = meta["programs"]
    engines = {}
    used = set()
    indices = set()

    def load(i):
        require(type(i) is int and 0 <= i < len(pool), "invalid slice")
        indices.add(i)
        return pool[i]

    def compare(prev, uid, extra, edits):
        files = programs[uid]
        used.add(uid)
        require(
            digest(files) == uid
            and set(files) == set(prev) | set(extra)
            and {n for n, v in files.items() if prev.get(n) != v}
            == set(extra) | set(edits)
            and all(files[n] == sha((HERE / n).read_bytes()) for n in extra),
            "wrong program " + uid[:6],
        )
        return files

    require(set(meta["runs"]) == set(series) == set(PHASES), "partial run")
    for phase, version, groups in schedules():
        it = iter(series[phase])
        tag, heads = meta["runs"][phase]
        require(tag == version, "different program")
        for (m, side, source, chart, jobs), hdr in zip(groups, heads, strict=True):
            uid, pins = hdr[-2:]
            engines[phase, m, side] = uid
            if phase in ("main", "shared"):
                origin = uid if phase == "main" else hdr[-3]
                native = compare(base[source], origin, edition.EXTRA, edition.EDITS)
                if phase == "main":
                    require(hdr[:-2] == [m, source], "wrong room")
                else:
                    require(hdr[:-3] == [m, side, source, chart], "different chart")
                    files = compare(native, uid, (), partners.EDIT)
                    require(
                        all(files[k] == base[chart][k] for k in partners.EDIT[:2]),
                        "unverified chart",
                    )
            else:
                prior = engines[
                    {
                        "notices": "main",
                        "quick": "main",
                        "hands": "quick",
                        "contrast": "healed",
                        "healed": "shared",
                    }[phase],
                    m,
                    side,
                ]
                require(
                    hdr[:-2] == ([m, prior] if side is None else [m, side, prior]),
                    "wrong earlier plan",
                )
                if phase == "contrast":
                    require(prior == uid, "changed treatment code")
                elif phase == "hands":
                    compare(programs[prior], uid, (), ("contest_day.mjs",))
                elif phase == "quick":
                    compare(programs[prior], uid, fast.EXTRA, fast.CHANGES)
                else:
                    compare(
                        programs[prior],
                        uid,
                        (),
                        ("vigil_response.mjs",) if side is None else medicine.CHANGES,
                    )
            for start, pin in zip(range(0, len(jobs), 60), pins, strict=True):
                requests = []
                complete = []
                for arm, policy, q, origin in jobs[start : start + 60]:
                    g, ref, k, how, seed, tag0, first, after = next(it)
                    require(
                        (m, side, arm, policy, q["world"]["seed"])
                        == (g, ref, k, how, seed),
                        "wrong participant or condition",
                    )
                    extra, pre = load(first)
                    post = load(after)
                    require(
                        len(extra) == 2 * int(side is not None), "unauthorized chart"
                    )
                    if side is None:
                        initial(
                            origin["after"],
                            remove_stow(pre) if phase == "hands" else pre,
                            post,
                        )
                    record = {
                        "first": restore(extra, pre, tag0, origin, side),
                        "after": post,
                    }
                    requests.append(q)
                    complete.append(record)
                    yield m, (phase, side, k, how, seed), q, record
                require(
                    pin == [digest(requests), digest(complete)],
                    "wrong input or recorded execution",
                )
        require(next(it, None) is None, "extra receipts")
    require(used == set(programs) and len(indices) == len(pool), "unaccounted files")
