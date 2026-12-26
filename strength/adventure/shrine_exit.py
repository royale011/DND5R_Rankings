"""The cure is known. Is the rescued priest still behind resin?
Join only the previously verified, quiet fourth-release cohorts.
"""

import itertools
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import frost_transit
from strength.adventure import lily_awards as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/shrine-20261226"
REF = ("Ref", "")
POLICY = ("lost", "equal")
SPANS = (1, 10, 50)
METHODS = ("self", "crew", "guidance", "both")
FACES = tuple(i for i in range(1, 21))


def inputs():
    prior.audit()
    frost_transit.run()
    pins = json.loads((HERE / "shrine_exit.json").read_bytes())
    require(len(pins) == 12, "source count")
    for ref, h in pins.items():
        require(digest(read(*ref.split("#"))) == h, "chapter or rule changed")
    return {
        "rankEligible": False,
        "source": digest(pins),
        "prior": [
            sha((q.PUBLIC / "evidence.json").read_bytes())
            for q in (prior, frost_transit)
        ],
        "program": {
            f.name: sha(f.read_bytes())
            for f in [
                Path(__file__),
                *(
                    HERE / q
                    for q in (
                        "lily_shrine.mjs",
                        "lily_dispatch.mjs",
                        "lily_engagement.mjs",
                        "lily_panel.mjs",
                        "lily_visit.mjs",
                        "lily_recovery.mjs",
                        "outpost_gate.mjs",
                        "rest.mjs",
                    )
                ),
            ]
        },
    }


def prepare(people, run, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (people, run, out)
        ),
        "external work area only",
    )
    census = prior.roster
    require(
        census.signature(run, census.hands.lily_people.load(people)) == census.audit(),
        "unverified game",
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_shrine.mjs"),
                str(run),
                str(people / "party.json"),
                str(out / f"{i}.json"),
                str(i),
                str(n),
            ],
            timeout=2100,
        )
        for i in range(n)
    ]
    for t in run_jobs(jobs, n):
        require(
            not t.error and not t.timed_out and t.exitcode == 0,
            t.key + " " + t.stderr.decode()[-440:],
        )


@dataclass(frozen=True)
class After:
    cured: int
    located: int | None
    access: int | None
    safe: int | None

    def verdict(self, now):
        times = [self.cured, self.located, self.access, self.safe]
        require(
            type(now) is int
            and now >= 0
            and type(self.cured) is int
            and all(v is None or type(v) is int and v >= 0 for v in times)
            and all(
                b is None or a is not None and b >= a
                for a, b in itertools.pairwise(times)
            ),
            "unconfirmed passage",
        )
        # Transfer before the curse ends belongs to the earlier shelter adapter.
        return prior.steps.Receipt("Sylvarie", self.cured, self.safe).observed(now)


