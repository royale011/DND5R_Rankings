"""Per-action time versus retaining concentration in the interrupted wing.
Re-run all routes; target earlier apparent losses only as a separate check.
"""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_recheck as original
from strength.adventure import lily_spot as spot
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-pacing-20261226"
BASE = original.METHODS[0]
FULL = original.METHODS[-1]
TACTICS = ("repeat", "sustain", "cooperate")
HANDS = (BASE, FULL)
REF = original.REF


def sources():
    original.verify()
    return {
        "rankEligible": False,
        "previous": sha((original.PUBLIC / "evidence.json").read_bytes()),
        "inputs": spot.pins(),
        "files": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(spot.__file__),
                HERE / "lily_pacing.mjs",
                HERE / "lily_tricks.mjs",
            )
        },
    }


def sample():
    keys = {
        (v["identity"], v["variant"])
        for v in data(original.PUBLIC / "changes.csv.gz")
        if v["scope"].startswith("5/tricks/allThree/")
        and (F(v["change"]) < 0 or v["crossed"] == "True")
    }
    lesson = {
        "Ref",
        "Cleric",
        "Druid",
        "Wizard",
        "Paladin",
        "Artificer",
        "Rogue",
        "Cleric/Life Domain/XPHB",
        "Cleric/Blood Domain/TalDoreiCampaignSettingReborn",
        "Rogue/Soulknife/XPHB",
        "Monk/Warrior of Mercy/XPHB",
    }
    rows = data(original.PUBLIC / "choices.csv")
    return [
        i
        for i, v in enumerate(rows)
        if (v["identity"], v["variant"]) in keys
        or v["identity"] in lesson
        or v["identity"].endswith("：远程武器专家")
    ]


def run_batch(people, run, time, out, n, *, target=False):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, run, time, out)
        ),
        "external directory required",
    )
    roster = original.old.roster
    require(
        roster.signature(run, roster.hands.lily_people.load(people)) == roster.audit(),
        "other engine",
    )
    require(
        digest(json.loads((time / "contracts").read_bytes()))
        == json.loads((original.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "changed spells",
    )
    out.mkdir()
    spot.copy(out / "focus")
    hook = original.old.observe.instrument(out / "clock")
    ids = sample() if target else list(range(570))
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_pacing.mjs"),
                str(run),
                str(people / "party.json"),
                str(hook),
                str(out / "focus" / "lily_panel.mjs"),
                str(time / "contracts"),
                str(out / f"{i}.json"),
                json.dumps(ids[i::n]),
            ],
            timeout=1800,
        )
        for i in range(n)
    ]
    for t in run_jobs(jobs, n):
        require(
            not t.error and not t.timed_out and t.exitcode == 0,
            t.key + " " + t.stderr.decode()[-300:],
        )


def load(root):
    result = {}
    for file in sorted(root.glob("*.json")):
        for entry in json.loads(file.read_bytes()):
            key = entry["i"], entry["batch"]
            require(
                key not in result and entry["n"] == 4576 and key[1] in (1, 2),
                "duplicate wave",
            )
            result[key] = entry
    return result


def metrics(work, part):
    return verify_cases(work, part, sample())


def verify_cases(work, part, required):
    raw = load(work)
    short = load(part)
    require(
        set(raw) == {(i, b) for i in range(570) for b in (1, 2)}
        and set(short) == {(i, b) for i in required for b in (1, 2)}
        and all(raw[k] == v for k, v in short.items()),
        "targeted repeat failed",
    )
    before = {
        (x["identity"], x["variant"], int(x["wave"]), x["method"]): x
        for x in data(original.PUBLIC / "results.csv.gz")
        if x["method"] in HANDS
    }
    counts = {}
    names = data(original.PUBLIC / "choices.csv")
    for (i, wave), entry in raw.items():
        k, v, _role = entry["id"]
        require(
            [names[i][q] for q in ("identity", "variant", "role")] == entry["id"],
            "wrong route",
        )
        got = {}
        for t in entry["branches"]:
            name, mode = t["name"], t["mode"]
            ref = before[k, v, wave, name]
            track = t["hist"]
            require(
                len(track) == 5
                and all(type(q) is int and q >= 0 for q in track)
                and sum(track) == int(ref["open"])
                and 0 <= t["broken"] <= t["saves"]
                and (name, mode) not in got,
                "invalid timing",
            )
            got[name, mode] = Counter(
                {j: t[j] for j in ("cast", "retained", "checks", "saves", "broken")}
            )
            got[name, mode].update(
                open=sum(track),
                four=track[-1],
                **{
                    p: original.count({"safe": [0] * 5, "open": track}, p)
                    for p in original.POLICIES
                },
            )
        require(
            set(got) == {(name, mode) for name in HANDS for mode in TACTICS},
            "missing pace",
        )
        for (name, mode), info in got.items():
            for p in original.POLICIES:
                info[p + "Total"] = (
                    int(before[k, v, wave, name][p + "Known"])
                    - got[name, "repeat"][p]
                    + info[p]
                )
            counts[k, v, name, mode, wave] = info
    for k, v, name, mode, b in list(counts):
        if b == 1:
            counts[k, v, name, mode, 0] = (
                counts[k, v, name, mode, 1] + counts[k, v, name, mode, 2]
            )
    return counts, names


