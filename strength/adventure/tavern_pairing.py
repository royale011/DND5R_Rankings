"""Validate paired rolls and resource differences on the same preselected roster and seeds."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from . import tavern_dice as edition
    from . import tavern_report as baseline
else:
    import tavern_dice as edition
    import tavern_report as baseline

PUBLIC = ROOT / "docs/work-notes/tavern-rolls-20261225"
TAPE = "checks.jsonl.xz"
COMMON = ("bucket-1", "bucket-2", "pinned", "rescuer-1", "rescuer-2", "unconscious")
SKILLS = {
    "rescue": "Athletics",
    "rally": "Persuasion",
    "hide": "Stealth",
    "pick-passage": "Tools",
    "unlock": "Tools",
}


def draw(seed, key):
    for retry in range(64):
        value = int(digest(["respite/v1", seed, *key, retry])[:8], 16)
        size = key[-1]
        if value < 2**32 - 2**32 % size:
            return 1 + value % size, retry
    raise ValueError("no draw")


def trace(sample, control, actor_bank):
    seed = sample["seed"]
    reserved, diary = sample["rollProof"]
    require(
        seed == control["seed"]
        and sample["witness"]["crew"] == control["witness"]["crew"],
        "wrong actors",
    )
    order = {actor: die for actor, die, _ in sample["order"]}
    require(
        len(order) == len(sample["order"]) == 11
        and len({order[a] for a in COMMON}) == 1
        and all(type(t) is int and t in range(1, 21) for t in order.values()),
        "split initiative",
    )
    require(reserved == control["witness"]["checks"][0][0], "changed anchor")
    require(
        actor_bank.setdefault((seed, "initiative"), order) == order,
        "changed initiative",
    )
    seq = defaultdict(list)
    prior = Counter()
    checks = []
    seen = Counter()
    for actor, label, target, attempt, index, size, face, retry in diary:
        require(
            label in SKILLS
            and size == 20
            and actor in order
            and type(attempt) is int
            and type(index) is int
            and index in (0, 1)
            and type(face) is int,
            "unsupported roll",
        )
        event = actor, label, target
        if index == 0:
            prior[event] += 1
            checks.append((*event, attempt))
        key = (*event, attempt)
        require(
            key == checks[-1] and prior[event] == attempt and len(seq[key]) == index,
            "bad occurrence",
        )
        if (actor, label, target, attempt, index) == (
            "warlock",
            "rally",
            "passersby",
            1,
            0,
        ):
            require((face, retry) == (reserved, "reserved"), "replacement die")
        else:
            require((face, retry) == draw(seed, (*key, index, size)), "different die")
        require(
            actor_bank.setdefault((seed, *key, index, size), face) == face,
            "unpaired effect",
        )
        seq[key].append(face)
        seen[label] += 1
    require(len(checks) == len(sample["checks"]), "unseen check")
    for key, (actor, skill, faces, _, _) in zip(checks, sample["checks"], strict=True):
        require(
            actor == key[0] and skill == SKILLS[key[1]] and faces == seq[key],
            "unrecorded face",
        )
    # No blocked DD landings or Healing Word actions in the registered clear-cove panel.
    return seen


def groups(versions, source):
    old_data = baseline.PUBLIC / baseline.TAPE
    require(
        sha(old_data.read_bytes())
        == json.loads((baseline.PUBLIC / "evidence.json").read_bytes())["tape"],
        "parent",
    )
    actor_bank = {}
    pairs = defaultdict(Counter)
    amounts = Counter()
    lookup = baseline.lookup()
    sheets = defaultdict(Counter)
    details = []
    with lzma.open(old_data) as previous:
        for (name, base, jobs, stamp), (origin, live, length) in zip(
            baseline.play.groups(baseline.registry()), versions, strict=True
        ):
            require(
                base == origin != live and len(jobs) * 6 == length, "changed groups"
            )
            for i, job in jobs:
                sub = job["world"].get("subject")
                kind = "roster" if sub else "fixed"
                label = lookup[sub]["id"] if sub else name
                target = sub or name
                seed = job["world"]["seed"]
                old = first = first_order = None
                for arm in baseline.play.BRANCHES:
                    code, index, b, prior = json.loads(next(previous))
                    new, a, k, sample = json.loads(next(source))
                    require(
                        (code, index, b) == (base, i, arm)
                        and (new, a, k) == (live, i, arm)
                        and sample["seed"] == seed == prior["seed"],
                        "swapped results",
                    )
                    if arm == "outside":
                        old = prior
                        first = sample
                        first_order = sample["order"]
                    require(sample["order"] == first_order, "role changed initiative")
                    used = trace(sample, old, actor_bank)
                    amounts.update(used)
                    q = baseline.play.issue(job, arm)
                    metrics = baseline.audit_one(sample, q, name, lookup)
                    legacy = baseline.audit_one(prior, q, name, lookup)
                    if arm != "enter":
                        require(
                            sample["witness"]["checks"] == old["witness"]["checks"]
                            and sample["witness"]["checks"]
                            == first["witness"]["checks"],
                            "swayed by volunteers",
                        )
                    else:
                        require(
                            not used["rally"] and not sample["witness"]["checks"],
                            "unattempted rally",
                        )
                    common = Counter(
                        n=1,
                        rally=int(bool(used["rally"])),
                        drift=int(
                            arm != "enter"
                            and old["witness"]["checks"] != prior["witness"]["checks"]
                        ),
                        recovered=int(
                            arm != "enter" and metrics["rallied"] > legacy["rallied"]
                        ),
                        lostRally=int(
                            arm != "enter" and metrics["rallied"] < legacy["rallied"]
                        ),
                        deliveredChanged=int(prior["vane"] != sample["vane"]),
                        rescueChanged=int(prior["saved"] != sample["saved"]),
                        cardChanged=int(
                            first["saved"] != sample["saved"]
                            or first["vane"] != sample["vane"]
                        ),
                        rain=int(metrics["rain"]),
                        oldRain=legacy["rain"],
                        success=metrics["rallied"],
                        oldSuccess=legacy["rallied"],
                        rescued=metrics["rescued"],
                        installed=metrics["installed"],
                        rollCount=sum(used.values()),
                        delayed=metrics["noBrief"],
                        last=metrics["last"],
                        brief=metrics["brief"],
                        arrivedSooner=int(
                            metrics["last"] < max(first["arrived"], default=0)
                        ),
                        savedSlot=metrics["rain"]
                        < int(any(u["act"] == "rain" for u in first["flow"])),
                        slotLater=int(
                            any(
                                payer == "cleric"
                                and spell != "Create or Destroy Water"
                                and rank == 3
                                for payer, spell, rank, _ in sample["witness"]["spells"]
                            )
                        ),
                    )
                    common["savedSlot"] = int(common["savedSlot"])
                    pairs[kind, arm].update(common)
                    sheets[kind, target, arm].update(common)
                    if (
                        common["drift"]
                        or common["cardChanged"]
                        or common["rescueChanged"]
                        or common["deliveredChanged"]
                    ):
                        details.append(
                            {
                                "cohort": kind,
                                "subject": target,
                                "identity": label,
                                "seed": seed,
                                "order": arm,
                                "priorD20": prior["witness"]["checks"][0][0]
                                if arm != "enter"
                                else None,
                                "fixed": sample["rollProof"][0],
                                "priorSuccess": legacy["rallied"],
                                "success": metrics["rallied"],
                                "changedPayment": metrics["rain"] - legacy["rain"],
                                "changedReceipt": common["deliveredChanged"],
                            }
                        )
        require(not previous.read(1) and not source.read(1), "unused pair")
    require(
        len(versions) == 15 and len(sheets) == 152 * 6 and len(pairs) == 12,
        "wrong panel",
    )
    return {
        "summary": [
            dict(cohort=k, order=a, **v) for (k, a), v in sorted(pairs.items())
        ],
        "cases": [
            dict(cohort=k, subject=x, order=a, **v)
            for (k, x, a), v in sorted(sheets.items())
        ],
        "changes": details,
        "draws": [{"check": k, "faces": v} for k, v in sorted(amounts.items())],
    }


def metadata(out):
    files = [
        Path(__file__),
        Path(edition.__file__),
        Path(edition.__file__).with_name("respite_rolls.mjs"),
        Path(baseline.__file__),
    ]
    return {
        "schema": "respite-rolls-1",
        "rankEligible": False,
        "tape": sha((out / TAPE).read_bytes()),
        "prior": sha((baseline.PUBLIC / "evidence.json").read_bytes()),
        "files": {k.name: sha(k.read_bytes()) for k in files},
    }


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external output",
    )
    versions = json.loads((root / "clocks.json").read_bytes())
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=5) as fp:
        for _, program, n in versions:
            verify_bundle(root / program, program)
            packets = json.loads((root / (program + ".json")).read_bytes())
            require(len(packets) == n, "missing experiment")
            for packet in packets:
                fp.write(encode([program, *packet]) + b"\n")
    with lzma.open(out / TAPE) as fp:
        tables = groups(versions, fp)
    proof = metadata(out)
    proof.update(
        versions=versions,
        tables=[
            save(out, k, v, compress=k in ("changes", "cases"))
            for k, v in tables.items()
        ],
    )
    (out / "evidence.json").write_bytes(encode(proof) + b"\n")


def verify(root=PUBLIC):
    p = json.loads((root / "evidence.json").read_bytes())
    versions, tables = p.pop("versions"), p.pop("tables")
    require(
        p == metadata(root)
        and {v.name for v in root.iterdir()}
        == {TAPE, "evidence.json", *(s[0] for s in tables)},
        "changed inputs",
    )
    with lzma.open(root / TAPE) as fp:
        for (k, v), (f, n, h) in zip(groups(versions, fp).items(), tables, strict=True):
            require(
                f.split(".")[0] == k
                and len(v) == n
                and sha((root / f).read_bytes()) == h
                and [{a: str(b) for a, b in x.items()} for x in v] == data(root / f),
                "recheck " + k,
            )
    return len(versions)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
