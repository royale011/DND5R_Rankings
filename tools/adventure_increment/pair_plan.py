"""An admission proof for one pinned front-door program, before running any world."""

from pathlib import Path
import copy, sys, json, hashlib
from fractions import Fraction as F
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.adventure.continuity_edition import opened
from stage_opening import SUB
from cast_ledger import make, book

HERE = Path(__file__).parent
PRIOR = "609390269816324b27f1981303a4e690836dc5ff4f227f9c57d2cd3845261a84"
RUNNER = "cf4b092a033b92bef2880ea78fe102d8a3621dd8ef15d2bcd0f838ad21d248b4"
INPUT = "d229fae80d627f6a30cfdc96024c6d84f74c005431cb4e1044eb06237b8ec05f"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def physical(edition, runner, choice, sheet, permit):
    # Only this fixed program. The preparation planner receives its own
    # exact, unmodified profile. Nobody initiates a rest or swaps spells.
    require(edition == book()["edition"] and runner == RUNNER, "unsupported executor")
    v = copy.deepcopy(choice)
    info = sheet.copy()
    require(
        v["sourceId"] == sheet["sourceId"] == permit["issuer"]
        and v["level"] == 3
        and F(str(v["familyWeight"])) == F(sheet["mass"]),
        "detached source",
    )
    require(
        v["profile"]["cls"] == sheet["cls"] and len(v["profile"]["save"]) == 6,
        "physical history",
    )
    require(
        "subclass" in v
        and "transactionAccess" in v
        and "martial" not in v
        and not v.get("tome"),
        "unreviewed branch",
    )
    for parent in ("access", "transactionAccess"):
        binding = v[parent]
        require(binding["family"] == v["family"], "wrong source family")
        del binding["family"], binding["profile_sha256"]
    for key in (
        "family",
        "familyWeight",
        "sourceId",
        "pointer",
        "accessPointer",
        "accessSha256",
    ):
        del v[key]
    del info["mass"], info["sourceId"]
    order = v["profile"]["releasable"]
    require(
        type(order) is list and all(type(s) is str for s in order),
        "unsupported sequence",
    )
    # Multiset comparison ONLY here. No order in either input or compiled
    # transaction plan is changed by dispatch.
    v["profile"]["releasable"] = sorted(order)
    return encode([edition, runner, v, info, permit["rights"]])


def same_opening(x, y):
    if x.keys() != y.keys() or set(x) != {
        "seed",
        "picks",
        "hero",
        "index",
        "role",
        "ruler",
        "weight",
    }:
        return False
    i = x["hero"]
    if type(i) is not int or not 0 <= i < 4:
        return False
    if len(x["picks"]) != 4 or len(y["picks"]) != 4:
        return False
    if x["picks"][i] == y["picks"][i]:
        return False
    a, b = copy.deepcopy(x), copy.deepcopy(y)
    a["picks"][i] = None
    b["picks"][i] = None
    del a["weight"], b["weight"]
    return encode(a) == encode(b)


def same_combatant(a, b):
    # For the L13 negative control even an isolated one-point save delta
    # is decisive. No family-order exception is granted outside 1E.
    return (
        len(a) == len(b) == 12
        and len(a[1]) == len(b[1]) == 6
        and encode(a) == encode(b)
    )


def witnesses(deck):
    hands = json.loads((deck / "hands/openings.json").read_bytes())
    roster = [x for x in hands if x["key"] == SUB[1] and x["level"] == 13]
    attacks = dict(json.loads((deck / "arms/sums.json").read_bytes()))
    a, b = [attacks[roster[i]["source"]] for i in (0, 3)]
    check = copy.deepcopy(a)
    check[1][4] -= 1
    require(
        a[1][4] == 10
        and b[1][4] == 9
        and same_combatant(a, copy.deepcopy(a))
        and not same_combatant(a, b)
        and not same_combatant(a, check)
        and check[:1] + check[2:] == a[:1] + a[2:],
        "dropped save",
    )
    return dict(
        index=531,
        source=[digest(v) for v in (a, b, check)],
        wisdom=[x[1][4] for x in (a, b, check)],
        accepted=[False, False],
    )


def issue(edition, orders, deck):
    # Fail closed even when the archived score happens to be identical.
    active = sha(orders / "run.mjs")
    require(
        active == RUNNER
        and sha(orders / "all.json") == INPUT
        and make(edition) == book(),
        "changed inputs",
    )
    files = opened(edition)
    rows = json.loads(files["packet.json"])["selections"]
    kits = json.loads(files["adventure/rotation.json"])["sheets"]
    body = (
        files["adventure/mountain_turns.mjs"] + files["adventure/mountain_policy.mjs"]
    )
    require(
        b"releasable" not in body
        and b"familyWeight" not in body
        and b".sourceId" not in files["adventure/mountain_policy.mjs"],
        "new choice semantics",
    )
    series = json.loads((orders / "all.json").read_bytes())
    pending = {}
    for req in series:
        if req["role"] in SUB[1:]:
            pending.setdefault((req["index"], req["role"], req["ruler"]), []).append(
                req
            )
    semantics = {}
    groups = []
    for examples in pending.values():
        a, b = examples
        for q in examples:
            k = q["picks"][q["hero"]]
            require(
                k in rows
                and rows[k]["identity"] == q["role"]
                and kits[k]["mass"] == q["weight"],
                "wrong receipt",
            )
            if k not in semantics:
                semantics[k] = physical(
                    edition.name, active, rows[k], kits[k], book()["picks"][k]
                )
        key = a["picks"][a["hero"]]
        peer = b["picks"][b["hero"]]
        accept = same_opening(a, b) and semantics[key] == semantics[peer]
        require(F(a["weight"]) + F(b["weight"]) == 1, "weights")
        groups.append([a, b, accept])
    require(len(groups) == 2288, "missing choices")
    return groups, dict(
        program=edition.name,
        driver=active,
        orders=INPUT,
        eligibility=digest(groups),
        semantics={k: hashlib.sha256(v).hexdigest() for k, v in semantics.items()},
        saveControl=witnesses(deck),
        rankEligible=False,
    )


if __name__ == "__main__":
    pairs, statement = issue(*map(Path, sys.argv[1:4]))
    out = Path(sys.argv[4])
    out.mkdir()
    (out / "jobs.json").write_bytes(encode(pairs))
    (out / "before.json").write_bytes(encode(statement))
    print([(k, sum(a["role"] == k and ok for a, b, ok in pairs)) for k in SUB[1:]])
