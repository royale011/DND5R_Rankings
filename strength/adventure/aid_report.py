"""Validate paired days and replay any published receipt without a saved simulation."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aid_checks as check
from . import aid_continuation as follow
from . import aid_edition as edition
from . import aid_horizon as road
from . import aid_relay as relay
from . import aid_roles as roles
from . import aid_trials as trials
from . import relief_ledger as prior
from . import response_value as value
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/aid-20261214"
CODE = (
    "aid_checks.py",
    "aid_continuation.py",
    "aid_edition.py",
    "aid_handover.mjs",
    "aid_report.py",
    "aid_horizon.py",
    "aid_relay.py",
    "aid_relay.mjs",
    "aid_roles.py",
    "aid_trials.py",
    "ordinary_seat.mjs",
    "receipt_observer.mjs",
    "response_value.py",
    "card_contracts.mjs",
    "marginal.py",
    "paired_outcomes.py",
    "relief_ledger.py",
    "recovery_report.py",
    "field_challenges.py",
    "chain_checks.py",
)
read = prior.gate.read
lines = prior.gate.batch.lines


def compact(all_rows):
    """Store repeated event lists once. Preserve the complete signed record."""
    common = {}
    rows = []

    def index(y):
        b = encode(y)
        return common.setdefault(b, len(common))

    for branch in sorted(all_rows):
        for r in all_rows[branch]:
            w = r["witness"]
            parts = {
                k: v
                for k, v in r.items()
                if k not in ("seed", "label", "prior", "original", "flow", "witness")
            }
            state = {k: v for k, v in w.items() if k not in ("exits", "checks", "crew")}
            rows.append(
                [
                    branch,
                    r["seed"],
                    r["label"],
                    r["prior"],
                    r["original"],
                    w["checks"],
                    index(parts),
                    index(r["flow"]),
                    index(state),
                    index(w["exits"]),
                    index(w["crew"]),
                ]
            )
    return b"".join(k + b"\n" for k in common), lines(rows)


def unpack(folder):
    bank = read(folder / "events.jsonl")
    rows = defaultdict(list)
    for branch, n, label, h, x, roll, *indices in read(folder / "episodes.jsonl"):
        require(
            all(type(i) is int and 0 <= i < len(bank) for i in indices),
            "bad witness reference",
        )
        part, flow, state, exits, crew = (bank[i] for i in indices)
        rows[branch].append(
            dict(
                **part,
                seed=n,
                label=label,
                prior=h,
                original=x,
                flow=flow,
                witness=dict(**state, checks=roll, exits=exits, crew=crew),
            )
        )
    return rows


def observations(rows):
    counts = Counter()
    for r in rows:
        w = r["witness"]
        counts["people"] += r["saved"]
        counts["allSafe"] += int(r["saved"] == 3)
        counts["complete"] += int(r["vane"] is True)
        counts["unfinished"] += int(r["vane"] is False)
        counts["pending"] += int(r["vane"] is None)
        counts["launched"] += int(any(e["act"] == "water" for e in r["flow"]))
        counts["thirdPaid"] += int(any(e[1] == check.WATER for e in w["spells"]))
        counts["installedOne"] += int(r["installed"].count(None) == 1)
        for who, name, rank, _ in w["spells"]:
            if name == check.DOOR:
                counts[who + str(rank)] += 1
        for e in r["flow"]:
            if e["act"] == "rally":
                counts["passed" if e["passed"] else "failed"] += 1
                counts["allSafeAfterFailed"] += int(not e["passed"] and r["saved"] == 3)
    return dict(counts)


def compare(tag, label, pairs):
    target = []
    control = []
    pairs = list(pairs)
    counts = Counter()
    decisions = defaultdict(Counter)
    for job, a, b, verified in pairs:
        w, v = a["witness"], b["witness"]
        seed = a["seed"]
        # Final health is an outcome, never part of the opening.
        peers = [m[:3] for m in w["crew"] if m[0] != "warlock"]
        require(
            peers == [m[:3] for m in v["crew"] if m[0] != "warlock"]
            and w["sales"] == v["sales"],
            "other seat changed",
        )
        require(
            [c[0] for c in w["checks"]] == [c[0] for c in v["checks"]],
            "different rally die",
        )
        condition = digest(
            [
                tag,
                label,
                {k: y for k, y in job["world"].items() if k != "seed"},
                job["policy"],
                peers,
            ]
        )
        (ac, ar), (bc, br) = verified
        target.append(value.reading("2D", 10, seed, condition, ac))
        control.append(value.reading("2D", 10, seed, condition, bc))
        require(
            (ar is None) == (br is None), "different access to rally in fixed policy"
        )
        if ar is not None:
            counts[
                (
                    "bothPassed"
                    if ar and br
                    else "onlyClass" if ar else "onlyReference" if br else "bothFailed"
                )
            ] += 1
            if ar is False and br is False and a["saved"] == b["saved"] == 3:
                counts["bothFailedAllSafe"] += 1
        counts["differentExitTimes"] += int(a["arrived"] != b["arrived"])
        counts["differentMeetings"] += int(a["brief"] != b["brief"])
        if ar is not None:
            counts["differentRollResultSameRescue"] += int(
                ar != br and a["arrived"] == b["arrived"]
            )
        if ac == bc and None not in ac.values():
            rain = lambda x: any(t[1] == check.WATER for t in x["spells"])
            counts["sameDeliveryNoClericSlot"] += int(not rain(w) and rain(v))
            counts["sameDeliveryExtraClericSlot"] += int(rain(w) and not rain(v))
            payer = lambda x: next(
                (t[0] for t in x["spells"] if t[1] == check.DOOR), None
            )
            counts["sameDeliveryChangedCaster"] += int(payer(w) != payer(v))
        group = "previous"
        for i, n in enumerate((*trials.EXTRA, *road.FIRST)):
            if n <= seed < n + 16:
                group = f"extra-{i+1}"
        decisions[group]["pairs"] += 1
        decisions[group]["rallyDifference"] += int(bool(ar)) - int(bool(br))
        decisions[group]["waterSavings"] += sum(
            int(t[1] == check.WATER) for t in v["spells"]
        ) - sum(int(t[1] == check.WATER) for t in w["spells"])
    net = value.paired(control, target)
    return {
        "paired": net,
        "differences": dict(counts),
        "batches": dict(decisions),
        "Warlock": observations([a for _, a, _, _ in pairs]),
        "Ref": observations([b for _, _, b, _ in pairs]),
    }


def editions(index):
    return {
        **index["first"]["cases"],
        **index["relay"]["cases"],
        **{"after-" + k: v for k, v in index["continuation"]["cases"].items()},
        **{"road-" + k: v for k, v in index["road"]["cases"].items()},
    }


def report(index, full):
    base = index["first"]
    plan = trials.schedule()
    later = follow.requests()
    route = road.requests()
    transfer = relay.requests()
    specs = {"first": plan, "continuation": later, "road": route, "relay": transfer}
    require(
        set(index) == set(specs) and base["parent"] == edition.TAVERN,
        "changed experiment",
    )
    for name, spec in specs.items():
        meta = index[name]
        require(
            meta["rankEligible"] is False
            and meta["schedule"] == digest(spec)
            and (name == "first" or meta["parent"] == digest(base)),
            "changed experiment inputs",
        )
    jobs = {
        **plan,
        "after": later,
        "road": route,
        **dict.fromkeys(relay.MODES, transfer),
    }
    expected = {k + "-" + arm: v for k, v in jobs.items() for arm in edition.ARMS}
    versions = editions(index)
    require(
        set(expected) == set(full) == set(versions)
        and set(base["cases"])
        == {s + "-" + a for s in edition.SPEAKERS for a in edition.ARMS}
        and set(index["relay"]["cases"])
        == {s + "-" + a for s in relay.MODES for a in edition.ARMS}
        and set(index["continuation"]["cases"])
        == set(index["road"]["cases"])
        == set(edition.ARMS)
        and all(
            versions["seat-" + a]["edition"] == versions["road-" + a]["edition"]
            for a in edition.ARMS
        ),
        "wrong execution cells",
    )
    old = {
        (x["seed"], x["label"]): {k: v for k, v in x.items() if k != "mode"}
        for x in read(prior.gate.PUBLIC / "relief.jsonl")
        if x["mode"] == "tavern"
    }
    require(len(old) == 576, "original baseline changed")
    results = {}
    for name, order in expected.items():
        tag, arm = name.split("-")
        meta = versions[name]
        rows = full[name]
        require(
            digest(rows) == meta["records"] and len(order) == len(rows),
            "changed signed results",
        )
        checked = []
        for q, r in zip(order, rows, strict=True):
            require(
                (r["seed"], r["label"]) == (q["world"]["seed"], q["label"]),
                "unpaired condition",
            )
            if name == "seat-Warlock" and (r["seed"], r["label"]) in old:
                require(
                    {k: v for k, v in r.items() if k != "witness"}
                    == old.pop((r["seed"], r["label"])),
                    "original day changed",
                )
            if tag == "after":
                check.aftermath(r, q)
            if tag in (*relay.MODES, "road"):
                check.route(r, q, tag)
            checked.append(check.fire(r, tag, arm))
        results[name] = checked
    require(not old, "baseline not exhausted")
    out = {}
    for tag, order in jobs.items():
        left, right = [tag + "-" + arm for arm in edition.ARMS]
        groups = defaultdict(list)
        for q, a, b, u, v in zip(
            order, full[left], full[right], results[left], results[right], strict=True
        ):
            groups[q["label"]].append((q, a, b, (u, v)))
        for label, pairs in groups.items():
            out[tag + "/" + label] = compare(tag, label, pairs)
    moves = {}
    for arm in edition.ARMS:
        for grid, view in zip(full["grid-" + arm], full["view-" + arm], strict=True):
            # Confirm identical play until the wizard can lawfully speak.
            if not grid["relay"]:
                require(grid == view, "effect without observation")
            else:
                require(
                    grid["witness"]["book"] == view["witness"]["book"]
                    and grid["witness"]["spells"][0] == view["witness"]["spells"][0]
                    and grid["witness"]["exits"] == view["witness"]["exits"],
                    "report changed earlier play",
                )
        a = {(r["seed"], r["label"]): r for r in full["after-" + arm]}
        changes = Counter()
        for (seed, label), r in a.items():
            if label != "hold":
                continue
            alt = a[seed, "closing"]
            require(
                r["arrived"] == alt["arrived"]
                and r["witness"]["checks"] == alt["witness"]["checks"]
                and r["witness"]["exits"] == alt["witness"]["exits"],
                "retroactive preparation",
            )
            changes["recovered"] += int(r["vane"] is None and alt["vane"] is True)
            changes["spent"] += int(
                any(s[1] == check.WATER for s in alt["witness"]["spells"])
            )
            changes["savedVsWatch"] += int(
                any(s[1] == check.WATER for s in a[seed, "watch"]["witness"]["spells"])
            ) - int(any(s[1] == check.WATER for s in alt["witness"]["spells"]))
        moves[arm] = dict(changes)
    return {
        "rankEligible": False,
        "inputs": digest(index),
        "source": check.chapter(),
        "implementation": {p: sha((HERE / p).read_bytes()) for p in CODE},
        "layouts": len(value.layouts()),
        "openingReplay": 576,
        "gate": check.mountain(),
        "runs": sum(map(len, full.values())),
        "scenes": out,
        "followup": moves,
    }


def generate(work):
    require(not work.is_relative_to(ROOT), "external work only")
    index = {
        "first": json.loads((work / "runs.json").read_bytes()),
        "continuation": json.loads((work / "follow.json").read_bytes()),
        "road": json.loads((work / "horizon.json").read_bytes()),
        "relay": json.loads((work / "relay.json").read_bytes()),
    }
    full = {}
    base = index["first"]
    verify_bundle(work / base["native"], base["native"])
    for name, row in editions(index).items():
        h = row["edition"]
        verify_bundle(work / h, h)
        full[name] = read(work / (name + ".jsonl"))
    summary = report(index, full)
    out = work / "publication"
    events, episodes = compact(full)
    write(out / "events.jsonl", events)
    write(out / "episodes.jsonl", episodes)
    require(unpack(out) == full, "lossy witnesses")
    write(out / "inputs.json", encode(index))
    write(
        out / "summary.json",
        (
            json.dumps(summary, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        ).encode(),
    )
    return summary


def verify(folder=PUBLIC):
    full = unpack(folder)
    result = report(json.loads((folder / "inputs.json").read_bytes()), full)
    require(
        json.loads((folder / "summary.json").read_bytes()) == result, "summary drift"
    )
    content = (folder / "voices.csv").read_bytes()
    meta = json.loads((folder / "voices.json").read_bytes())
    require(roles.summary(content, meta["assignment"]) == meta, "cohort drift")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument("--case", default="after/closing")
    args = p.parse_args()
    result = generate(args.work.resolve()) if args.work else verify()
    print(result["runs"], result["followup"])
    if args.seed is not None:
        tag, label = args.case.split("/")
        cases = unpack(PUBLIC)
        for arm in edition.ARMS:
            (receipt,) = [
                r
                for r in cases[tag + "-" + arm]
                if r["label"] == label and r["seed"] == args.seed
            ]
            print(json.dumps(receipt, ensure_ascii=False))
