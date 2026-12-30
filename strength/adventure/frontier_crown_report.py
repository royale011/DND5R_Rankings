"""F2 chamber-only endpoints. Audit four real items, each owner's turn and every allied crossing."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_audit as audit
from . import aftermath_evidence as old
from . import aftermath_scores as crew
from . import draw_report as archive
from . import frontier_crown as study
from . import grid_policy as grid
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/frontier-crown-20261215"
PARTY = tuple(n.title() for n in audit.NAMES)
DRAGON = "Valithria"
NEXT = "Rogue"
ITEMS = [f"life-crystal-{i}" for i in range(1, 5)]
SOURCE = "5etools-src/data/adventure/adventure-icc.json#/adventureData/0/data/4/entries/4/entries/2/entries/2/entries/4"


def raw(work):
    root = work / "crown"
    label = study.label(False)
    seals = json.loads((root / "complete.json").read_bytes())
    require(
        seals["label"] == digest(label)
        and (root / "design.json").read_bytes() == encode(label)
        and all((root / n).read_bytes() == v for n, v in study.scripts().items()),
        "different run",
    )
    versions = json.loads((root / "programs.json").read_bytes())
    for *_, v in versions:
        verify_bundle(work / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(study.inputs(), seals["records"], strict=True):
        item = study.draws.old.load(root / (digest(q) + ".json.gz"))
        require(digest(item) == pin, "corrupt chamber")
        rows.append(item)
    return versions, old.condense("4A", rows), rows


def point(p):
    require(p["zone"] == "F2" and p["w"] == 1, "unknown seat")
    return p["x"] * 5, p["y"] * 5


def walk(mode, e, crew_state):
    actor = e["id"]
    require(
        actor == e["owner"]
        and actor in PARTY
        and e["target"] in (NEXT, DRAGON)
        and actor != e["target"]
        and e["steps"],
        "unbound walk",
    )
    require(
        sorted(t for t, _, _ in e["seats"]) == sorted(set(PARTY) - {actor}),
        "missing blocker",
    )
    occupied = {}
    for t, p, dead in e["seats"]:
        require(crew_state[PARTY.index(t)][1] == dead, "changed ally")
        occupied[point(p)] = dead
    require(len(occupied) == 3, "overlap")

    def clear(x, y):
        return (
            5 <= y <= 65
            and abs(x) <= (5 if y == 5 else 20)
            and not (-5 <= x <= 5 and 50 <= y <= 60)
            and not occupied.get((x, y), False)
        )

    here = point(e["start"])
    left = e["left"]
    carry = e["debt"]
    grid.consistent(
        0 <= left <= 60 and here not in occupied and clear(*here) and carry in (0, 1),
        "invalid departure",
    )
    crosses = 0
    for serial, who, a, b, prior, after, paid, budget in e["steps"]:
        x, y = a
        i, j = b
        cost, tail = audit.segment(mode, a, b, carry, False)
        grid.consistent(
            serial == e["steps"][0][0]
            and who == actor
            and here == tuple(a)
            and prior == carry
            and after == tail
            and budget == left
            and cost == paid <= left,
            "unpaid transit",
        )
        grid.consistent(clear(i, j) and clear(x, j) and clear(i, y), "blocked transit")
        here = tuple(b)
        crosses += int(here in occupied)
        left -= paid
        carry = tail
    grid.consistent(here not in occupied and left == e["after"], "occupied endpoint")
    return crosses


def gift(mode, e):
    a, b = e["contact"]
    require(
        e["receiver"]
        and e["reached"]
        and a["zone"] == b["zone"] == "F2"
        and a["w"] == (3 if e["from"] == DRAGON else 1),
        "unavailable recipient",
    )
    if e["from"] == DRAGON:
        require((a["x"], a["y"]) == (-1, 10), "unknown dragon position")
    x, y = point(b)
    gap = min(
        audit.span(mode, [5 * i - x, 5 * j - y, 0])
        for i in range(a["x"], a["x"] + a["w"])
        for j in range(a["y"], a["y"] + a["w"])
    )
    grid.consistent(gap == e["feet"] == 5, "remote handoff")


def history(q, r):
    last = r["views"][-1]
    holder = DRAGON
    handed = []
    crossings = 0
    active = {(v[1], v[2]): v for v in r["frames"]}
    prior = {}
    threats = True
    for frame in r["frames"]:
        prior[frame[1], frame[2]] = threats
        threats = any(frame[6])
    for e in r["events"]:
        k = e["kind"]
        f = active[e["round"], e["owner"]]
        if k == "early-care":
            require(
                q["style"] == "cautious"
                and prior[e["round"], e["owner"]]
                and any(
                    a["kind"] in ("after-check", "after-heal")
                    and (a["round"], a["owner"]) == (e["round"], e["owner"])
                    for a in r["events"]
                ),
                "unverified help",
            )
        if k not in ("crystal-gift", "crystal-handoff", "gift-walk"):
            continue
        require(f[4] and f[5] > 0 and not any(f[6]), "premature transfer")
        if k == "gift-walk":
            require(
                q["version"] in ("through", "both")
                and f[3][PARTY.index(e["id"])][0] > 0
                and (
                    (holder == DRAGON and e["target"] == DRAGON)
                    or (holder == e["id"] and e["target"] == NEXT)
                ),
                "unbound transport",
            )
            crossings += walk(q["mode"], e, f[3])
            continue
        require(
            e["from"] == holder == e["owner"]
            and e["to"] in PARTY
            and e["from"] != e["to"]
            and e["items"] == ITEMS
            and e["sourceRef"] == SOURCE
            and f[3][PARTY.index(e["to"])][0] > 0,
            "invalid custody",
        )
        require(
            k == ("crystal-gift" if not handed else "crystal-handoff")
            and (not handed or e["to"] == NEXT)
            and len(handed) < 2,
            "duplicate handoff",
        )
        if q["version"] != "relay":
            gift(q["mode"], e)
        holder = e["to"]
        handed.append(holder)
    direct = handed == [NEXT]
    require(
        not direct or q["version"] in ("direct", "both"), "unexpected direct receipt"
    )
    require(
        [x["id"] for x in r["custody"]] == ITEMS
        and all(x["holder"] == holder and x["at"] == "F2" for x in r["custody"])
        and last["delivered"] == (holder == NEXT),
        "broken custody",
    )
    return direct, crossings


def inspect(mode, k, r):
    if k == ("coverage",):
        return old.check_geometry(mode, *r)
    q = r["request"]
    g = r["geometry"]
    grid.consistent("rejected" not in g, g.get("rejected", "missing movement"))
    charges = audit.roster(q, r)
    direct, _ = history(q, r)
    if not direct:
        audit.chamber(q, r, charges)
    # The legacy check explicitly requires a second transfer. A direct
    # recipient must instead be witnessed in the real final custody above.
    frames = r["frames"]
    order = [x[2] for x in frames[:7]]
    require(
        1 <= len(r["views"]) <= 4
        and len(frames) == 7 * r["round"] <= 168
        and set(order) == {*PARTY, DRAGON, "lich-west", "lich-east"},
        "invalid extent",
    )
    for j, f in enumerate(frames):
        require(
            f[1] == 1 + j // 7
            and f[2] == order[j % 7]
            and (not j or f[0] >= frames[j - 1][0])
            and len(f[3]) == 4
            and 0 <= f[5] <= 222,
            "changed clock",
        )
    for j, v in enumerate(r["views"], 1):
        f = frames[7 * v["round"] - 1]
        require(
            v["round"] <= 6 * j
            and (not v["paused"] or v["round"] == 6 * j)
            and f[:2] == [v["now"], v["round"]]
            and f[3] == [x[2:7] for x in v["team"]]
            and f[4] == (v["dragon"]["bonds"] == "unbound")
            and f[5] == v["dragon"]["hp"]
            and (not any(f[6])) == v["chamber"],
            "incorrect checkpoint",
        )
    last = r["views"][-1]
    require(
        last["team"] == r["end"]
        and last["paused"] == r["paused"]
        and last["status"] == r["stop"]
        and last["now"] == r["now"]
        and not r["gap"],
        "unbound endpoint",
    )
    if direct:
        for e in r["events"]:
            if e["kind"] == "after-check":
                grid.consistent(e["feet"] <= 5, "unreachable check")
                audit.medic(e)
            if e["kind"] == "after-heal":
                grid.consistent(e["feet"] <= 60, "unreachable care")
                require(
                    not e["after"]
                    or any(
                        p[:5]
                        == [e["at"], e["round"], e["owner"], e["id"], "Healing Word"]
                        for p in r["paid"]
                    ),
                    "unpaid recovery",
                )
            if e["kind"] == "mortality":
                require(
                    e["hp"] in (0, 1) and not (e["hp"] and (e["dead"] or e["stable"])),
                    "bad death save",
                )


def key(q):
    return q["mode"], q["seed"], q["control"]


def validate(versions, hist, rows):
    previous = {
        key(r["input"]): r
        for r in archive.restore(archive.PUBLIC, "4A")[2]
        if r["input"]["arm"] == "separate" and r["input"]["plan"] == "care"
    }
    require(len(previous) == 256, "different historical sample")
    versions0 = {tuple(k): v for *k, v in versions}
    require(
        len(versions) == len(versions0)
        and set(versions0) == {study.address(t) for t in study.inputs()},
        "missing strategy",
    )
    groups = {m: {} for m in grid.MODES}
    for q, item in zip(study.inputs(), rows, strict=True):
        study.validate(q, item, versions0[study.address(q)])
        r = item["observation"]
        if q["version"] == "relay" and q["block"] == "prior":
            earlier = previous.pop(key(q))
            require(
                earlier["edition"] == item["edition"] and earlier["observation"] == r,
                "changed relay",
            )
        archive.verify_words(q, "separate", r["words"])
        k = q["seed"], q["control"], q["version"], q["style"]
        require(k not in groups[q["mode"]], "duplicate")
        groups[q["mode"]][k] = {**r, "request": q}
    require(not previous, "missing baseline")
    return grid.choose(
        {m: {**pack, ("coverage",): (hist[m], pack)} for m, pack in groups.items()},
        inspect,
    )


def outcomes(q, r):
    status, state, _ = crew.observation(q, r)
    direct, cross = history(q, r)
    live = r["views"][-1]["dragon"]["alive"]
    task = (
        int(state["fieldClear"]) * 45
        + int(state["dragonAliveFree"] and state["fieldClear"]) * 45
        + 10 * int(state["delivered"])
    )
    # A live foe with nobody able to act is not assumed to spare the party.
    # Nor is a later recovery after death granted to the party for free.
    high = (
        45 * int(state["fieldClear"] or state["dead"] < 4 or live)
        + 45 * int(live)
        + 10 * int(state["delivered"] or (live and not r["end"][3][3]))
    )
    require(task <= high <= 100, "invalid local interval")
    return status, dict(
        zip(
            METRICS,
            [
                task,
                high,
                int(state["partySafe"]),
                int(not state["dead"]),
                int(state["dragonAliveFree"]),
                int(state["fieldClear"]),
                int(state["delivered"]),
                int(direct),
                cross,
                int(r["paused"]),
                state["dead"],
                state["unresolved"],
                sum(e["kind"] == "early-care" for e in r["events"]),
                len(r["paid"]),
            ],
            strict=True,
        )
    )


METRICS = (
    "taskLow",
    "taskHigh",
    "allSafeLow",
    "allSafeHigh",
    "freed",
    "cleared",
    "received",
    "direct",
    "crossings",
    "paused",
    "deaths",
    "openMembers",
    "earlyCare",
    "fees",
)


def render(versions, hist, rows):
    decision = validate(versions, hist, rows)
    cases = [
        [
            "mode",
            "block",
            "seed",
            "seat",
            "version",
            "inclination",
            "clock",
            "round",
            "outcome",
            "crew",
            *METRICS,
        ]
    ]
    groups = defaultdict(dict)
    for x in rows:
        q = x["input"]
        m = q["mode"]
        if m in decision["quarantined"]:
            continue
        r = x["observation"]
        status, stats = outcomes(q, r)
        seat = "Ref" if q["control"] else "Cleric"
        cases.append(
            [
                m,
                q["block"],
                q["seed"],
                seat,
                q["version"],
                q["style"],
                r["now"],
                r["round"],
                r["stop"],
                status,
                *stats.values(),
            ]
        )
        for b in (
            [q["block"]] if q["block"] == "prior" else [q["block"], "confirmation"]
        ):
            groups[m, b, seat, q["version"], q["style"]][q["seed"]] = stats
    summary = [["mode", "block", "seat", "version", "inclination", "n", *METRICS]]
    net = [
        [
            "mode",
            "block",
            "seat",
            "version",
            "inclination",
            "against",
            "n",
            "taskLow",
            "taskHigh",
            "allSafeLowPct",
            "allSafeHighPct",
            "moreDelivered",
            "fewerDelivered",
            "fewerDead",
            "moreDead",
        ]
    ]
    for tag, pack in sorted(groups.items()):
        m, b, seat, v, style = tag
        n = len(pack)
        require(n == (64 if b in ("prior", "confirmation") else 32), "missing starts")
        a = sum((Counter(x) for x in pack.values()), Counter())
        summary.append([*tag, n, *[a[k] for k in METRICS]])
        peers = []
        if seat == "Cleric":
            peers.append(("Ref", groups[m, b, "Ref", v, style]))
        if v != "relay":
            peers.append(("relay", groups[m, b, seat, "relay", "regular"]))
        if style != "regular":
            peers.append(("regular", groups[m, b, seat, "both", "regular"]))
        for against, other in peers:
            require(pack.keys() == other.keys(), "unpaired")
            d = sum((Counter(x) for x in other.values()), Counter())
            net.append(
                [
                    *tag,
                    against,
                    n,
                    (a["taskLow"] - d["taskHigh"]) / n,
                    (a["taskHigh"] - d["taskLow"]) / n,
                    100 * (a["allSafeLow"] - d["allSafeHigh"]) / n,
                    100 * (a["allSafeHigh"] - d["allSafeLow"]) / n,
                    *[
                        sum(pack[k][stat] * sign > other[k][stat] * sign for k in pack)
                        for stat, sign in [
                            ("received", 1),
                            ("received", -1),
                            ("deaths", -1),
                            ("deaths", 1),
                        ]
                    ],
                ]
            )
    data = {
        **archive.pack("4A", versions, hist, rows),
        "design.json": encode(study.label(False)),
        "cases.csv": table(cases),
        "groups.csv": table(summary),
        "net.csv": table(net),
    }
    meta = {
        "rankEligible": False,
        "grid": decision,
        "runs": len(rows),
        "baseline": 256,
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "frontier_crown_report.py",
                "draw_report.py",
                "aftermath_audit.py",
                "aftermath_scores.py",
                "grid_policy.py",
            )
        },
        "files": {n: sha(b) for n, b in data.items()},
    }
    data["summary.json"] = encode(meta)
    return data


def verify(folder=PUBLIC):
    data = render(*archive.restore(folder, "4A"))
    require(
        set(data) == {f.name for f in folder.iterdir()}
        and all((folder / k).read_bytes() == v for k, v in data.items()),
        "different handoffs",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        work, where = a.generate
        require(
            not where.exists() and not where.resolve().is_relative_to(ROOT),
            "use new external path",
        )
        data = render(*raw(work))
        for k, v in data.items():
            write(where / k, v)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.verify)
    print(result["runs"], result["grid"])
