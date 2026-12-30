"""Check the high entry rate against the exact per-attempt dice distribution."""

import json
import subprocess
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import sqrt
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_help_check as trace
else:
    import lily_help_check as trace

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-door-audit-20261227"


@lru_cache(maxsize=512)
def lines(tag, bonus, adv, cast, boost, once, owner):
    require(
        tag in ("Athletics", "Tools", "noAttempt")
        and type(bonus) is int
        and all(n in (0, 1) for n in (adv, cast, once, owner))
        and boost in (0, 8, 10)
        and (not once or boost == 8),
        "unverified dice",
    )
    if tag == "noAttempt":
        return F(0), F(0), F(0)
    # A max of two independent d20 has 2a-1 outcomes with maximum a.
    # A gift is consumed even when the total is still too low. Failed
    # personal boosts remain available. A successful roll ends this branch.
    first, more = (
        one(bonus, adv, cast, side) for side in (boost, 0 if once else boost)
    )
    return first, (1 - first) * more, (1 - first) * (1 - more) * more


def one(bonus, adv, cast, side):
    count = 0
    for a, b, c in product(
        range(1, 21),
        range(1, 5) if cast else (0,),
        range(1, side + 1) if side else (0,),
    ):
        if a + b + c + bonus >= 15:
            count += 2 * a - 1 if adv else 1
    return F(count, (400 if adv else 20) * (4 if cast else 1) * (side or 1))


def tables(file):
    group = trace.gifts.group()
    roster = trace.prior.identities()[0]
    earlier = {
        (q["identity"], q["variant"], int(q["batch"]), q["support"]): q
        for q in data(trace.PUBLIC / "account.csv.gz")
        if q["mode"] == "square" and q["support"] in ("pool", "repeat")
    }
    events = []
    index = {}
    used = set()
    for i, b, key, counts in sorted(json.loads(file.read_bytes())):
        require(
            i in group and b in (1, 2) and (i, b, *key) not in used,
            "unrecognized worker",
        )
        used.add((i, b, *key))
        who = roster[i]
        name = who["identity"], who["variant"]
        n, p1, p2, p3, blocked, paid = counts
        require(
            n == p1 + p2 + p3 + blocked
            and (
                paid == 0
                if key[0] == "noAttempt"
                else paid == p1 + 2 * p2 + 3 * (p3 + blocked)
            )
            and all(type(x) is int and x >= 0 for x in counts),
            "reused attempt",
        )
        probabilities = lines(*key)
        q = sum(probabilities)
        for wave in (0, b):
            score = index.setdefault((*name, wave), Counter())
            score.update(
                n=n,
                first=p1,
                passed=p1 + p2 + p3,
                tries=paid,
                denied=blocked,
                noCheck=n if key[0] == "noAttempt" else 0,
                expectation=n * q,
                firstExpectation=n * probabilities[0],
                variance=n * q * (1 - q),
            )
        events.append(
            {
                "identity": name[0],
                "variant": name[1],
                "batch": b,
                "action": key[0],
                "bonus": key[1],
                "advantage": key[2],
                "guidance": key[3],
                "boost": key[4],
                "oneUse": key[5],
                "own": key[6],
                "n": n,
                "first": p1,
                "second": p2,
                "third": p3,
                "denied": blocked,
                "checks": paid,
                "p1": probabilities[0],
                "p2": probabilities[1],
                "p3": probabilities[2],
                "rankEligible": False,
            }
        )
    rows = []
    for (n, v, b), s in sorted(index.items()):
        old = earlier[n, v, b, "repeat"]
        require(
            s["first"]
            == int(earlier[n, v, b, "pool"]["entered"])
            == int(old["firstTry"])
            and s["passed"] == int(old["entered"])
            and s["n"] == int(old["n"])
            and s["tries"] == int(old["checks"])
            and s["n"] - s["noCheck"] == int(old["door"]),
            "different entry",
        )
        rows.append(
            dict(
                identity=n,
                variant=v,
                batch=b,
                **s,
                deviation=float(s["passed"] - s["expectation"]),
                conditionalSD=sqrt(s["variance"]),
                rankEligible=False,
            )
        )
    require(len(rows) == 42, "missing work")
    return {"plans": events, "compare": rows}


def meta():
    trace.verify()
    return {
        "rankEligible": False,
        "prior": sha((trace.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), HERE / "lily_lock_chance.mjs")
        },
    }


def publish(file, out):
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (file, out)),
        "external paths",
    )
    m = meta()
    groups = tables(file)
    out.mkdir()
    m["tables"] = [save(out, k, v, compress=k == "plans") for k, v in groups.items()]
    (out / "evidence.json").write_bytes(encode(m))
    print([len(v) for v in groups.values()])


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    labels = m.pop("tables")
    require(
        m == meta()
        and len(labels) == 2
        and [k for k, n, h in labels] == ["plans.csv.gz", "compare.csv"],
        "different audit",
    )
    for name, n, h in labels:
        require(
            n > 0
            and n == len(data(PUBLIC / name))
            and sha((PUBLIC / name).read_bytes()) == h,
            "not verified",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        require(
            not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()),
            "external paths",
        )
        game, driver = trace.gifts.prepare(work)
        file = work / "doors.json"
        subprocess.run(
            [
                "node",
                str(HERE / "lily_lock_chance.mjs"),
                str(volume),
                str(people / "party.json"),
                str(game),
                str(doses / "contracts"),
                json.dumps(trace.gifts.group()),
                str(file),
            ],
            check=True,
        )
        publish(file, out)
