"""Fixed, no-briefing preparation test on existing Wizard journals. Run after module_runs.py."""

from pathlib import Path
from copy import deepcopy
import json, sys, subprocess, gzip
from strength.adventure import career_replay as trial, career_wizard as book, inputs
from strength.storage import ROOT
from strength.physical_workers import Job, run_jobs
from module_runs import SEEDS

LANG = "Comprehend Languages"
MISSILE = "Magic Missile"
ARCHIVE = ROOT / "docs/work-notes/wizard-options-20261218"


def one(parent, k):
    s = parent / "study"
    record = json.loads((s / "in" / f"{k}.json").read_bytes())
    plan = json.loads((s / "variants" / f"{k}.json").read_bytes())
    l = record["level"]
    data = json.loads(gzip.decompress((parent / f"{l}.gz").read_bytes()))
    engine = parent / "engines" / data["engines"]["named"] / "counter.mjs"
    b = data["base"]
    jobs = trial.jobs(b, True)[:20]
    b.update(jobs=jobs + [dict(j, seed=SEEDS[i % 2], samples=512) for i, j in enumerate(jobs)], samples=256)
    b["identities"]["candidate"] = record["identity"]
    b["profiles"].append(None)
    spells = json.loads((s / "spells.json").read_bytes())
    out = []
    for label in plan["options"]:
        p = deepcopy(record["profile"])
        p.update(trackPanel=True)
        if label != "original":
            assert LANG in p["known"] and label not in p["known"] and LANG not in p["free"]
            before = len(p["known"])
            if not plan["unused"]:
                p["known"].remove(LANG)
            p["known"] = sorted(p["known"] + [label])
            assert len(p["known"]) == before + plan["unused"]
            # Remains in this book, but unprepared ritual needs time and possession of the book.
            p["ritual"] = sorted(set(p["ritual"]) | {LANG})
        for n in p["known"] + p["ritual"]:
            if n not in b["world"]["spells"]:
                b["world"]["spells"][n] = spells[n]
        b["profiles"][-1] = p
        raw = subprocess.run(
            ["node", "--v8-pool-size=1", str(engine)],
            input=trial.encode(b),
            capture_output=True,
            timeout=200,
        )
        if raw.returncode:
            raise ValueError(raw.stderr[-800:])
        vals = []
        for j, r in zip(b["jobs"], json.loads(raw.stdout), strict=True):
            assert r["seed"] == j["seed"] and r["samples"] == j.get("samples", 256)
            a = r["seats"]["candidate"]
            z = r["seats"]["reference"]
            paid = {k[4:]: v for k, v in a["costs"].items() if k.startswith("use/")}
            vals.append(
                dict(
                    samples=r["samples"],
                    seed=j["seed"],
                    task=j["task"],
                    team=j["team"],
                    own=a["mean"][0],
                    ref=z["mean"][0],
                    paid=paid,
                )
            )
        if label == "original":
            assert [x["own"] for x in vals[:20]] == plan["previous"]
        out.append(
            dict(
                index=k,
                who=record["identity"],
                l=l,
                sheet=plan["sheet"],
                share=record["share"],
                empty=plan["unused"],
                label=label,
                profile=trial.sha(p),
                results=vals,
            )
        )
    (s / "record" / f"{k}.json").write_bytes(trial.encode(out))


def start(parent, n):
    s = parent / "study"
    for d in (s, s / "in", s / "variants", s / "record"):
        d.mkdir()
    book.assemble(parent, s)
    (s / "spells.json").write_bytes(
        trial.encode(inputs.produce("Wizard/Abjurer/XPHB", 10)["world"]["spells"])
    )
    keys = json.loads((book.ARCHIVE / "books.json").read_bytes())["books"]
    journals = {x["sha256"]: x["path"]["journal"] for x in keys}
    with gzip.open(ARCHIVE / "observations.json.gz") as f:
        orig = {x["index"]: x for x in json.load(f) if not x["added"]}
    by_id = {
        (x["identity"], x["level"], x["family"]): x
        for x in map(json.loads, (book.ARCHIVE / "options.jsonl").read_bytes().splitlines())
    }
    opt = []
    for k, x in orig.items():
        l = x["level"]
        if l > 10:
            continue
        packet = json.loads((s / "in" / f"{k}.json").read_bytes())
        assert trial.sha(packet["profile"]) == x["profile"]
        row = by_id[x["identity"], l, x["family"]]
        (sheet,) = {h["sheet"] for h in row["histories"]}
        (unused,) = {h["unused"] for h in row["histories"]}
        options = ["original"]
        if sheet == "侦察卡":
            assert unused in (0, 1)
            for h in row["histories"]:
                assert LANG in h["ordinary"] and len(h["ordinary"]) + unused == h["capacity"]
            common = set.intersection(
                *[
                    {n for e in journals[h["journal"]] if e["level"] <= l for n in e["class"] + e["school"]}
                    for h in row["histories"]
                ]
            )
            assert {LANG, MISSILE} <= common
            options.append(MISSILE)
            if l >= 5:
                for name in ("Fireball", "Web"):
                    if name in common and name not in packet["profile"]["known"]:
                        options.append(name)
        record = dict(sheet=sheet, options=options, unused=unused, previous=x["values"][:20])
        (s / "variants" / f"{k}.json").write_bytes(trial.encode(record))
        opt.append(k)

    def path(k):
        return s / "record" / f"{k}.json"

    tasks = [
        Job(str(k), (sys.executable, "-B", __file__, str(parent), "one", str(k)), timeout=680) for k in opt
    ]
    for i, r in enumerate(run_jobs(tasks, n)):
        if r.error or r.exitcode or r.timed_out:
            raise ValueError((r.key, r.error, r.stderr.decode("utf8", "replace")[-800:]))
        if not i % 40:
            print(i, len(tasks), flush=True)
    result = [row for k in opt for row in json.loads(path(k).read_bytes())]
    (parent / "books.json.gz").write_bytes(gzip.compress(trial.encode(result), mtime=0))
    print(len(opt), len(result))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    parent = Path(sys.argv[1]).resolve()
    if parent.is_relative_to(ROOT):
        raise ValueError("use the external module_runs folder")
    if sys.argv[2] == "one":
        one(parent, int(sys.argv[3]))
    else:
        start(parent, int(sys.argv[2]))
