"""Authenticate the H8 forks. Activation is conditional, allocation is by road opening."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import niche_play as run
from . import niche_proof as proof
from . import turn_population_report as prior
from . import turn_road_review as day
from .chain_catalog import require
from .cordon_grants import roll
from .ritual_trials import load, record
from .validation import digest


def body(arm, phase, x):
    val = prior.SCOUT.review.book.facts(x, phase, "fresh", arm, None, None)
    return dict(
        life=val["life"],
        end=x["parley"] or x["stop"] or "",
        cut=x["cut"],
        signed=x["cargo"] or "",
        **prior.values(val),
    )


def window(x, decision):
    result = {
        k: 0
        for k in (
            "coverSeconds",
            "headWait",
            "slowBelow",
            "loudBelow",
            "noticedBelow",
            "canReach",
            "posted",
            "alreadyWarned",
            "early",
            "upper",
            "late",
        )
    }
    if not decision:
        return result
    sight = decision["study"]
    active = any(g["id"] == "Ripper" for g in sight["checks"])
    heard = [
        m
        for m in sight["cues"]["traces"]
        if m["heard"] and decision["from"] - m["when"] >= 6
    ]
    result["early"] = int(
        bool(active and heard and not sight["cues"]["warned"] and not sight["warning"])
    )
    ret = x["retreat"]
    if not ret:
        return result
    # Exposure is certain at the instant of a detected peek. For a
    # completed, unnoticed peek, bound how long the lead waits to climb
    # back down. The upper niche may still shield a crouching scout.
    head = sight["head"]
    begin = ret["at"]
    lead = next((t["before"] for t in ret["down"] if t["id"] == head), None)
    result["upper"] = int(decision["heights"][0] == 0)
    if lead is None:
        result["late"] = 1
        return result
    result["coverSeconds"] = lead - begin
    result["headWait"] = int(lead - begin >= 6)
    result["alreadyWarned"] = int(bool(sight["cues"]["warned"] or sight["warning"]))
    result["posted"] = int(any(t["type"] == "inspect-noise" for t in x["trace"]))
    new = {}
    for m in ret["down"]:
        if m["id"] == head:
            break
        if m["result"] == "slow":
            new.setdefault("scrape", m["before"] + 60)
            result["slowBelow"] = 1
        elif m["result"] == "fall":
            new.setdefault("fall", m["before"] + 6)
    result["loudBelow"] = int(bool(new))
    if not active:
        return result
    # Independent audit of a *new* noise made descending. This projection
    # never grants a free attack, confirmed discovery, or a successful rescue.
    for kind, at in new.items():
        faces = [
            roll(x["q"]["seed"], 20, "shaft-return", kind, "Ripper", j)
            for j in range(2)
        ]
        if max(faces) + 3 >= 15:
            result["noticedBelow"] = 1
            if lead - at >= 6 and not (result["early"] or result["alreadyWarned"]):
                result["canReach"] = 1
    return result


def make(ref, arm, x, phase, token, p):
    sale = body(arm, phase, x)
    old = run.anchor(x)
    at = old and old["contact"]
    key = {"leaf": ref, "choice": arm, "actual": token, "history": digest(x)}
    info = p["study"] if p else {}
    a = info.get("view", {})
    seen = a.get("seen", [])
    ret = x["retreat"] if p else None
    metrics = {
        "offered": int(bool(p)),
        "clock": p["from"] if p else "",
        "last": p["end"] if p else "",
        "time": at if at is not None else "",
        "armor": int(bool(info.get("mail"))),
        "head": info.get("head", ""),
        "fit": sum(t["fit"] for t in a.get("members", [])),
        "healer": int(any(t["aid"] for t in a.get("members", []))),
        "detected": int(bool(info.get("found"))),
        "observers": len(info.get("found", [])),
        "warning": int(bool(info.get("warning"))),
        "close": int(bool(info.get("rawHide"))),
        "hidden": int((info.get("hide") or 0) >= 15),
        "hide": info.get("hide") if info.get("hide") is not None else "",
        "damage": sum(
            m["damage"]
            for m in x["trace"]
            if ret
            and m["type"] == "shaft"
            and m["direction"] == "down"
            and not m.get("paidFall")
        ),
        "actualGuards": p["above"] if p else 0,
        "heard": int(a.get("growl", False)),
        "vocal": int(info.get("vocal", False)),
        "seen": int(bool(seen)),
        "seenCount": len(seen),
        "sawAmbush": int(any(z["waiting"] for z in seen)),
        "checked": int(bool(info.get("checks"))),
        "spottedBy": " ".join(info.get("found", [])),
        "recognized": " ".join(v["kind"] for v in seen),
        "withdraw": int(bool(ret)),
        "forced": int(bool(info.get("found")) and proof.decide(a, arm.split("-")[1])),
        "contact": int(bool(old)),
        "fullReturn": int(sale["life"] == "VVVV"),
        "waited": int(bool(ret and any(m["cost"] == 600 for m in ret["down"]))),
        "lossOnWayBack": int(
            bool(ret and sale["dead"] > sum(v[1] for v in ret["before"]))
        ),
        "fullyHidden": int(bool(p and info["rawHide"] and not info["found"])),
    }
    return key | metrics | sale | window(x, p)


def recover(src):
    pop = prior.SCOUT.review
    old = pop.base.public()
    probes = {
        (pop.book.v.address(x), side): x
        for side in ("full", "ref")
        for x in load(src / "starts", side)
    }
    for name, (_, h, _, _) in old["probes"].items():
        revised = load(src / "comparison", name.split("/")[-1])
        require(digest(revised) == h, "different reference")
        for x in revised:
            probes[pop.book.v.address(x), "ref"] = x
    return probes


def inspect_set(source, root, stage, partial=False):
    require(
        stage in ("extra", "sample", "repeat")
        and all(not k.resolve().is_relative_to(ROOT.resolve()) for k in (source, root)),
        "scratch",
    )
    meta = {"geometry": {}, "blocks": {}}
    observations = []
    witnesses = []
    registered = run.prior.selected()
    originals = {
        t["receipt"]: t
        for t in prior.rows("receipts")
        if t["mode"] == ("more" if stage == "extra" else "first")
    }
    questions = run.scenarios(stage)
    desired = {"-".join(t) for t in questions}
    probes = recover(source)
    for label, path, phase, items in run.select(source, stage):
        prog = run.assemble(path, phase, root)
        floor = day.previous.book.evidence.floor(root, prog.name)
        branch = {}
        stamps = []
        for ref, orig in items.items():
            file = run.address(root, prog, ref)
            if partial and not file.exists():
                continue
            snap = json.loads(gzip.decompress(file.read_bytes()))
            base = snap["baseline"]
            sample = registered[ref]
            table = originals[ref]
            side = sample["side"]
            require((base is not None) == (stage == "extra"), "invented fourth attempt")
            if base:
                require(
                    digest(dict(base, deferred=None)) == table["variant"]
                    and base["q"] == orig["q"] | {"additional": True},
                    "extra attempt changed",
                )
            else:
                require(
                    ref == digest(orig) == table["variant"], "pre-existing run changed"
                )
                base = orig
            require(
                base["q"]["grid"] == sample["grid"]
                and run.anchor(base)
                and set(snap["arms"]) | set(snap["same"]) == desired
                and not (set(snap["arms"]) & set(snap["same"])),
                "partial variants",
            )
            require(set(snap["same"].values()) <= set(snap["arms"]), "unobserved alias")
            results = {}
            sid = prior.SCOUT.review.book.v.address(orig)
            for key, x in snap["arms"].items():
                p = proof.inspect(base, x, key, side)
                prior.SCOUT.review.proof.verify(x, probes[sid, side], side)
                results[key] = p
                witness = x["q"]
                ident = (
                    int(sample["level"]),
                    int(sample["seed"]),
                    int(sample["face"]),
                    key,
                )
                mode = witness["grid"]
                batch = branch.setdefault(mode, {})
                require(ident not in batch, "duplicate roll")
                batch[ident] = (x, p)
                if p:
                    witnesses.append({"leaf": ref, "key": key, "point": p})
                observations.append(make(ref, key, x, phase, key, p))
            for alias, src in snap["same"].items():
                p = results[src]
                view = p["study"]["view"]
                role, attitude = alias.split("-")
                require(
                    src.split("-")[0] == role
                    and (
                        p["study"]["found"]
                        or proof.decide(view, attitude) == p["study"]["withdraw"]
                    ),
                    "different decision",
                )
                observations.append(make(ref, alias, snap["arms"][src], phase, src, p))
            stamps.append([ref, digest(snap)])
        if stamps:
            whole = set().union(*(s.keys() for s in branch.values()))

            def audit(mode, identity, payload, floor=floor):
                if payload is None:
                    return
                x, m = payload
                prior.SCOUT.review.proof.field(mode, floor, x)
                if m:
                    proof.geometry(floor, mode, m["study"])

            # A conditional trigger isn't guaranteed in both geometries. The
            # two full enrollment ledgers below still require matching starts.
            meta["geometry"][label] = proof.grid.choose(
                {
                    mode: {i: branch.get(mode, {}).get(i) for i in whole}
                    for mode in proof.grid.MODES
                },
                audit,
            )
            meta["blocks"][label] = [len(stamps), digest(stamps), prog.name]
            print("checked", stage, label, len(stamps), flush=True)
    require(
        len(observations) == sum(v[0] for v in meta["blocks"].values()) * len(desired),
        "wrong cohort",
    )
    return {"rows": observations, "views": witnesses, "meta": meta}


if __name__ == "__main__":
    home, root = map(Path, sys.argv[1:3])
    stage = sys.argv[3]
    partial = "partial" in sys.argv
    result = inspect_set(home, root / stage, stage, partial)
    if not partial:
        record(root, "inspected-" + stage, result)
    print(stage, len(result["rows"]), len(result["views"]))
