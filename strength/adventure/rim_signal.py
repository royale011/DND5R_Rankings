"""Hold the commitment to attack fixed while testing a brief warning."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import niche_ledger as authority
from . import niche_proof as proof
from . import niche_report as parent
from . import rim_alert as sim
from . import turn_tables as table
from .chain_catalog import read, require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/niche-signal-20261223"
FIELDS = ("cargo", "hostage", "openHostage", "safe", "dead", "unknown", "score")
ACTS = ("regular", "quiet", "whisper", "screened")
STATS = (
    "n",
    "members",
    "inRange",
    "alerted",
    "changed",
    "danger",
    "onTime",
    "penalty",
    "laterLeader",
    "differentOrder",
)


def basis():
    source = [Path(__file__), Path(sim.__file__), parent.PUBLIC / "evidence.json"]
    pins = [
        ("book/book-xdmg.json", "/bookData/0/data/1/entries/8/entries/5/entries/4"),
        ("book/book-xphb.json", "/bookData/0/data/1/entries/16/entries/2/entries/2"),
        (
            "book/book-xphb.json",
            "/bookData/0/data/1/entries/16/entries/2/entries/3/entries/2",
        ),
    ]
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in source} | {
        a + "#" + k: digest(read(a, k)) for a, k in pins
    }


def moment(x):
    return next(v for v in x["trace"] if v["type"] == "rim-decision")


def order(x):
    turns = next(c for c in x["turnLedger"] if c["name"] == "h8")["turns"]
    return [t["seat"] for t in turns if t["rd"] == 1 and t["phase"] == "turn"]


def trace(label, key, initial, plays, pin, side):
    baseline = plays["quiet"]
    require(set(plays) == set(sim.MODES), "missing instruction")
    ref = moment(initial)
    s = ref["study"]
    q = initial["q"]
    require(
        not s["found"]
        and s["warning"]
        and s["view"]["seen"]
        and s["route"] in ("back", "enter"),
        "not a warning",
    )
    if s["route"] == "enter":
        require(
            all(
                initial[k] == baseline[k]
                for k in (
                    "objectives",
                    "crew",
                    "turnLedger",
                    "roomLog",
                    "cost",
                    "delivered",
                    "cargo",
                )
            ),
            "same plan differed",
        )
    rolled = [roll(q["seed"], 6, "niche-whisper", ref["order"][0], i) for i in (0, 1)]
    reach = 5 * sum(rolled)
    risk = [g["id"] for g in s["checks"] if g["line"] and g["distance"] <= reach]
    present = [
        v
        for v, d in zip(ref["order"][1:], ref["heights"][1:], strict=True)
        if d <= reach
    ]
    require(len(present) > 0 or len(ref["order"]) == 1, "whisper lost")
    row = {
        "branch": label,
        "leaf": key,
        "level": q["level"],
        "grid": q["grid"],
        "side": side,
        "seed": q["seed"],
        "face": proof.day.slotkey(initial)[2],
        "code": pin,
        "fromHero": s["head"],
        "when": ref["end"],
        "n": 1,
        "members": len(ref["order"]) - 1,
        "reach": reach,
        "inRange": len(present),
        "wouldLeave": int(s["withdraw"]),
        "alarm": " ".join(risk),
        "danger": int(bool(risk)),
        "recipients": " ".join(present),
    }
    raw = initial["trace"]
    before = raw[: raw.index(ref)]
    for mode, x in [("regular", initial), *plays.items()]:
        action = moment(x)
        if mode != "regular":
            require(
                x["q"]
                == q | {"signal": mode, "rim": {"mode": "embers", "policy": "press"}},
                "unknown policy",
            )
            frames = x["trace"]
            i = frames.index(action)
            m = int(mode != "quiet")
            require(
                frames[: i - m] == before
                and action["time"] == ref["time"]
                and action["body"] == ref["body"]
                and action["study"]
                == s | {"policy": "press", "withdraw": False, "route": "enter"},
                "changed observation",
            )
            start, opening = proof.entry(x)
            require(
                start == ref["end"]
                and opening["warned"]
                and opening["line"] == ref["order"]
                and not x["retreat"]
                and action["time"] == sim.play.anchor(x)["time"],
                "free turn",
            )
            targets = [] if mode == "quiet" or mode == "screened" and risk else present
            if m:
                evidence = {
                    "dice": rolled,
                    "reach": reach,
                    "alarm": risk,
                    "received": present,
                    "friends": targets,
                    "words": "ambush",
                }
                require(
                    action["message"] == evidence
                    and frames[i - 1] == evidence | {"type": "whisper", "time": start},
                    "unheard call",
                )
            require(
                sim.play.anchor(x)["rim"]["friends"] == targets,
                "cannot transfer knowledge",
            )
            if not targets:
                require(
                    x["turnLedger"] == baseline["turnLedger"]
                    and x["objectives"] == baseline["objectives"],
                    "unheard message changed initiative",
                )
            proof.day.timeline.episodes(x)
        val = authority.body(
            mode, "aid-main" if side == "full" else "aid-" + str(q["level"]), x
        )
        row[mode + "_history"] = digest(x)
        for name in FIELDS:
            row[mode + "_" + name] = val[name]
    vulnerable = [v for v in present if v != "cleric"]
    gain = len(vulnerable)
    # Passive Perception 15 for the priest, 12 or 13 for the other seats.
    row.update(
        alerted=gain,
        onTime=gain if not risk else 0,
        penalty=sum(v != "cleric" for v in ref["order"][1:]),
        changed=int(baseline["turnLedger"] != plays["whisper"]["turnLedger"]),
        laterLeader=int(s["withdraw"]),
        differentOrder=int(order(baseline) != order(plays["whisper"])),
    )
    return row


def totals(records):
    agg = defaultdict(Counter)
    tags = {s: p for p in ("A", "B") for s in table.town_tables.seeds[p]}
    unique = set()
    for row in records:
        b = row["branch"]
        k = (b, row["leaf"])
        require(k not in unique, "duplicate signal")
        unique.add(k)
        w = table.dose(row["face"])
        for part in ("all", tags[int(row["seed"])]):
            c = agg[
                "main" if b in ("sample", "repeat") else b,
                row["level"],
                row["grid"],
                part,
                row["side"],
            ]
            for label in STATS:
                c[label] += w * F(row[label])
            for action in ACTS:
                for name in FIELDS:
                    c[action + "_" + name] += w * F(row[action + "_" + name])
    return [
        dict(group=b, level=lv, grid=g, part=p, side=t, **c)
        for (b, lv, g, p, t), c in sorted(agg.items())
    ]


def verified(folder=PUBLIC):
    prev = parent.verified()
    m = json.loads((folder / "evidence.json").read_bytes())
    require(
        m["inputs"] == basis()
        and m["scoresWritten"] is m["rankEligible"] is False
        and m["primary"] == parent.captive_report.primary(prev, m["geometry"])
        and len(m["tables"]) == 2,
        "stale relay study",
    )
    for check, (file, n, h) in zip(
        ("records.csv", "totals.csv"), m["tables"], strict=True
    ):
        require(
            check == file
            and n == len(parent.captive_report.data(folder / file)) > 0
            and h == sha((folder / file).read_bytes()),
            "incomplete whisper",
        )
    return m


def emit(source, root, out):
    require(
        all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out, source)
        ),
        "external",
    )
    parent.verified()
    probes = authority.recover(source)
    registered = sim.play.prior.selected()
    records = []
    meta = {
        "inputs": basis(),
        "geometry": {},
        "scoresWritten": False,
        "rankEligible": False,
    }
    batches = defaultdict(list)
    where = {}
    for stage, k, initial, file, prog in sim.requests(root):
        data = json.loads(gzip.decompress(file.read_bytes()))
        require(not data["same"] and not data["baseline"], "unexpected baseline")
        rec = registered[k]
        for label, x in data["arms"].items():
            authority.prior.SCOUT.review.proof.verify(
                x,
                probes[
                    authority.prior.SCOUT.review.book.v.address(initial), rec["side"]
                ],
                rec["side"],
            )
            batches[stage, prog.name, label].append(x)
        where[prog.name] = prog.parent.parent
        records.append(trace(stage, k, initial, data["arms"], prog.name, rec["side"]))
    for (stage, h, key), group in batches.items():
        authority.prior.SCOUT.review.geometry(
            group, meta, stage + "/" + h + "/" + key, where[h], h
        )
    require(len(records) == 98, "missing sighting")
    meta["primary"] = parent.captive_report.primary(parent.verified(), meta["geometry"])
    out.mkdir(exist_ok=True, parents=True)
    meta["tables"] = [
        save(out, "records", records),
        save(out, "totals", totals(records)),
    ]
    (out / "evidence.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n"
    )
    verified(out)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
