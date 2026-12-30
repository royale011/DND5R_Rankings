"""Same published calendar, explicit different implementations, no new scores."""

import gzip
import json
import shutil
import sys
from pathlib import Path

from strength.adventure import revision
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.function import cold, kernel, official_plans
from strength.function.core import REF, tier
from strength.holdout import DECISIONS, preparation
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

SUBJECTS = (
    "Artificer/Battle Smith/EFA",
    "Barbarian/Path of the Berserker/XPHB",
    "Bard/College of Lore/XPHB",
    "Cleric/Life Domain/XPHB",
    "Druid/Circle of the Moon/XPHB",
    "Fighter/Champion/XPHB",
    "Fighter/Battle Master/XPHB",
    "Monk/Warrior of Mercy/XPHB",
    "Paladin/Oath of the Ancients/XPHB",
    "Ranger/Beast Master/XPHB",
    "Rogue/Soulknife/XPHB",
    "Rogue/Thief/XPHB",
    "Sorcerer/Clockwork Sorcery/XPHB",
    "Warlock/Celestial Patron/XPHB",
    "Wizard/Diviner/XPHB",
    "Wizard/Abjurer/XPHB",
)
DAYS = [f"{t}{d}" for t in (1, 2, 3, 4) for d in "ABCDE"]


def inputs(work, level, key, cache):
    ask = cold.requested(cache, key, level, "standard", {})
    require(ask["co"] == 0 and ask["samples"] == 2048, "unbound sample")
    coords = [q for q in cold.coordinates(level) if q[0] == "day"]
    label, spec = cold.one_packet(cache, ask, coords)
    policy = spec.pop("official_day_preparation", None)
    if policy:
        spec = official_plans.apply(spec, policy)
    first = kernel.materialize(cache, label)
    second = revision.materialize(cache, label, work / "revision")
    require(
        spec["samples"] == 2048
        and spec["screen"] == 160
        and len(spec["jobs"]) == 20
        and len({(j["seed"], j["team"], j["task"]) for j in spec["jobs"]}) == 20,
        "wrong trial",
    )
    require(
        all(
            t["days"] == [t["task"]]
            and t["policies"] == [0, 1, 2, 3]
            and t["train"] not in cold.CONFIRMS["official"]
            for t in spec["jobs"]
        ),
        "wrong training",
    )
    return first, second, spec, policy


def archive(root, first, second, spec, key, level, ordinal, policy):
    dest = root / "packets"
    dest.mkdir(exist_ok=True)
    out = dest / f"{ordinal:02}-{level:02}.gz"
    data = {
        "name": key,
        "lv": level,
        "who": ordinal,
        "before": first.name,
        "after": second.name,
        "spec": spec,
        "plan": policy,
        "rankEligible": False,
    }
    out.write_bytes(gzip.compress(encode(data), compresslevel=2, mtime=0))
    return out


ARMS = ("base", "paid")
ROSTER = (*SUBJECTS, REF, "Cleric")
FROZEN = "554a568122bf2698e0c41fc966d27dc7aef43dc676f9072bc4a05c5938c71380"


def shares(ctx, who):
    fraction = ctx.paid.SHARES.get(ctx.names[who]["class_name"], 0.0)
    return {"base": 1 - fraction, **({"paid": fraction} if fraction else {})}


def prepare_one(root, ix):
    key = ROSTER[ix]
    require(checksum(DECISIONS) == FROZEN, "review the original preparation decisions")
    work = root / "training" / f"{ix:02}"
    with cold.Cold(work) as ctx:
        for arm in shares(ctx, key):
            ctx.current_arm = arm
            for level in range(1, 21):
                plan = preparation(key, level, arm)
                ctx.plans[key, tier(level), arm] = plan
                a, b, c, p = inputs(work, level, key, ctx)
                require((p or "original") == plan, "stale preparation")
                archive(
                    root / arm,
                    a,
                    b,
                    c,
                    key,
                    level,
                    99 if key == REF else 98 if key == "Cleric" else ix,
                    p,
                )
        (work / "arms.json").write_bytes(encode(shares(ctx, key)))


def scratch(path):
    path = path.resolve()
    require(
        path.is_relative_to(Path("/tmp")) and path != Path("/tmp"),
        "use a private temporary directory",
    )
    require(
        shutil.disk_usage(Path.home()).free > 317 << 30
        and shutil.disk_usage(path.parent).free > 14 << 30,
        "insufficient workspace",
    )
    return path


def initialize(root, threads):
    root = scratch(root)
    require(1 <= threads <= 16, "physical workers")
    root.mkdir(exist_ok=True)
    for arm in ARMS:
        (root / arm / "packets").mkdir(parents=True, exist_ok=True)
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                str(Path(__file__).resolve()),
                "worker",
                str(root),
                str(i),
            ],
            timeout=2400,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for i in range(len(ROSTER))
    ]
    for r in run_jobs(jobs, threads):
        if r.error or r.exitcode or r.timed_out:
            raise RuntimeError((r.key, r.stderr.decode(errors="replace")[-950:]))
    weights = {}
    for i, key in enumerate(ROSTER):
        home = root / "training" / f"{i:02}"
        weights[key] = json.loads((home / "arms.json").read_bytes())
        for arm in weights[key]:
            for bucket in ["programs", "revision"]:
                for item in (home / bucket).iterdir():
                    if not item.is_dir():
                        continue
                    dest = root / arm / bucket / item.name
                    if not dest.exists():
                        shutil.copytree(item, dest)
                    require(
                        {
                            p.relative_to(item): p.read_bytes()
                            for p in item.rglob("*")
                            if p.is_file()
                        }
                        == {
                            p.relative_to(dest): p.read_bytes()
                            for p in dest.rglob("*")
                            if p.is_file()
                        },
                        "changed implementation",
                    )
    (root / "weights.json").write_bytes(encode(weights))
    print("complete", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        prepare_one(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        initialize(Path(sys.argv[1]), int(sys.argv[2]))
