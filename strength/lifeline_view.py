"""Offline comparison of actual exits, matched alternatives and people still in danger."""

import argparse
import base64
import csv
import gzip
import json
import re
from pathlib import Path

from .adventure import lifeline_bank as bank
from .adventure import lifeline_report as report
from .adventure.chain_catalog import require
from .adventure.live_pilot import sha
from .storage import ROOT

UI = Path(__file__).parent / "weight-preview/lifeline.html"
PAGE = ROOT / "docs/weight-preview/lifeline.html"
MEASURES = (
    "safe",
    "personal",
    "others",
    "open",
    "dead",
    "patrol",
    "patrolOpen",
    "patrolDead",
    "joined",
    "trip",
    "presentCount",
    "own",
    "full",
    "partial",
    "afterDeath",
    "cast",
    "scroll",
    "start",
    "released",
    "backups",
    "multi",
    "n",
    "station",
)
COUNTS = (
    "n",
    "paid",
    "recovered",
    "operator",
    "laterAfterNoOperator",
    "person",
    "split",
    "unsettled",
    "cleared",
    "nextIntactHandoff",
    "leaveTeam",
    "waitTeam",
    "leaveGuard",
    "waitGuard",
    "leaveJoined",
    "waitJoined",
    "noFall",
)


def labels():
    # Only names, never past grades, form the display dictionary.
    index = (PAGE.parent / "index.html").read_text()
    match = re.search(r'<script id="model" type="application/octet-stream">([A-Za-z0-9+/=]+)</script>', index)
    papers = json.loads(gzip.decompress(base64.b64decode(match[1])))["subjects"]
    result = {
        r[0]: (re.sub(r"（[^）]+）总评$", "", r[1]) if r[3] == "base" else r[1], r[2], r[4]) for r in papers
    }
    result.update({"Ref": ("普通替补", "Ref", "替补"), "13": ("十三本职等份", "13", "本职")})
    return result


def model(folder=report.PUBLIC):
    audit = report.public(folder)
    prior = labels()
    series = {}
    groups = {}
    twins = set()
    with (folder / "shared.csv").open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream):
            twins.add((r["identity"], r["variant"]))
    with gzip.open(folder / "roster.csv.gz", "rt", encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream):
            key, tag = r["identity"], r["variant"]
            id = key + "@" + tag
            title, base, source = prior[key]
            if tag and tag != "default":
                title += " · " + tag
            if base not in ("构筑", "Ref", "13"):
                base = (
                    prior[base][0]
                    if base in prior
                    else next(
                        (
                            name
                            for key, (name, cls, _) in prior.items()
                            if key.startswith("base:") and cls == base
                        ),
                        base,
                    )
                )
            groups[id] = [title, base, source, r["role"], int((key, tag) in twins)]
            slot = r["plan"] + "|" + r["mode"]
            require(slot not in series.setdefault(id, {}), "duplicate view")
            series[id][slot] = [int(r[k]) for k in MEASURES]
    require(
        len(groups) == 549
        and all(
            set(x) == {p + "|" + m for p in bank.PLANS for m in ("square", "alternating")}
            for x in series.values()
        ),
        "missing profession",
    )
    windows = {}
    with (folder / "delay.csv").open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream):
            if r["group"] != "base":
                continue
            key = "|".join(r[k] for k in ("sample", "mode", "condition"))
            require(key not in windows, "duplicate condition")
            windows[key] = {k: int(r[k]) for k in COUNTS}
    talk = {}
    for patch, table in (("approach", "tables"), ("consent", "files")):
        base = folder / patch
        info = json.loads((base / "audit.json").read_bytes())
        require(
            not info["rankEligible"]
            and info.get("parent", info.get("prior")) == sha((folder / "audit.json").read_bytes()),
            "different trials",
        )
        for f, n, h in info[table]:
            require(n > 0 and sha((base / f).read_bytes()) == h, "changed supplement " + f)
    with (folder / "approach/contact.csv").open(encoding="utf-8-sig") as stream:
        movement = {
            v["mode"] + "|" + v["plan"]: {
                k: int(v[k]) for k in ("n", "changed", "held", "lost", "team", "militia")
            }
            for v in csv.DictReader(stream)
        }
    require(len(movement) == 8, "missing approach")
    for path in (folder / "consent.csv", folder / "consent/consent.csv"):
        with path.open(encoding="utf-8-sig") as stream:
            for r in csv.DictReader(stream):
                key = "|".join(r[k] for k in ("identity", "arm", "mode"))
                require(key not in talk and r["identity"] + "@" in groups, "unmatched speaker")
                talk[key] = {
                    k: int(r[k])
                    for k in (
                        "n",
                        "any",
                        "attempts",
                        "rolls",
                        "passes",
                        "full",
                        "carried",
                        "patrol",
                        "team",
                        "joined",
                    )
                }
                talk[key]["patrolPP"] = float(r["patrolPP"])
    require(len(talk) == 352, "missing requests")
    return {
        "talk": talk,
        "movement": movement,
        "groups": groups,
        "rows": series,
        "columns": MEASURES,
        "windows": windows,
        "primary": audit["primary"],
    }


def render(folder=report.PUBLIC):
    body = UI.read_text()
    require(body.count("@@RESULT@@") == 1, "template mismatch")
    return body.replace(
        "@@RESULT@@",
        json.dumps(model(folder), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = render()
    if args.output:
        args.output.write_bytes(payload)
    else:
        require(PAGE.read_bytes() == payload, "stale viewer")
    print(len(payload))
