"""Make a self-contained, auditable hand-off. Never expose future rolls to a controller."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import raiders_check
from . import town_watch as watch
from .chain_catalog import require
from .validation import digest, encode

HEROES = raiders_check.NAMES
FOLK = raiders_check.RESIDENTS
BEARERS = HEROES + FOLK


def snapshot(r, x):
    require(
        digest(x) == r["trace"] and x["tape"] == r["actionStamp"], "different episode"
    )
    require(
        int(r["at"]) == x["now"]
        and x["alive"] == list(filter(None, r["standing"].split(","))),
        "lost contact",
    )
    triggers = []
    for k, v in x["words"]:
        if k[4] == "recovery" and k[5] in BEARERS:
            require(
                len(v) == 1 and k[0] == "turn" and k[3] == k[-1] == 0, "unscoped clock"
            )
            triggers.append([k[5], k[1], k[2], v[0]])
    care = []
    for v in x["events"]:
        if v["action"] not in (
            "Healing Word",
            "Cure Wounds",
            "Spare the Dying",
            "aid-check",
            "aid-lift",
            "aid-set-down",
            "Aid",
        ):
            continue
        care.append(
            {
                k: v[k]
                for k in (
                    "at",
                    "action",
                    "id",
                    "actorId",
                    "target",
                    "rank",
                    "restored",
                    "changes",
                    "grant",
                    "reason",
                    "expires",
                )
                if k in v
            }
        )
    stats = {
        k: x[k]
        for k in (
            "loc",
            "endHP",
            "end",
            "arriving",
            "localVitals",
            "now",
            "finished",
            "alive",
            "paid",
            "field",
            "round",
        )
    }
    stats["start"] = x["begin"]["team"]
    stats["care"] = care
    stats["triggers"] = triggers
    stats["used"] = sum(sum(t[7]) for t in stats["start"]) - sum(
        sum(t[7]) for t in x["end"]
    )
    remaining = {t[0]: list(t[7]) for t in stats["start"]}
    for at, seat, fees in stats["paid"]:
        for who, spell, level in fees:
            if not level:
                continue
            pool = remaining[who]
            require(0 < level <= len(pool) and pool[level - 1] >= 1, "overspent")
            pool[level - 1] -= 1
    require(all(remaining[s[0]] == s[7] for s in stats["end"]), "missing payment")
    return stats


def original(raw, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    table, queries, _ = watch.population(raw)
    groups = {}
    for r in table:
        if r["trial"] == "previous":
            continue  # historical observation cut short
        stage, policy = watch.reference(r)
        q = queries[watch.task_id(r)]
        file = raw / stage / "results" / r["program"] / (digest(q) + ".gz")
        groups.setdefault(file, []).append((r, q, policy))
    rows = {}
    for i, (file, group) in enumerate(groups.items()):
        block = json.loads(gzip.decompress(file.read_bytes()))
        for r, q, policy in group:
            require(
                block["input"] == q and block["rankEligible"] is False,
                "unverified episode",
            )
            if r["trace"] not in rows:
                rows[r["trace"]] = snapshot(r, block["choices"][policy])
        if not i % 128:
            print(i, len(groups), flush=True)
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("xb") as output:
        output.write(gzip.compress(encode(rows), compresslevel=3, mtime=0))
    print("combat recordings", len(rows))


def handoff(raw, work, partial=False):
    table, _queries, plan = watch.population(raw)
    base = json.loads(gzip.decompress((work / "openings.gz").read_bytes()))
    observed = {}
    for name, item in plan.items():
        if partial and not watch.path(raw, work / "watch", name, item).exists():
            continue
        x, last = watch.readout(raw, work / "watch", name, item)
        record = base[item[1]["trace"]]
        require(
            snapshot(item[1], x | ({"last": last} if item[2] == "s5" else {}))
            == record,
            "new state",
        )
        squad = {i: z for i, z in enumerate(HEROES)}
        squad.update({i: v[0] for i, v in enumerate(x["field"], 16) if v[0] in FOLK})
        times = {
            squad[v["seat"]]: v["at"] % 6
            for v in x["turnLedger"][-1]["turns"]
            if v["phase"] == "turn" and v["seat"] in squad
        }
        observed[name] = last | {"phases": times}
    for r in table:
        if r["trial"] == "previous":
            continue
        name = watch.key(r)
        state = base[r["trace"]]
        if watch.eligible(r):
            if partial and name not in observed:
                continue
            other = base[plan[name][1]["trace"]]
            require(other == state, "same tape, different state")
            end = observed[name]
        else:
            end = None
        yield r, state, end


if __name__ == "__main__":
    original(Path(sys.argv[1]), Path(sys.argv[2]))
