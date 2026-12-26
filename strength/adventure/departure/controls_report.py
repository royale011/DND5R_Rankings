"""Keep conditional equipment availability separate from the choice to prepare it."""

from collections import Counter, defaultdict
from statistics import mean

from strength.adventure.field_profiles import require

from .routine_check import FRESH
from .routine_runner import SEEDS, get, load
from .survey_opening import plan


def rows(work, data, writer, out):
    packets = load(work / "controls.json.gz")
    require(
        packets["rankEligible"] is False
        and tuple(packets["prior"]) == SEEDS
        and tuple(packets["seeds"]) == FRESH,
        "control seeds",
    )
    base = {r["index"]: r for g in data["groups"] for r in g["openings"]}
    remain = {k for k, x in base.items() if x["level"] in (*range(5, 11), 17, 18, 19, 20)}
    idx = defaultdict(Counter)
    counts = Counter()
    checks = set()
    refs = {}
    for part in packets["data"]:
        l = part["level"]
        low = l <= 10
        require(
            part["slots"] == ([4, 5, 6, 7] if low else [0, 1, 2, 3, 16, 17, 18, 19]), "bad control layout"
        )
        require(
            set(part["observations"]) == ({"original", "separate"} if low else {"original"}),
            "missing trigger",
        )
        for ix, m in part["mapping"].items():
            k = int(ix)
            r = base[k]
            remain.remove(k)
            require(
                r["level"] == l
                and set(m) == ({"repack", "present"} if low else {"repack", "focus", "keep", "earlier"}),
                "wrong control",
            )
            require(
                all(z == "keep" or h == r["choices"][z]["profileHash"] for z, h in m.items()),
                "mismatched actor",
            )
            for flow, frames in part["observations"].items():
                require(
                    len(frames["reference"]) == len(part["slots"]) * 2
                    and refs.setdefault((l, flow), frames["reference"]) == frames["reference"],
                    "unstable reference",
                )
                if not low:
                    require(
                        frames[m["keep"]] == frames[m["repack"]], "changed outcome without re-selection"
                    )
                for label, h in m.items():
                    require(len(frames[h]) == len(frames["reference"]), "missing paired value")
                    for j, (x, cost) in enumerate(frames[h]):
                        rep, n = divmod(j, len(part["slots"]))
                        i = part["slots"][n]
                        d = "2B" if low else "4A" if i < 4 else "4E"
                        subject = (flow, rep, l, d, i % 4 // 2, label)
                        w = r["share"] / 18  # two seeds, nine equally weighted subclasses
                        size = (128, 512)[rep]
                        v = idx[subject]
                        v["mass"] += w
                        v["value"] += 100 * w * (x - frames["reference"][j])
                        if low:
                            require(
                                sum(n for token, n in cost.items() if token.startswith("map/")) == size,
                                "incomplete map",
                            )
                        for token, qty in cost.items():
                            if token.startswith("map/"):
                                bits = token.split("/")
                                for f, z in zip(bits[::2], bits[1::2], strict=True):
                                    v[f] += 100 * w * qty * int(z) / size
                            elif token.startswith("paid/Clairvoyance/"):
                                require(low, "unexpected Clairvoyance in high tier control")
                        if label == "focus" and rep == 0 and x != frames[m["repack"]][j][0]:
                            checks.add((k, d))

                            def active(a):
                                return set(r["choices"][a]["ordinary"])

                            require(
                                active("focus") - active("repack") == {"Clairvoyance"}
                                and active("repack") - active("focus") == {"Meteor Swarm"},
                                "another displaced choice",
                            )
    require(not remain and all(abs(x["mass"] - 1) < 1e-8 for x in idx.values()), "incomplete membership")
    for k, d in checks:
        counts[d] += 1
    rows = []
    for d, lo, hi in [("2B", 5, 10), ("4A", 17, 20), ("4E", 17, 20)]:
        for mode in (("original", "separate") if lo == 5 else ("original",)):
            for rep in (0, 1):
                for l in (0, *range(lo, hi + 1)):
                    for j, team in enumerate(("mixed", "bard", "both")):
                        labels = ["present"] if lo == 5 else ["keep", "focus", "earlier"]
                        for name in labels:

                            def measurement(label, k):
                                return mean(
                                    idx[mode, rep, h, d, i, label][k]
                                    for h in range(lo, hi + 1)
                                    for i in range(2)
                                    if (l == 0 or l == h) and j in (2, i)
                                )

                            a, b = measurement("repack", "value"), measurement(name, "value")
                            rows.append(
                                dict(
                                    day=d,
                                    level=l,
                                    team=team,
                                    stream=mode,
                                    batch=("first", "fresh")[rep],
                                    variant=name,
                                    base=a,
                                    value=b,
                                    delta=b - a,
                                    **{
                                        k: (
                                            measurement(name, k) - measurement("repack", k)
                                            if d == "2B"
                                            else ""
                                        )
                                        for k in ("map", "sneak", "key", "console")
                                    }
                                )
                            )
    writer(out / "controls.csv", rows)
    return dict(contrasts=len(packets["data"]), displaced=dict(counts))


def runtime_receipts(work):
    manifest = get(work / "manifest.json")
    require(manifest["rankEligible"] is False, "unconfirmed grade")
    harbor = manifest["rows"]
    require(
        [r["value"] for r in harbor] == [0.5, 0.75, 1, 0.5, 1]
        and all(
            r["issued"] == r["after"][1] and r["signed"] == r["intercepted"] and r["opening"][0] == 4
            for r in harbor
        ),
        "delivery mismatches",
    )
    survey = get(work / "survey.json")
    _, opt, drop = plan()
    require(
        not survey["rankEligible"]
        and tuple(survey["known"]) == opt.keep.ordinary
        and tuple(survey["alternative"]) == opt.reconsider.ordinary
        and survey["drop"] == drop,
        "changed survey",
    )
    results = {x["condition"]["key"]: x for x in survey["rows"]}
    require(len(results) == len(survey["rows"]) == 11, "missing variations")
    for key, x in results.items():
        ok = key in ("ordinary", "hidden")
        require(
            x["take"] == ok
            and x["ready"] == ok
            and x["actions"] == 100 * int(ok)
            and x["slots"] == [2, 2 - int(ok)]
            and x["unspentCp"] + x["condition"]["eye"] == x["cashCp"]
            and (x["observed"] is not None) == (key == "ordinary"),
            "wrong physical receipt",
        )
        require(x["final"] == (survey["alternative"] if ok else survey["known"]), "wrong preparation")
    require(results["ordinary"]["decision"] == results["hidden"]["decision"], "future knowledge")
    return dict(fleet=len(harbor), survey=len(results))
