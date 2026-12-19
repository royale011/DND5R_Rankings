"""2B negative inventory control. Only withhold the evaluated wizard's Clairvoyance focus."""

from pathlib import Path
from copy import deepcopy
import json, sys, subprocess, gzip
from strength.adventure import career_replay as trial
from strength.storage import ROOT
from strength.physical_workers import Job, run_jobs
from book_runs import LANG
from module_runs import SEEDS


def one(parent, k):
    s = parent / "study"
    record = json.loads((s / "in" / f"{k}.json").read_bytes())
    plan = json.loads((s / "variants" / f"{k}.json").read_bytes())
    l = record["level"]
    data = json.loads(gzip.decompress((parent / f"{l}.gz").read_bytes()))
    engine = parent / "engines" / data["engines"]["named"] / "no-focus.mjs"
    b = data["base"]
    jobs = trial.jobs(b, True)[4:8]
    b.update(jobs=jobs + [dict(j, seed=SEEDS[i % 2], samples=512) for i, j in enumerate(jobs)], samples=256)
    b["identities"]["candidate"] = record["identity"]
    b["profiles"].append(None)
    spells = json.loads((s / "spells.json").read_bytes())
    out = []
    for initial in json.loads((s / "record" / f"{k}.json").read_bytes()):
        label = initial["label"]
        p = deepcopy(record["profile"])
        p.update(trackPanel=True)
        if label != "original":
            if not plan["unused"]:
                p["known"].remove(LANG)
            p["known"] = sorted(p["known"] + [label])
            p["ritual"] = sorted(set(p["ritual"]) | {LANG})
        assert trial.sha(p) == initial["profile"]
        for n in p["known"] + p["ritual"]:
            if n not in b["world"]["spells"]:
                b["world"]["spells"][n] = spells[n]
        assert b["world"]["spells"]["Clairvoyance"]["material"]["cost"] == 10000
        b["profiles"][-1] = p
        old = initial["results"][4:8] + initial["results"][24:28]
        raw = subprocess.run(
            ["node", "--v8-pool-size=1", str(engine)],
            input=trial.encode(b),
            capture_output=True,
            timeout=150,
        )
        if raw.returncode:
            raise ValueError(raw.stderr[-800:])
        vals = []
        for saved, j, r in zip(old, b["jobs"], json.loads(raw.stdout), strict=True):
            assert (
                r["seed"] == j["seed"] == saved["seed"]
                and j["team"] == saved["team"]
                and j["task"] == saved["task"] == 6
            )
            assert r["samples"] == saved["samples"] and r["seats"]["reference"]["mean"][0] == saved["ref"]
            a = r["seats"]["candidate"]
            paid = {k[4:]: v for k, v in a["costs"].items() if k.startswith("use/")}
            assert not any(z.startswith("Clairvoyance/") for z in paid)
            vals.append(dict(saved, own=a["mean"][0], paid=paid))
        out.append(dict(index=k, label=label, results=vals, replayed=True))
    (parent / "focus" / f"{k}.json").write_bytes(trial.encode(out))


def start(parent, n):
    folder = parent / "focus"
    folder.mkdir()
    data = json.loads((parent / "plan.json").read_bytes())
    home = parent / "engines" / data["engines"]["named"]
    source = (home / "counter.mjs").read_text()
    hook = """const focusCan = Actor.prototype.can;
Actor.prototype.can=function(name,...args){
  if(name==='Clairvoyance'&&this.p.trackPanel)return null;
  return focusCan.call(this,name,...args);
};
"""
    anchor = "const supplied=JSON.parse"
    assert source.count(anchor) == 1
    (home / "no-focus.mjs").write_text(source.replace(anchor, hook + anchor))
    with gzip.open(parent / "books.json.gz") as f:
        ks = sorted({x["index"] for x in json.load(f) if x["l"] >= 5})
    queue = [
        Job(str(k), (sys.executable, "-B", __file__, str(parent), "one", str(k)), timeout=600) for k in ks
    ]
    for r in run_jobs(queue, n):
        if r.error or r.exitcode or r.timed_out:
            raise ValueError((r.key, r.error, r.stderr.decode("utf8", "replace")[-800:]))
    result = [row for k in ks for row in json.loads((folder / f"{k}.json").read_bytes())]
    (parent / "focus.json.gz").write_bytes(gzip.compress(trial.encode(result), mtime=0))
    print(len(result), sum(r["replayed"] for r in result))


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
