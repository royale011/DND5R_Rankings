"""Inspect two unexpectedly high completion rates from the same actual combat exits."""

import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import lily_census as census
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-inspection-20261226"
RANGED = "build:战士 ／ 游侠：远程武器专家"
GLADIATOR = census.hands.GLADIATOR
DRAFT = "5b72458f0b66ba753e8dc66d9a2f88b6fe6869ae633c0db4ee8fdf7648a215be"
SCRIPTS = (
    "lily_visit",
    "lily_panel",
    "lily_engagement",
    "lily_recovery",
    "lily_dispatch",
    "outpost_gate",
    "rest",
)


def pins():
    require(
        sha(
            (
                ROOT / "data/strength/inputs/build-manuscripts" / (DRAFT + ".md")
            ).read_bytes()
        )
        == DRAFT,
        "reread selected feat",
    )
    require(
        digest(read("feats.json", "/feat/185"))
        == "04d39091bd12b301f74c669926ccf5b84287ab5393064184afc552cd1bef8866",
        "reread Magic Initiate",
    )
    require(
        digest(read("conditionsdiseases.json", "/status/2"))
        == "be5b2601e1c4b4464bdf2ffcf825626788e928f80252afdb6fb35e704df02bef",
        "check concentration",
    )
    return {
        "rankEligible": False,
        "source": sha((census.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                HERE / "lily_spot.mjs",
                HERE / "lily_focus.mjs",
                *[HERE / (k + ".mjs") for k in SCRIPTS],
            )
        },
    }


def copy(directory):
    directory.mkdir()
    for key in SCRIPTS:
        file = HERE / (key + ".mjs")
        text = file.read_text("utf8")
        if key == "lily_visit":
            hook = "if (a.card.levels.Fighter >= 2 && a.stock.wind > 0)"
            require(text.count(hook) == 1, "different tactical decision")
            text = text.replace(
                hook,
                "if (!a.card.noMind && a.card.levels.Fighter >= 2 && a.stock.wind > 0)",
            )
            require(
                sha(file.read_bytes())
                == "fd8bf77e5706e3ec1e40dc3fae002184840741c397f69d68e03fe46602649009",
                "reread actual decision order",
            )
            text = "import {prepareGuidance,wound} from './lily_focus.mjs';\n" + text
            i = text.index("  const guide = canGuide")
            j = text.index("  if (!who.spend(6))", i)
            text = (
                text[:i]
                + "  const guide=prepareGuidance(who,room,canGuide,a,crew);\n"
                + text[j:]
            )
            text = text.replace(
                "who.note('drop-guidance', canGuide.id);",
                "if(!canGuide.card.guidanceMode)who.note('drop-guidance', canGuide.id);",
            )
            text = text.replace(
                "    a.hp -= hit;", "    a.hp -= hit; wound(who,room,a,hit);"
            )
        (directory / file.name).write_text(text, "utf8")
    shutil.copyfile(HERE / "lily_focus.mjs", directory / "lily_focus.mjs")


def analyze(folder):
    before = {
        (v["identity"], int(v["wave"])): v
        for v in data(census.PUBLIC / "routes.csv.gz")
        if v["stage"] == "confirmation" and v["identity"] in (GLADIATOR, RANGED)
    }
    out = defaultdict(Counter)
    for i, name in enumerate((GLADIATOR, RANGED)):
        for b in (1, 2):
            for k in range(0, 16, 4):
                values = json.loads((folder / f"{i}-{b}-{k}").read_bytes())
                require(
                    [x["rep"] for x in values] == list(range(k, k + 4)), "replicate"
                )
                for v in values:
                    require(v["subject"] == name and v["b"] == b, "wrong actor")
                    for mode, counts in v["totals"].items():
                        require(
                            counts["count"] == v["before"]["continued"]
                            and counts["early"]
                            <= counts["five"]
                            <= counts["all"]
                            <= counts["count"],
                            "time or denominator",
                        )
                        for field, row in (("before", v["before"]), ("after", counts)):
                            for wave in (b, 0):
                                out[name, wave, mode, field].update(row)
    for name, b, mode, field in sorted(out):
        if field != "after":
            continue
        prior = before[name, b]
        original = out[name, b, mode, "before"]
        now = out[name, b, mode, field]
        require(
            original["joined"] == int(prior["entered"])
            and original["complete"] == int(prior["all"])
            and now["count"] == int(prior["started"]),
            "changed approach",
        )
        if mode == "active":
            require(
                all(now[k] == int(prior[k]) for k in ("all", "equal", "lost")),
                "different observed path",
            )
        yield dict(
            identity=name,
            wave=b,
            choice=mode,
            n=prior["n"],
            priorDoor=original.get("entered", ""),
            priorStart=original.get("started", ""),
            priorAll=original.get("all", ""),
            door=original["joined"],
            **now,
            rankEligible=False,
        )


def simulate(roster, runs, folder, n):
    require(
        not folder.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (roster, runs, folder)
        )
        and 1 <= n <= 16,
        "external",
    )
    require(
        census.trial.room.exact.run() == sha((roster / "party.json").read_bytes()),
        "missing roster",
    )
    rows = json.loads((roster / "party.json").read_bytes())["rows"]
    folder.mkdir()
    copy(folder / "runtime")
    jobs = []
    for i, name in enumerate((GLADIATOR, RANGED)):
        [index] = [j for j, q in enumerate(rows) if q[0] == name]
        for b in (1, 2):
            for k in range(0, 16, 4):
                key = f"{i}-{b}-{k}"
                jobs.append(
                    Job(
                        key,
                        [
                            "node",
                            str(HERE / "lily_spot.mjs"),
                            str(runs),
                            str(roster / "party.json"),
                            str(folder / "runtime"),
                            str(folder / key),
                            str(index),
                            str(b),
                            str(k),
                            str(k + 4),
                        ],
                        timeout=900,
                    )
                )
    for e in run_jobs(jobs, n):
        require(
            not e.error and not e.timed_out and e.exitcode == 0,
            e.key + " " + e.stderr.decode()[-512:],
        )


def publish(folder, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    receipt = pins()
    results = list(analyze(folder))
    out.mkdir()
    receipt["data"] = save(out, "choices", results)
    (out / "evidence.json").write_bytes(encode(receipt))


def audit():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    f, n, h = m.pop("data")
    require(
        m == pins()
        and f == "choices.csv"
        and n == len(data(PUBLIC / f)) == 36
        and sha((PUBLIC / f).read_bytes()) == h,
        "examine sensitivity",
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        roster, runs, folder, out = map(Path, sys.argv[1:5])
        require(
            census.signature(runs, census.hands.lily_people.load(roster))
            == census.audit(),
            "different resources",
        )
        simulate(roster, runs, folder, int(sys.argv[5]))
        publish(folder, out)
