"""Check whether unused upper-rank slots were payable when the same actor attacked."""

from collections import Counter, defaultdict

from . import slot_evidence as evidence
from . import slot_excavation as site
from . import slot_higher as high
from . import slot_trials as st
from .chain_catalog import require
from .validation import digest


def checks(raw, kind, x):
    actions = [
        (at, n)
        for at, _, uses in x["paid"]
        for id, s, n in uses
        if id == "wizard" and s == "Magic Missile"
    ]
    offers = x["budget"]["offers"]
    require([(t["at"], t["rank"]) for t in offers] == actions, "unpaid darts")
    require(len(offers) == len(x["budget"]["choices"]), "different opportunity")
    count = 0
    cap = {"regular": 0, "first": 1, "both": 2}[kind]
    for t, a in zip(offers, x["budget"]["choices"], strict=True):
        require(
            (t["at"], t["round"], t["target"], t["distance"], t["slots"])
            == (a["at"], a["round"], a["target"], a["range"], a["slots"])
            and t["giant"] == (a["kind"] == "Fire Giant")
            and t["top"] == 3 * int(t["slots"][2] > 0),
            "inconsistent slot offer",
        )
        heavy = t["giant"] and t["top"] and count < cap
        n = 3 if heavy else next(j + 1 for j, v in enumerate(t["slots"]) if v > 0)
        require(
            t["minimum"] == (3 if heavy else 0)
            and t["rank"] == n
            and len(t["darts"]) == n + 2
            and all(2 <= d <= 5 for d in t["darts"]),
            "incorrect upcast",
        )
        for k, name, level in (
            ("fire", "Fireball", 3),
            ("pattern", "Hypnotic Pattern", 3),
            ("web", "Web", 2),
        ):
            if t[k]:
                require(
                    t["free"] > 0
                    and name in x["begin"]["prepared"][0]
                    and t[k] >= level
                    and t["slots"][t[k] - 1] > 0
                    and t["distance"] <= (60 if k == "web" else 120),
                    "unfunded quote",
                )
        count += int(bool(heavy))
    if kind == "regular":
        require(
            all(x[k] == raw[k] for k in raw if k != "budget")
            and all(x["budget"][k] == v for k, v in raw["budget"].items()),
            "quote altered regular play",
        )
    return count


def position(q, r):
    # Legacy symptom only. Count a record once if a living worker stopped at
    # its old assigned square with an actual interaction distance > 5 feet.
    for who, x in (("ildmane", -10), ("okssort", 10)):
        if who not in r["alive"] or r["fragment"] != "buried":
            continue
        hist = [m for m in r["geo"]["moves"] if m[2] == who]
        if hist:
            p = hist[-1][4]
            feet = site.distance(q["mode"], p)
            if feet > 5 and max(abs(p[0] - x), abs(p[1] - 15)) <= 5:
                return who, p, feet
    return "", [], 0


def compare(root, pilot=False):
    codes = high.build(root)
    require(
        (root / "higher/priority.mjs").read_text() == high.observer(),
        "foreign observer",
    )
    power = []
    layout = []
    moves = []
    audit = []
    stale = []
    for q in st.queries("2A", pilot):
        y = st.readout(st.workpath(root / "repaired", "2A", pilot), q)
        old = st.readout(st.workpath(root, "2A", pilot), q)
        attempts = st.readout(root / "higher", q)
        require(
            attempts["edition"] == codes[st.actor(q)]
            and set(attempts["plays"]) == set(high.OPTIONS),
            "changed repertoire",
        )
        audit.append(digest(attempts))
        stale.append(digest(old))
        common = {
            "grid": q["mode"],
            "part": q["block"],
            "seed": q["seed"],
            "seat": "ref" if q["control"] else "team",
        }
        earlier = old["rows"]["spend"]
        x = y["rows"]["spend"]
        require(earlier["begin"] == x["begin"], "changed party at the worksite")
        who, p, dist = position(q, earlier)
        for entry in y["rows"].values():
            site.verify(q["mode"], entry)
            require(
                not any(
                    t["kind"] == "close" and t["from"] == t["to"] and t["end"] > 5
                    for t in entry["budget"]["excavation"]
                ),
                "stalled worker requires investigation",
            )
        layout.append(
            common
            | {
                "worker": who,
                "point": " ".join(map(str, p)),
                "feet": dist,
                "oldBuried": int(earlier["fragment"] == "buried"),
                "oldEscaped": int(earlier["escaped"] is not None),
                "buried": int(x["fragment"] == "buried"),
                "escaped": int(x["escaped"] is not None),
                "steps": site.verify(q["mode"], x),
                "before": digest(earlier),
                "after": digest(x),
            }
        )
        for arm in high.OPTIONS:
            row = attempts["plays"][arm]
            count = checks(x, arm, row)
            budget = row["budget"]
            quotes = budget["offers"]
            site.verify(q["mode"], row)
            evidence.town.archive.verify_words(q, "separate", row["words"])
            evidence.verify_cost(q, "spend", row)
            states, outcome = evidence.outcome(q, row)
            info = evidence.life(states, 1)
            end = row["end"][0]
            power.append(
                common
                | dict(
                    strategy=arm,
                    upcast=count,
                    attacks=len(quotes),
                    giant=sum(t["giant"] for t in quotes),
                    rays=sum(t["cantrip"] for t in budget["choices"]),
                    **{
                        k: int(any(t[k] for t in quotes))
                        for k in ("fire", "pattern", "web", "top")
                    },
                    left=end[7][2],
                    expired=int(end[3] and end[7][2] > 0),
                    deadWithOffer=int(end[3] and any(t["top"] for t in quotes)),
                    state=states,
                    shields=len(budget["payments"]),
                    **info,
                    **outcome,
                    receipt=digest(row),
                )
            )
            moves.append({"input": q, "arm": arm, "observation": row})
    geometry = evidence.grid(moves)
    return (
        layout,
        power,
        {
            "register": codes,
            "raw": digest(audit),
            "archived": digest(stale),
            "geometry": geometry,
        },
    )


def totals(data):
    counts = defaultdict(Counter)
    for x in data:
        for part in (x["part"], "all"):
            key = (x["grid"], part, x["seat"], x["strategy"])
            c = counts[key]
            c["n"] += 1
            for k, v in x.items():
                if k not in (
                    "seed",
                    "grid",
                    "part",
                    "seat",
                    "strategy",
                    "state",
                    "receipt",
                ):
                    c[k] += int(v)
    return [
        dict(grid=g, part=b, seat=s, strategy=a, **c)
        for (g, b, s, a), c in sorted(counts.items())
    ]
