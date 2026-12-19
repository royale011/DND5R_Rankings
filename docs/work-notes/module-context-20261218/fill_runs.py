"""Fill EVERY ordinary vacancy first, then test one constant preparation policy."""

import gzip, json, sys, subprocess
from pathlib import Path
from copy import deepcopy
from strength.adventure import career_replay as trial, career_wizard as book
from strength.storage import ROOT
from strength.physical_workers import Job, run_jobs
from book_runs import LANG, MISSILE
from module_runs import SEEDS

ORDERS = {"lock": ("Knock", "Arcane Eye"), "eye": ("Arcane Eye", "Knock")}


def one(parent, k):
    s = parent / "study"
    r = json.loads((s / "in" / f"{k}.json").read_bytes())
    q = json.loads((s / "variants" / f"{k}.json").read_bytes())
    assert q["unused"] > 0
    known = list(map(json.loads, (book.ARCHIVE / "options.jsonl").read_bytes().splitlines()))
    (entry,) = [
        z
        for z in known
        if (z["identity"], z["level"], z["family"]) == (r["identity"], r["level"], r["family"])
    ]
    journals = {
        x["sha256"]: x["path"]["journal"]
        for x in json.loads((book.ARCHIVE / "books.json").read_bytes())["books"]
    }
    common = set.intersection(
        *[
            {
                n
                for e in journals[h["journal"]]
                if e["level"] <= r["level"]
                for n in e["class"] + e["school"]
            }
            for h in entry["histories"]
        ]
    )
    data = json.loads(gzip.decompress((parent / f"{r['level']}.gz").read_bytes()))
    engine = parent / "engines" / data["engines"]["named"] / "counter.mjs"
    spec = data["base"]
    jobs = trial.jobs(spec, True)
    spec.update(
        jobs=jobs[:20]
        + [dict(j, seed=SEEDS[i % 2], samples=512) for i, j in enumerate(jobs[:20])]
        + jobs[20:],
        samples=256,
    )
    spec["identities"]["candidate"] = r["identity"]
    spec["profiles"].append(None)
    spells = json.loads((s / "spells.json").read_bytes())
    cases = {}
    for order, priority in ORDERS.items():
        extra = sorted(
            [n for n in priority if n in common and n not in r["profile"]["known"]][: q["unused"]]
        )
        assert len(extra) == q["unused"]
        for variant in (("original", MISSILE) if q["sheet"] == "侦察卡" else ("original",)):
            p = deepcopy(r["profile"])
            p.update(trackPanel=True)
            p["known"] = sorted(p["known"] + extra)
            if variant == MISSILE:
                assert {MISSILE, LANG} <= common and MISSILE not in p["known"]
                p["known"].remove(LANG)
                p["known"] = sorted(p["known"] + [MISSILE])
                p["ritual"] = sorted(set(p["ritual"]) | {LANG})
            for h in entry["histories"]:
                ordinary = set(h["ordinary"]) | set(extra)
                if variant == MISSILE:
                    ordinary.remove(LANG)
                    ordinary.add(MISSILE)
                assert len(ordinary) == h["capacity"] and ordinary <= set(p["known"]) and ordinary <= common
            address = trial.sha(p)
            if address in cases:
                cases[address]["orders"].append(order)
                continue
            for n in p["known"] + p["ritual"]:
                if n not in spec["world"]["spells"]:
                    spec["world"]["spells"][n] = spells[n]
            spec["profiles"][-1] = p
            raw = subprocess.run(
                ["node", "--v8-pool-size=1", str(engine)],
                input=trial.encode(spec),
                capture_output=True,
                timeout=200,
            )
            if raw.returncode:
                raise ValueError(raw.stderr[-800:])
            results = []
            for j, z in zip(spec["jobs"], json.loads(raw.stdout), strict=True):
                assert z["seed"] == j["seed"] and z["samples"] == j.get("samples", 256)
                values = [z["seats"][seat]["mean"][0] for seat in j["seats"]]
                uses = {
                    k[4:]: v for k, v in z["seats"]["candidate"]["costs"].items() if k.startswith("use/")
                }
                results.append([values, uses])
            cases[address] = dict(
                index=k,
                level=r["level"],
                orders=[order],
                label=variant,
                extra=extra,
                results=results,
                profile=address,
            )
    (parent / "filled" / f"{k}.json").write_bytes(trial.encode(list(cases.values())))


def start(parent, n):
    out = parent / "filled"
    out.mkdir()
    with gzip.open(parent / "books.json.gz") as f:
        ks = [x["index"] for x in json.load(f) if x["label"] == "original" and x["empty"]]
    assert len(ks) == len(set(ks)) == 113
    queue = [
        Job(str(k), (sys.executable, "-B", __file__, str(parent), "one", str(k)), timeout=780) for k in ks
    ]
    for r in run_jobs(queue, n):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key, r.error, r.stderr.decode("utf8", "replace")[-1000:]))
    rows = [x for k in ks for x in json.loads((out / f"{k}.json").read_bytes())]
    (parent / "filled.json.gz").write_bytes(gzip.compress(trial.encode(rows), mtime=0))
    print(len(rows), sum(len(x["orders"]) for x in rows))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    parent = Path(sys.argv[1]).resolve()
    if parent.is_relative_to(ROOT):
        raise ValueError("use external module_runs folder")
    if sys.argv[2] == "one":
        one(parent, int(sys.argv[3]))
    else:
        start(parent, int(sys.argv[2]))
