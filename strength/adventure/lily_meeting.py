"""New reasons to return to Ilmar and a bounded, independent door attempt.
No choice of a player-behaviour frequency is implied.
"""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from strength.adventure import lily_swap as earlier
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_entry_check as visit
else:
    import lily_entry_check as visit
team = earlier.team
old = team.earlier.original
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-meeting-20261226"
ARMS = (
    "initial",
    "seek",
    "advise",
    "disclose",
    "quiet",
    "seekTools",
    "adviseTools",
    "discloseTools",
    "privateTools",
)
TRIALS = (
    ("initial", "seek"),
    ("initial", "quiet"),
    ("seek", "disclose"),
    ("advise", "disclose"),
    ("seekTools", "adviseTools"),
    ("seekTools", "discloseTools"),
    ("adviseTools", "discloseTools"),
    ("adviseTools", "privateTools"),
    ("privateTools", "discloseTools"),
)
REF = ("Ref", "")


def source():
    earlier.run()
    return {
        "rankEligible": False,
        "rules": visit.rules(),
        "previous": sha((earlier.PUBLIC / "evidence.json").read_bytes()),
        "files": {
            q.name: sha(q.read_bytes())
            for q in (
                Path(__file__),
                HERE / "lily_witness.mjs",
                HERE / "lily_return.mjs",
                Path(visit.__file__),
            )
        },
    }


def seats():
    extra = {
        "Monk/Warrior of Mercy/XPHB",
        "Warlock/Great Old One Patron/XPHB",
        "Rogue/Soulknife/XPHB",
        "Cleric/Life Domain/XPHB",
        "Cleric/Blood Domain/TalDoreiCampaignSettingReborn",
        "Bard/College of Eloquence/TCE",
        "Ref",
    }
    core = old.old.roster.hands.lily_people.CLASSES
    return [
        i
        for i, t in enumerate(data(old.PUBLIC / "choices.csv"))
        if t["identity"] in extra or t["identity"] in core or t["role"] == "build"
    ]


def launch(people, volume, previous, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and not any(
            x.resolve().is_relative_to(ROOT.resolve())
            for x in (people, volume, previous, out)
        ),
        "new external directory",
    )
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "wrong combat",
    )
    contract = previous / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "different grants",
    )
    out.mkdir()
    hook = visit.build(out / "clock")
    team.resolver.build(out / "focus")
    ids = seats()
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_return.mjs"),
                str(volume),
                str(people / "party.json"),
                str(hook),
                str(out / "focus" / "lily_panel.mjs"),
                str(contract),
                str(out / f"{i}.json"),
                json.dumps(ids[i::n]),
            ],
            timeout=1000,
        )
        for i in range(n)
    ]
    for z in run_jobs(jobs, n):
        require(
            not z.timed_out and z.exitcode == 0 and not z.error,
            z.stderr.decode()[-400:],
        )


def amount(c, policy, *, fourth):
    require(policy in ("lost", "equal") and type(fourth) is bool, "unpriced")
    qty = old.count(c, policy)
    if not fourth:
        return qty
    require(
        0 <= c["soloSafe4"] <= c["safe"][3] and 0 <= c["soloOpen4"] <= c["open"][3],
        "not on this route",
    )
    return qty + (4 * c["soloSafe4"] + c["soloOpen4"]) * (3 if policy == "equal" else 1)


def paired(records, names, policy, fourth, x, y):
    def diff(a, b, mode, batch):
        return (
            records[*a, batch, mode][policy, fourth]
            - records[*b, batch, mode][policy, fourth]
        )

    samples = Counter()
    for a, b in combinations(names, 2):
        if a[0] == b[0] or REF in (a, b):
            continue
        samples["compared"] += 1
        start = diff(a, b, x, 0)
        finish = diff(a, b, y, 0)
        if start * finish < 0:
            samples["changed"] += 1
            if all(
                diff(a, b, x, wave) * start > 0 and diff(a, b, y, wave) * finish > 0
                for wave in (1, 2)
            ):
                samples["both"] += 1
    require(samples["compared"] == 405, "repeated variant")
    return {
        "policy": policy,
        "fourth": fourth,
        "earlier": x,
        "later": y,
        "compared": samples["compared"],
        "changed": samples["changed"],
        "both": samples["both"],
        "rankEligible": False,
    }


