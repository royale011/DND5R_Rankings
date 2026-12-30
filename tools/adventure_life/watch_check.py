"""Reconcile the first-turn Shield expiry and retain corrected branch inputs."""

import gzip
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from check_contact import audit_post

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def rows(base, k, j):
    return json.loads(gzip.decompress((base / k / f"{j}.gz").read_bytes()))


def compare():
    home = Path(os.environ["LC"])
    work = Path(os.environ["WATCH_WORK"])
    metrics = defaultdict(Counter)
    changes = defaultdict(Counter)
    examples = []
    inputs = {}
    errors = Counter()
    firsts = {}
    for mode, root in [
        ("ranged", home),
        ("close", home / "history-first" / "near-travel"),
    ]:
        stamps = []
        for j in range(572):
            source = rows(root, "road-2", j)["rows"]
            trail = rows(root, "to-entrance-3", j)
            look = rows(root, "scouting-2", j)
            earlier = rows(root, "shots-2", j)
            corrected = rows(work / "expiry", mode, j)
            stamps.append([j, digest(corrected)])
            for i, (x, leg, s, old, new) in enumerate(
                zip(source, trail, look, earlier, corrected, strict=True)
            ):
                key = mode, x["edition"], x["ruler"], x["role"]
                m = changes[key]
                m["starts"] += 1
                before = old["result"]
                after = new["result"]
                current = audit_post(x, leg, s, after)
                metrics[key].update(current)
                if after["stop"] != "turn-two":
                    require(new == old, "earlier departure changed")
                    continue
                a = Counter(b[1] for b in before["bills"] if b[3] == "Shield")
                b = Counter(b[1] for b in after["bills"] if b[3] == "Shield")
                m["prevShield"] += sum(a.values())
                m["newShield"] += sum(b.values())
                require(max(b.values(), default=0) <= 2, "more reactions than turns")
                m["twice"] += int(2 in b.values())
                if old == new:
                    continue
                require(
                    before["entry"] == after["entry"]
                    and before["before"] == after["before"]
                    and before["at"] == after["at"],
                    "changed opener",
                )
                m["changed"] += 1
                m["slots"] += int(
                    [v[6] for v in before["after"]] != [v[6] for v in after["after"]]
                )
                for k, n in (("health", 1), ("fatal", 2)):
                    m[k] += int(
                        [v[n] for v in before["after"]]
                        != [v[n] for v in after["after"]]
                    )
                m["down"] += int(
                    [bool(v[1]) for v in before["after"]]
                    != [bool(v[1]) for v in after["after"]]
                )
                pos = {q[0]: i for i, q in enumerate(before["entry"])}
                first = next(
                    ((o, n) for o, n in zip(before["logs"], after["logs"]) if o != n),
                    None,
                )
                if first:
                    o, n = first
                    require(
                        o[:3] == n[:3] and o[2] == "attack" and o[3][:6] == n[3][:6],
                        "changed target or roll before expiry",
                    )
                    atk = o[1]
                    who = o[3][0]
                    require(
                        pos[who] < pos[atk] and who in a and not o[3][6] and n[3][6],
                        "no earlier shield",
                    )
                else:
                    m["paymentOnly"] += 1
                    require(
                        before["logs"] == after["logs"] and sum((b - a).values()) == 1,
                        "unchanged attacks",
                    )
                    (who,) = (b - a).keys()
                    o = n = next(
                        v
                        for v in before["logs"]
                        if v[2] == "attack"
                        and v[3][0] == who
                        and pos[v[1]] > pos[who]
                        and v[3][6]
                    )
                    atk = o[1]
                    require(
                        a[who] == 1
                        and b[who] == 2
                        and o[3][7]
                        and o[3][4] >= o[3][5] + 5,
                        "unproved payment difference",
                    )
                try:
                    audit_post(x, leg, s, before)
                except ValueError as e:
                    errors[str(e)] += 1
                else:
                    raise AssertionError("old receipt accepted")
                examples.append(
                    [list(key), j, i, who, atk, digest(before), digest(after)]
                )
                firsts.setdefault(
                    mode,
                    dict(
                        index=j, item=i, before=o, after=n, initiative=before["entry"]
                    ),
                )
        archive = json.loads((work / "expiry" / mode / "complete.json").read_text())
        require(archive["signature"] == digest(stamps), "untrusted batch")
        inputs[mode] = archive["signature"]
    # Current replays agree with each other. Old inputs must reproduce the
    # full known set of invalid pre-turn Shield effects.
    require(len(examples) == sum(errors.values()), "unchecked older cases")
    if examples:
        require(
            len(examples) == 34 and len({r[1] for r in examples}) == 5,
            "unexpected historical differences",
        )
    print(len(examples), errors, flush=True)
    for k, v in changes.items():
        if k[1] == "XMM" and k[2] == "square":
            print(k, v, metrics[k])
    doc = dict(
        eligible=False,
        oldRejected=errors,
        methods=inputs,
        summary=[[*k, v, metrics[k]] for k, v in changes.items()],
        first=firsts,
        compare=digest(examples),
    )
    (work / "expiry.json").write_bytes(encode(doc))
    (work / "expired-cases.json").write_bytes(encode(examples))


if __name__ == "__main__":
    compare()