def tables(work, part):
    return aggregate(*metrics(work, part))


def aggregate(rec, names):
    controls = []
    rows = []
    for item in names:
        name, v, role = (item[j] for j in ("identity", "variant", "role"))
        for a in HANDS:
            for mode in TACTICS:
                for b in (0, 1, 2):
                    x = rec[name, v, a, mode, b]
                    ref = rec[*REF, a, mode, b]
                    out = dict(
                        identity=name,
                        variant=v,
                        role=role,
                        choice=a,
                        pace=mode,
                        wave=b,
                        n=4576 if b else 9152,
                        **{
                            k: x[k]
                            for k in (
                                "open",
                                "four",
                                "checks",
                                "cast",
                                "retained",
                                "saves",
                                "broken",
                            )
                        },
                        rankEligible=False,
                    )
                    for p in original.POLICIES:
                        out[p + "Open"] = x[p]
                        out[p + "Known"] = x[p + "Total"]
                        out[p + "Ref"] = ref[p + "Total"]
                        out[p + "Net"] = float(
                            F(x[p + "Total"] - ref[p + "Total"], 48 * out["n"])
                        )
                    rows.append(out)
        if (name, v) == REF:
            continue
        for p in original.POLICIES:
            for first, then, x, y in (
                (FULL, FULL, "repeat", "sustain"),
                (FULL, FULL, "sustain", "cooperate"),
                (BASE, FULL, "sustain", "sustain"),
                (BASE, FULL, "cooperate", "cooperate"),
            ):
                values = [
                    F(rec[k, j, m, z, 0][p + "Total"], 9152 * 48)
                    for k, j in ((name, v), REF)
                    for m, z in ((first, x), (then, y))
                ]
                row = ledger.flow(
                    f"5/tempo/{p}/{first}/{x}/{then}/{y}",
                    name,
                    v,
                    role,
                    p,
                    "Ref",
                    values,
                    lambda s: (s, s),
                )
                row.update(
                    crossed=(values[0] - values[2]) * (values[1] - values[3]) < 0
                )
                controls.append(row)
    history = data(original.PUBLIC / "history.csv")
    require(len(history) == 2181, "lost history")
    for k in sorted({r["scope"] for r in controls}):
        c = Counter(t["known"] for t in controls if t["scope"] == k)
        require(sum(c.values()) == 569, "missing seat")
        history.append(dict(scope=k, n=569, **{s: c[s] for s in ledger.LABELS}))
    return {"steps": rows, "changes": controls, "history": history}


def run(work=None, part=None, out=None):
    meta = sources()
    if out is not None:
        require(
            not out.exists()
            and all(
                not q.resolve().is_relative_to(ROOT.resolve())
                for q in (work, part, out)
            ),
            "external output",
        )
        groups = tables(work, part)
        out.mkdir()
        meta["tables"] = [
            save(out, k, t, compress=k != "history") for k, t in groups.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print([(k, len(v)) for k, v in groups.items()])
        return
    saved = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables_ = saved.pop("tables")
    require(saved == meta, "different code")
    for (name, n, h), (file, total) in zip(
        tables_,
        (("steps.csv.gz", 10260), ("changes.csv.gz", 4552), ("history.csv", 2189)),
        strict=True,
    ):
        require(
            name == file
            and n == total == len(data(PUBLIC / name))
            and sha((PUBLIC / name).read_bytes()) == h,
            "different results",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        people, place, grants, jobs, replica, result = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        run_batch(people, place, grants, jobs, n)
        run_batch(people, place, grants, replica, n, target=True)
        run(jobs, replica, result)
