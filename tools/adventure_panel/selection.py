"""Execute the old plan in the revised calendar. Never pick an option from confirmations."""

import json
import shutil
import sys
from pathlib import Path

import fixed
import paired as p
from milestones import replace

from strength.adventure import companion_days as cc
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def instrument(home, out):
    fixed.validate(home)
    f = out / home.name
    if not f.exists():
        shutil.copytree(home, f)
    text = (home / cc.DRIVER).read_text()
    anchor = "const sums=[],paths=[]"
    plug = """if(spec.precommitted){
      const [strategy,link]=spec.precommitted;
      if(!spec.policies.includes(strategy)||(link!==null&&link.length!==3))throw Error('bad plan');
      policy=strategy;
      if(link!==null)[world.crewPolicy,world.rite,world.extraFocus]=link;
    }
    """
    text = replace(text, anchor, plug + anchor)
    text = replace(
        text, "policy,mean:sums.map(", "policy,screened:scores,mean:sums.map("
    )
    (f / cc.DRIVER).write_text(text)


def compare(root, stem):
    changed = []
    records = {}
    for phase in ("before", "after"):
        item = p.read(root / "data" / (stem + "-" + phase + ".gz"))
        for d, t, s, v in item["results"]:
            records.setdefault((d, t, s), {})[phase] = next(iter(v.values()))
    for slot, values in records.items():
        a, b = values["before"], values["after"]
        if a["policy"] != b["policy"] or a["route"] != b["route"]:
            changed.append(slot)
    require(
        all((k, t, seed) in changed for k, t, s in changed for seed in p.SEEDS),
        "pilot choice depends on confirmation seed",
    )
    return records, changed


def one(root, stem):
    records, changed = compare(root, stem)
    packet = p.read(root / "packets" / (stem + ".gz"))
    home, spec = fixed.kit(root, packet, "after")
    jobs = []
    tags = []
    for j in spec["jobs"]:
        key = j["task"], j["team"], j["seed"]
        if key not in changed:
            continue
        for method in ("check", "oldPlan"):
            tag = records[key]["before"]
            jobs.append(
                dict(
                    j,
                    precommitted=[tag["policy"], tag["route"]]
                    if method == "oldPlan"
                    else None,
                )
            )
            tags.append((key, method))
    out = []
    for (coords, method), job, result in zip(
        tags,
        jobs,
        cc.invoke(root / "frozen" / home.name, {**spec, "jobs": jobs}),
        strict=True,
    ):
        v = fixed.extract(job, result)[job["seats"][0]]
        baseline = records[coords]
        observed = baseline["after"]
        if method == "check":
            require(
                v == {k: val for k, val in observed.items() if k != "values"},
                "unchanged policy does not reproduce",
            )
        else:
            before = baseline["before"]
            require(
                (v["policy"], v["route"]) == (before["policy"], before["route"]),
                "wrong frozen strategy",
            )
            out.append(
                [
                    *coords,
                    before["policy"],
                    observed["policy"],
                    before["metrics"][0],
                    v["metrics"][0],
                    observed["metrics"][0],
                ]
            )
    require(2 * len(out) == len(jobs) and out, "missing choice")
    (root / "frozen" / f"{stem}.json").write_bytes(
        encode(
            {
                "identity": packet["name"],
                "level": packet["lv"],
                "source": checksum(root / "packets" / (stem + ".gz")),
                "results": out,
            }
        )
    )


def run(root, assemblies, n):
    dest = root / "frozen"
    dest.mkdir(exist_ok=True)
    seen = set()
    jobs = []
    for group in assemblies:
        info = group["proof"]
        info["identity"]
        if not any(r["actions"][0][:2] != r["actions"][2][:2] for r in group["rows"]):
            continue
        source = info["source"]
        lv = info["level"]
        packet = next(
            path
            for path in (root / "packets").glob(f"*-{lv:02}.gz")
            if checksum(path) == source
        )
        home = root / "revision" / info["after"]
        if home not in seen:
            instrument(home, dest)
            seen.add(home)
        jobs.append(
            Job(
                packet.stem,
                [
                    sys.executable,
                    "-B",
                    str(Path(__file__).resolve()),
                    "one",
                    str(root),
                    packet.stem,
                ],
                timeout=900,
            )
        )
    require(len({q.key for q in jobs}) == len(jobs), "repeated entry")
    for start in range(0, len(jobs), 64):
        for r in run_jobs(jobs[start : start + 64], n):
            if r.error or r.exitcode or r.timed_out:
                raise RuntimeError((r.key, r.stderr.decode(errors="replace")[-800:]))
    print(len(jobs), "verified", flush=True)


def diagnosis(root):
    # Give each plan exactly the same dice. The new helper is the only treatment.
    # Confirmation values never override the original screening decisions.
    out = []
    for level in (11, 12, 13, 14):
        rec = p.read(root / "packets" / f"99-{level:02}.gz")
        home, request = fixed.kit(root, rec, "after")
        jobs = []
        for j in request["jobs"]:
            if j["task"] != 13 or j["team"] != "bard":
                continue
            for helpers in ("legacy", "declared"):
                for plan in (0, 1, 2, 3):
                    jobs.append(
                        dict(
                            j,
                            helperMode=helpers,
                            precommitted=[plan, [0, False, False]],
                        )
                    )
        runs = cc.invoke(root / "frozen" / home.name, {**request, "jobs": jobs})
        for j, response in zip(jobs, runs, strict=True):
            a = response["seats"]["reference"]
            screens = [100 * v / request["screen"] for v, k in a["screened"]]
            out.append(
                [
                    level,
                    j["helperMode"],
                    a["policy"],
                    j["seed"],
                    100 * a["mean"][0],
                    screens,
                    a["mean"][1:6],
                ]
            )
    (root / "inspection.json").write_bytes(encode(out))
    print("inspected", len(out))


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one(Path(sys.argv[2]), sys.argv[3])
    else:
        import lzma

        bundle = json.loads(lzma.decompress(Path(sys.argv[1]).read_bytes()))
        for arm in ("base", "paid"):
            root = Path(sys.argv[2]) / arm
            run(
                root,
                [q for q in bundle["entries"] if q["proof"]["arm"] == arm],
                int(sys.argv[3]),
            )
            if arm == "base":
                diagnosis(root)