def time_to_door(movement, feet, *, protected):
    # Already in the broken-glass area. A safe option in a quiet room.
    require(
        type(feet) is int
        and type(movement) is int
        and feet >= 0
        and feet % 5 == 0
        and movement >= 10
        and type(protected) is bool,
        "unverified passage",
    )
    speed = movement // 5 if protected else movement // 10
    return ((feet // 5 + speed - 1) // speed) * 6


@lru_cache(None)
def success(mod, helped, guided):
    # Physical action only. No automatic success on a natural 20 at modifier -1.
    more = range(1, 5) if guided else (0,)
    return 1 - sum(
        (F(min(20, max(0, 19 - mod - d)), 20) ** (1 + int(helped)) for d in more), F(0)
    ) / len(more)


@lru_cache(None)
def attempts(group, method):
    require(
        method in METHODS
        and 0 < len(group) <= 4
        and all(
            len(g) == 3
            and all(type(v) is int for v in g)
            and g[1] in (0, 1)
            and g[2] in (0, 1)
            for g in group
        ),
        "unverified team",
    )
    # Favour the largest check bonus. Earlier resolution has confirmed
    # the same party can keep attempting without harm. One standing helper
    # and one distinct caster can act on the same round. If only the
    # operator or the helper can cast, give them a setup action first.
    if method == "self":
        return F(1, 20), False, False
    a = group[0]
    help_ = any(row[1] for row in group[1:])
    guide = method in ("guidance", "both") and any(row[2] for row in group)
    other = any(
        t[2] and (not help_ or any(q[1] for j, q in enumerate(group) if j and j != i))
        for i, t in enumerate(group)
        if i
    )
    first = bool(guide and not other)
    return success(a[0], help_, guide), first, method == "both"


@lru_cache(None)
def progress(group, method):
    p, setup, inside = attempts(group, method)
    # With a dedicated caster every round has a check. Otherwise pay one
    # setup action for every ten rounds. A full minute ending at the start
    # of the caster's next turn supports nine subsequent checks.
    gaps = []
    alive = F(1)
    cycle = F()
    for t in range(1, 51):
        if t <= 10:
            cycle += alive
        if not (setup and t % 10 == 1):
            alive *= 1 - p
        if inside:
            alive *= F(19, 20)
        if t in SPANS:
            gaps.append(1 - alive)
    d = 1 - (1 - p) ** (9 if setup else 10) * (F(19, 20) ** 10 if inside else 1)
    return tuple(gaps), cycle / d if d else None


def frozen(work):
    expected = defaultdict(Counter)
    for row in data(prior.PUBLIC / "beneficiaries.csv.gz"):
        if (row["setup"], row["seconds"], row["group"]) == ("spoken", "300", "safe"):
            expected[row["identity"], row["variant"], int(row["wave"])][
                int(row["mask"])
            ] += int(row["count"])
    records = {}
    seen = {}
    for f in sorted(work.glob("*.json")):
        for item in json.loads(f.read_bytes()):
            k, v, role = item["id"]
            b = item["b"]
            masks = item["masks"]
            states = item["states"]
            require(
                (k, v, b) not in records
                and b in (1, 2)
                and item["n"] == 4576
                and seen.setdefault(item["i"], (k, v)) == (k, v)
                and len(masks) == 5
                and all(
                    expected[k, v, b][(1 << j) - 1] == z for j, z in enumerate(masks)
                )
                and sum(q for g, q in states) == masks[4]
                and item["paidSeconds"] >= 6 * masks[4],
                "changed fourth release",
            )
            records[k, v, b] = (
                role,
                Counter({tuple(map(tuple, g)): q for g, q in states}),
                item["paidSeconds"],
            )
            require(
                sum(records[k, v, b][1].values()) == masks[4], "lost an active hero"
            )
    require(len(records) == 1140 and set(seen) == set(range(570)), "missing crew")
    return records


def summary(states, method):
    possible = sum(m for g, m in states.items() if progress(g, method)[1] is not None)
    full = sum(states.values())
    seconds = sum(
        (
            m * progress(g, method)[1] * 6
            for g, m in states.items()
            if progress(g, method)[1] is not None
        ),
        F(),
    )
    done = [
        sum((m * progress(g, method)[0][i] for g, m in states.items()), F())
        for i, t in enumerate(SPANS)
    ]
    require(0 <= done[0] <= done[1] <= done[2] <= possible <= full, "bad first passage")
    return full, possible, seconds, done


def tables(work):
    raw = frozen(work)
    points = {}
    published = {}
    for x in data(prior.PUBLIC / "units.csv.gz"):
        if (x["setup"], x["seconds"]) == ("spoken", "300"):
            published[x["identity"], x["variant"], int(x["wave"]), x["allocation"]] = (
                int(x["knownUnits"])
            )
    out = []
    for who, var in sorted({(a, b) for a, b, c in raw}):
        a, first, u = raw[who, var, 1]
        b, second, v = raw[who, var, 2]
        require(a == b, "identity changed")
        for batch, counts, t in (
            (1, first, u),
            (2, second, v),
            (0, first + second, u + v),
        ):
            for method in METHODS:
                total, possible, effort, met = summary(counts, method)
                row = dict(
                    identity=who,
                    variant=var,
                    role=a,
                    wave=batch,
                    method=method,
                    observed=total,
                    priorSeconds=t,
                    noPath=total - possible,
                    expectedSecondsIfPossible=float(effort / possible)
                    if possible
                    else None,
                    **{
                        f"by{6 * steps}": float(q / total) if total else None
                        for steps, q in zip(SPANS, met, strict=True)
                    },
                    rankEligible=False,
                )
                out.append(row)
                points[who, var, batch, method] = (total, *met, F(possible))
    comparisons = []
    bounds = []
    target = prior.mission_registry.current(5, "spa")
    for name in POLICY:
        final = dict(dict(target.choices)[name])["safe/Sylvarie"]
        require(final == (F(1, 16) if name == "lost" else F(3, 16)), "wrong unit price")

        def score(who, var, wave, method, at, final=final, name=name):
            before = F(published[who, var, wave, name], 48)
            n, *more = points[who, var, wave, method]
            return (before - (n - more[at]) * final) / (4576 if wave else 9152)

        for row in out:
            if row["method"] != "both":
                continue
            who, v, wave, role = (
                row[k] for k in ("identity", "variant", "wave", "role")
            )
            if (who, v) == REF:
                continue
            n = 4576 if wave else 9152
            net = F(published[who, v, wave, name] - published[*REF, wave, name], 48 * n)

            def span(a, final=final, wave=wave, n=n):
                return final * points[*a, wave, "both"][0] / n

            qp = net - span((who, v))
            high = net + span(REF)
            results = {}
            for arm in METHODS:
                for i in (0, 1, 2, 3):
                    trial = score(who, v, wave, arm, i) - score(*REF, wave, arm, i)
                    require(qp <= trial <= high, "unbounded opening")
                    if i == 3 and arm in ("self", "both"):
                        require(trial == net, "lost unlimited success")
                    results[(arm, i)] = trial
            bounds.append(
                dict(
                    identity=who,
                    variant=v,
                    role=role,
                    wave=wave,
                    policy=name,
                    assumed=float(net),
                    shrineOnlyLow=float(qp),
                    shrineOnlyHigh=float(high),
                    **{
                        f"{arm}{suffix}": float(results[arm, i])
                        for arm in METHODS
                        for i, suffix in enumerate(("6", "60", "300", "Full"))
                    },
                    rankEligible=False,
                )
            )
            if wave:
                continue
            for left, right, i in (
                ("self", "both", 0),
                ("self", "both", 1),
                ("crew", "guidance", 1),
                ("crew", "guidance", 3),
            ):
                pairs = [
                    score(k, z, wave, m, i)
                    for k, z in ((who, v), REF)
                    for m in (left, right)
                ]
                q = ledger.flow(
                    f"5/resin/{name}/{left}/{right}/{i}",
                    who,
                    v,
                    role,
                    "confirmed proceeds",
                    "Ref",
                    pairs,
                    lambda x: (x, x),
                )
                comparisons.append(q)
    history = data(frost_transit.PUBLIC / "history.csv")
    require(len(history) == 2165, "lost previous studies")
    for scope in sorted({z["scope"] for z in comparisons}):
        signs = Counter(t["known"] for t in comparisons if t["scope"] == scope)
        require(sum(signs.values()) == 569, "different population")
        history.append(dict(scope=scope, n=569, **{k: signs[k] for k in ledger.LABELS}))
    return {"trials": out, "bounds": bounds, "changes": comparisons, "history": history}


def run(work=None, out=None):
    meta = inputs()
    if out is not None:
        require(
            not out.exists()
            and all(
                not x.resolve().is_relative_to(ROOT.resolve()) for x in (out, work)
            ),
            "external only",
        )
        groups = tables(work)
        out.mkdir()
        meta["tables"] = [
            save(out, k, values, compress=k != "history")
            for k, values in groups.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print([(k, len(v)) for k, v in groups.items()])
        return
    old = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = old.pop("tables")
    require(old == meta, "input drift")
    for (file, n, h), (name, m) in zip(
        tabs,
        (
            ("trials.csv.gz", 6840),
            ("bounds.csv.gz", 3414),
            ("changes.csv.gz", 4552),
            ("history.csv", 2173),
        ),
        strict=True,
    ):
        require(
            name == file
            and n == m == len(data(PUBLIC / file))
            and h == sha((PUBLIC / file).read_bytes()),
            "release record changed",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        a, b, c, d = map(Path, sys.argv[1:5])
        prepare(a, b, c, int(sys.argv[5]))
        run(c, d)