def tables(folder):
    trace = team.earlier.load(folder)
    require(
        len(seats()) == 30
        and set(trace) == {(i, wave) for i in seats() for wave in (1, 2)},
        "unverified sample",
    )
    baseline = {
        (t["identity"], t["variant"], int(t["wave"])): t
        for t in data(team.PUBLIC / "timing.csv.gz")
        if t["choice"] == "allThree" and t["pace"] == "cooperate"
    }
    cards = data(old.PUBLIC / "choices.csv")
    accounts = defaultdict(Counter)
    roles = {}
    for (i, batch), raw in sorted(trace.items()):
        k, v, role = raw["id"]
        require(
            [cards[i][q] for q in ("identity", "variant", "role")] == raw["id"]
            and tuple(raw["result"]) == ARMS,
            "different study",
        )
        roles[k, v] = role
        ref = baseline[k, v, batch]
        for mode, c in raw["result"].items():
            values = Counter({n: t for n, t in c.items() if type(t) is int})
            values.update(
                cleared=sum(c["safe"]), open=sum(c["open"]), allFour=c["safe"][4]
            )
            require(
                c["n"] == 4576
                and 0 <= c["met"] <= c["agreement"] <= c["n"]
                and 0 <= c["retry"] <= c["contact"] <= c["lead"] <= c["n"] - c["met"]
                and values["cleared"] + values["open"] + c["waiting"] == c["n"]
                and 0 <= c["solo"] <= c["tools"]
                and c["solo"]
                <= c["entered"]
                <= c["agreement"] + c["solo"] + c["limited"],
                "unverified pursuit",
            )
            for p in ("lost", "equal"):
                for four in (False, True):
                    values[p, four] = amount(c, p, fourth=four)
                if mode == "initial":
                    require(
                        values[p, False] == int(ref[p + "Known"]), "changed baseline"
                    )
            for b in (0, batch):
                accounts[k, v, b, mode].update(values)
        q = raw["result"]
        require(
            q["initial"]["agreement"] == q["initial"]["met"] == q["quiet"]["agreement"],
            "wrong trust",
        )
        for a in ("seek", "advise", "disclose"):
            require(
                q[a]["contact"] == q["seek"]["contact"]
                and q[a]["agreement"] == q[a + "Tools"]["agreement"]
                and q[a + "Tools"]["entered"] - q[a]["entered"]
                == q[a + "Tools"]["solo"],
                "invented second roll",
            )
        require(
            q["seek"]["agreement"]
            <= q["advise"]["agreement"]
            <= q["disclose"]["agreement"],
            "lost successful check",
        )
        other = q["privateTools"]
        require(
            other["agreement"] == q["adviseTools"]["agreement"]
            and other["limited"] + other["agreement"] == q["discloseTools"]["agreement"]
            and other["entered"] == q["discloseTools"]["entered"],
            "unverified branch",
        )
        for policy in ("lost", "equal"):
            require(
                amount(other, policy, fourth=True)
                == amount(q["discloseTools"], policy, fourth=True),
                "disclosure changed other gains",
            )
    main = []
    comparison = []
    margins = []
    for p in ("lost", "equal"):
        for extra in (False, True):
            for (k, v), role in roles.items():
                for b in (0, 1, 2):
                    for m in ARMS:
                        c = accounts[k, v, b, m]
                        ctrl = accounts[*REF, b, m]
                        den = 48 * c["n"]
                        own = c[p, extra]
                        main.append(
                            dict(
                                identity=k,
                                variant=v,
                                role=role,
                                wave=b,
                                method=m,
                                policy=p,
                                fourth=extra,
                                **{f: j for f, j in c.items() if type(f) is str},
                                units=own,
                                ref=ctrl[p, extra],
                                gap=F(own - ctrl[p, extra], den),
                                rankEligible=False,
                            )
                        )
            for x, y in TRIALS:
                comparison.append(paired(accounts, roles, p, extra, x, y))
                for (k, v), role in roles.items():
                    if (k, v) == REF:
                        continue
                    vals = [
                        F(accounts[*actor, 0, m][p, extra], 48 * 9152)
                        for actor in ((k, v), REF)
                        for m in (x, y)
                    ]
                    margins.append(
                        team.ledger.flow(
                            f"5/ilmar/{p}/{int(extra)}/{x}/{y}",
                            k,
                            v,
                            role,
                            p,
                            "Ref",
                            vals,
                            lambda z: (z, z),
                        )
                    )
    log = data(team.PUBLIC / "history.csv")
    require(len(log) == 2201, "history mismatch")
    for s in sorted({q["scope"] for q in margins}):
        signs = Counter(q["known"] for q in margins if q["scope"] == s)
        require(sum(signs.values()) == 29, "missing roster")
        log.append(dict(scope=s, n=29, **{t: signs[t] for t in team.ledger.LABELS}))
    return {"results": main, "order": comparison, "changes": margins, "history": log}


def run(work=None, out=None):
    info = source()
    if out is not None:
        require(
            not out.exists()
            and all(
                not q.resolve().is_relative_to(ROOT.resolve()) for q in (work, out)
            ),
            "outside project only",
        )
        groups = tables(work)
        out.mkdir()
        info["tables"] = [
            team.save(out, k, v, compress=k in ("results", "changes"))
            for k, v in groups.items()
        ]
        (out / "evidence.json").write_bytes(encode(info))
        print([(k, len(t)) for k, t in groups.items()])
        return
    prior = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables_ = prior.pop("tables")
    require(info == prior, "review changed inputs")
    for (f, n, h), (file, count) in zip(
        tables_,
        (
            ("results.csv.gz", 3240),
            ("order.csv", 36),
            ("changes.csv.gz", 1044),
            ("history.csv", 2237),
        ),
        strict=True,
    ):
        require(
            file == f
            and count == n == len(data(PUBLIC / f))
            and sha((PUBLIC / f).read_bytes()) == h,
            "results changed",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        people, vol, prior, work, out = map(Path, sys.argv[1:6])
        launch(people, vol, prior, work, int(sys.argv[6]))
        run(work, out)
