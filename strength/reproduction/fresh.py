"""Complete the input side of the handoff, including regional comparison seats."""

from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from ..function.core import CORE, FIXED, REF, NOTES
from ..function.cold_context import Cold
from ..function.cold import coordinates, measure
from ..storage import checksum
from .observations import put, read, collect_jobs, damage_rows, write_bundle
from .archive import witnesses


class PeerCards(Cold):
    """Use paid official native cards but retain the region's 512-sample clock."""

    def __init__(self, workspace):
        super().__init__(workspace, publisher=True)
        self.regional_arm = "base"

    def prepared(self, k, l, w, s, *, cohort):
        if self.regional_arm == "study":
            return super().prepared(k, l, w, s, cohort=cohort)
        return self.prepared_tuple(k, l, w, s, 0, self.regional_arm if k not in (REF, FIXED) else "base")


def peer_group(ctx, lv, zone):
    days = {
        i
        for i, c in enumerate(read(NOTES / "tier-adventure-days/cards.json")["cards"])
        if "双岗" in c.get("tags", ())
    }
    jobs = [
        x
        for x in coordinates(lv)
        if (x[0] == "day" and x[1] in days)
        or (x[0] == "field" and x[1] in (*range(6), 7, 8, *range(12, 17)) and x[3] == (x[1] <= 5))
    ]
    result = {"day": [], "field": []}
    for who in CORE:
        by = defaultdict(dict)
        paid = ctx.paid.SHARES.get(who, 0.0)
        for arm, weight in (("base", 1 - paid), ("paid", paid)):
            if not weight:
                continue
            ctx.regional_arm = arm
            data = measure(
                ctx.workspace,
                who,
                lv,
                context=ctx,
                environment=zone,
                selection=jobs,
                samples=512,
                screen=48,
                cold_train=False,
                required_mode="original",
            )
            for q in data["observations"]:
                kind, i, b, locked, team, rep = q["coordinate"]
                seats = q["seats"]
                value = seats["candidate"]["mean"][0]
                if kind == "day":
                    block = by[kind, who, i, int(team == "bard")]
                    value = 100 * (value - seats["reference"]["mean"][0])
                else:
                    block = by[kind, who, i, b, int(locked)]
                block[rep] = block.get(rep, 0.0) + weight * value
        # The T3 interception correction measured the uninvested expanded
        # control in this particular field, not a second paid mixture.
        if 11 <= lv <= 16:
            ctx.regional_arm = "study"
            sub = [x for x in jobs if x[:3] == ("field", 7, 0)]
            check = measure(ctx.workspace, who, lv, context=ctx, environment=zone, selection=sub)
            for row in check["observations"]:
                by["field", who, 7, 0, 0][row["coordinate"][-1]] = row["seats"]["candidate"]["mean"][0]
        for (kind, *k), series in by.items():
            values = [series[0], series[1]]
            result[kind].append([*k, sum(values) / 2 if kind == "day" else values])
    return result


def run_level(args):
    output, signature, lv, areas = args
    with PeerCards(output / "regional-programs" / str(lv)) as context:
        for area in areas:
            file = output / "peer-jobs" / f"{lv}-{area}.gz"
            if file.exists() and read(file)["input"] == signature:
                continue
            result = peer_group(context, lv, area)
            put(file, dict(input=signature, level=lv, region=area, rows=result))
            print("peer", lv, area, flush=True)


def peers(plan, output, workers):
    targets = defaultdict(set)
    for k, shelf, l, cls, role, area, share in plan["shelves"]:
        if share:
            targets[l].add(area)
    from ..function.rebuild import keyid

    signature = keyid([plan["plan_id"], checksum(Path(__file__))])
    jobs = [(output, signature, lv, sorted(zones)) for lv, zones in sorted(targets.items())]
    with ProcessPoolExecutor(workers) as executor:
        list(executor.map(run_level, jobs))
    result = []
    for folder, signature, lv, areas in jobs:
        for area in areas:
            record = read(folder / "peer-jobs" / f"{lv}-{area}.gz")
            if (record["input"], record["level"], record["region"]) != (signature, lv, area):
                raise ValueError(area)
            result.append([lv, area, record["rows"]])
    return result


def collect(work, resources, out, workers):
    from ..source_build import check_sources, require_shared, inputs, verify

    config = read(work / "source-plan.json")
    if config["trial"]:
        raise ValueError("A sample cannot establish the full comparison population")
    pins = check_sources()
    require_shared(resources, pins)
    from .compat import matching_inputs
    if not matching_inputs(config["inputs"], inputs(resources, pins)):
        raise ValueError("Different source revision")
    check = verify(work, config)
    from .compat import BEFORE, SCHEDULER

    plan = read(work / "functions/function-rebuild-plan.json")
    plan["legacy_labels"] = (
        read(work / "functions/function-source-basis.json")["authored"][SCHEDULER] == BEFORE
    )
    for l in range(1, 21):
        put(out / f"function-{l:02}.gz", collect_jobs(work, plan, l))
    damage_rows(work / "damage", check["damage"]["edition"], work / "named-damage", out)
    parts = read(work / "regional-schedule.json")["workers"]
    region = work / "regional" / f"workers-{parts}"
    results = []
    for file in sorted(region.glob("part-*/*/setting-damage/bridge-*.json.gz")):
        results.extend(row[:8] for row in read(file))
    if len(results) != check["regional_windows"]:
        raise ValueError("Incomplete regional results")
    put(out / "regions.gz", results)
    put(out / "witnesses.gz", witnesses(work / "damage", work / "named-damage"))
    put(out / "peers.gz", peers(plan, out, workers))
    return write_bundle(
        out, plan, "fresh source jobs", source_plan_sha256=checksum(work / "source-plan.json")
    )
