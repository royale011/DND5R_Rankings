"""Compare the six native damage measurements without writing into a previous release."""

import json
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import celestial_growth as path
else:
    import celestial_growth as path


def local(base):
    # The old dice modules publish their own temporary locations. Redirect
    # only those workspace directories, in a fresh measurement process.
    import extension_damage_kernel
    import official_damage_barbs_cache_audit
    import official_damage_barbs_extension
    import official_damage_barbs_inputs
    import official_damage_barbs_kernel
    import official_damage_barbs_kernel_fast

    for mod in (
        official_damage_barbs_inputs,
        official_damage_barbs_extension,
        extension_damage_kernel,
        official_damage_barbs_kernel,
        official_damage_barbs_cache_audit,
        official_damage_barbs_kernel_fast,
    ):
        for field, v in tuple(vars(mod).items()):
            if (
                field.isupper()
                and isinstance(v, Path)
                and v.is_relative_to(ROOT / "tmp")
            ):
                setattr(mod, field, base / "cache" / v.relative_to(ROOT / "tmp"))


def part(cards, root, lv):
    from strength.damage.execute import calculate
    from strength.damage.named_engine import build_menu
    from strength.damage.sampler import Sampler
    from strength.damage.store import LANES

    require(1 <= lv <= 20, "impossible level")
    base = root / f"lvl{lv}"
    base.mkdir(exist_ok=True)
    old = path.legacy.card(cards, path.KEY, lv)
    new = path.revise(old)
    plans = [("published", old), ("priority", new)]
    if lv == 3:
        plans.append(("utility", path.revise(old, first=path.FILL[1])))
    if lv == 6:
        plans.extend((name, path.revise(old, name)) for name in path.CHOICES[1:])
    entries = [(name, build_menu(card), digest(card)) for name, card in plans]
    local(base)
    crew = entries[0][1].cls
    result = []
    with Sampler(base, "named", crew, lv, local_only=True) as pool:
        for case, menu, proof in entries:
            for lane in LANES:
                mid, h, z = calculate(
                    base,
                    path.KEY,
                    "default",
                    menu,
                    lane,
                    sampler=pool,
                    scenario="fixed manuscript/default",
                )
                result.append(
                    {
                        "level": lv,
                        "case": case,
                        "lane": lane,
                        "actor": proof,
                        "menu": mid,
                        "receipt": h,
                        "central": z["base"],
                        "n": z["N"]["attributed"],
                        "own": z["own"]["attributed"],
                        "error": z["se_bound"],
                        "rankEligible": False,
                    }
                )
    (root / f"{lv}.json").write_bytes(encode(result))


def run(root, tmp, n):
    require(
        1 <= n <= 16 and not tmp.exists(), "external empty cache and physical cores"
    )
    tmp.mkdir()
    requests = [
        Job(
            str(j),
            [sys.executable, "-B", __file__, str(root), str(tmp), str(n), str(j)],
            timeout=1200,
        )
        for j in range(1, 21)
    ]
    errors = [
        (r.key, r.stderr.decode()[-692:])
        for r in run_jobs(requests, n)
        if r.error or r.exitcode or r.timed_out
    ]
    require(not errors, str(errors[:2]))


def summarize(tmp, out):
    from strength.damage.store import LANES

    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external reports",
    )
    rows = []
    for lv in range(1, 21):
        q = json.loads((tmp / f"{lv}.json").read_bytes())
        plans = [
            "published",
            "priority",
            *(path.CHOICES[1:] if lv == 6 else ("utility",) if lv == 3 else ()),
        ]
        require(
            [(v["level"], v["case"], v["lane"]) for v in q]
            == [(lv, n, b) for n in plans for b in LANES],
            "missing measurement",
        )
        rows += q
    out.mkdir()
    baseline = {(v["level"], v["lane"]): v for v in rows if v["case"] == "published"}
    for x in rows:
        prev = baseline[x["level"], x["lane"]]
        x["delta"] = x["central"] - prev["central"]
        x["menuChanged"] = prev["menu"] != x["menu"]
    evidence = {
        "script": sha(Path(__file__).read_bytes()),
        "career": sha(Path(path.__file__).read_bytes()),
        "table": save(out, "measurements", rows),
        "rankEligible": False,
    }
    (out / "evidence.json").write_bytes(encode(evidence))
    print(len(rows), sum(v["case"] == "priority" and v["delta"] != 0 for v in rows))


if __name__ == "__main__":
    origin = Path(sys.argv[1])
    scratch = Path(sys.argv[2])
    n = int(sys.argv[3])
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (origin, scratch)),
        "external inputs",
    )
    if len(sys.argv) > 4:
        part(origin / "cards", scratch, int(sys.argv[4]))
    else:
        run(origin, scratch, n)
        summarize(scratch, scratch / "review")
