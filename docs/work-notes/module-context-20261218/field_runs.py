"""Re-evaluate the 22% field component for the same 200 scout cards. Keep controls paired."""

import gzip, json, sys, subprocess
from pathlib import Path
from strength.adventure import career_replay as trial
from strength.storage import ROOT
from strength.physical_workers import Job, run_jobs
from book_runs import LANG, MISSILE


def one(parent, k):
    s = parent / "study"
    r = json.loads((s / "in" / f"{k}.json").read_bytes())
    q = json.loads((s / "variants" / f"{k}.json").read_bytes())
    assert q["sheet"] == "侦察卡"
    stamps = {x["label"]: x["profile"] for x in json.loads((s / "record" / f"{k}.json").read_bytes())}
    data = json.loads(gzip.decompress((parent / f"{r['level']}.gz").read_bytes()))
    engine = parent / "engines" / data["engines"]["named"] / "counter.mjs"
    b = data["base"]
    b.update(jobs=trial.jobs(b, True)[20:], samples=256)
    b["identities"]["candidate"] = r["identity"]
    p = r["profile"]
    p.update(trackPanel=True)
    if not q["unused"]:
        p["known"].remove(LANG)
    p["known"] = sorted(p["known"] + [MISSILE])
    p["ritual"] = sorted(set(p["ritual"]) | {LANG})
    assert trial.sha(p) == stamps[MISSILE]
    b["profiles"].append(p)
    spells = json.loads((s / "spells.json").read_bytes())
    for n in p["known"] + p["ritual"]:
        if n not in b["world"]["spells"]:
            b["world"]["spells"][n] = spells[n]
    raw = subprocess.run(
        ["node", "--v8-pool-size=1", str(engine)], input=trial.encode(b), capture_output=True, timeout=200
    )
    if raw.returncode:
        raise ValueError(raw.stderr[-800:])
    values = []
    payments = []
    for j, z in zip(b["jobs"], json.loads(raw.stdout), strict=True):
        assert z["seed"] == j["seed"] and z["samples"] == 256
        values.append([z["seats"][a]["mean"][0] for a in ("candidate", "reference", "bard")])
        payments.append(
            {k[4:]: v for k, v in z["seats"]["candidate"]["costs"].items() if k.startswith("use/")}
        )
    (parent / "field" / f"{k}.json").write_bytes(
        trial.encode(dict(index=k, level=r["level"], values=values, paid=payments, profile=trial.sha(p)))
    )


def start(parent, n):
    out = parent / "field"
    out.mkdir()
    with gzip.open(parent / "books.json.gz") as f:
        ks = [x["index"] for x in json.load(f) if x["label"] == MISSILE]
    assert len(ks) == len(set(ks)) == 200
    queue = [
        Job(str(k), (sys.executable, "-B", __file__, str(parent), "one", str(k)), timeout=480) for k in ks
    ]
    for r in run_jobs(queue, n):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key, r.error, r.stderr.decode("utf8", "replace")[-1000:]))
    rows = [json.loads((out / f"{k}.json").read_bytes()) for k in ks]
    (parent / "field.json.gz").write_bytes(gzip.compress(trial.encode(rows), mtime=0))
    print(len(rows))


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
