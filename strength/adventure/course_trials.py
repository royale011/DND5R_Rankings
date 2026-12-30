"""Controlled comparisons for actively recording a journey. No assumed play frequencies."""

import argparse
from pathlib import Path

from . import course_edition as edition
from . import relief_response as study
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

BATCHES = (6433259, 6609523)
SEEDS = tuple(start + i for start in BATCHES for i in range(16))
ARMS = edition.base.ARMS


def cases(seed):
    (template,) = [
        q for q in study.trials.original.cases(seed) if q["label"] == "outside"
    ]

    def case(
        label,
        *,
        opening="locks",
        book="carried",
        study="team",
        corridor="screened",
        landing="clear",
        **policy,
    ):
        field = {"opening": opening, "book": book, "study": study}
        return {
            "label": label,
            "world": dict(
                template["world"], field=field, corridor=corridor, landing=landing
            ),
            "policy": dict(template["policy"], rain="closing", **policy),
        }

    return [
        case("active"),
        case("private", notes="view"),
        case("no-report", tell=False),
        case("no-consult", consult=False),
        case("no-briefing", shareRoute=False),
        case("legacy-plan", study="coordinate"),
        case("independent", study="eye"),
        case("independent-view", study="eye", notes="view"),
        case("unavailable", book="lodging"),
        case("no-rest", rest=False),
        case("standard", opening="standard"),
        case("standard-view", opening="standard", notes="view"),
        case("standard-no-rest", opening="standard", rest=False),
        case("keep-door", opening="keep-door"),
        case("keep-door-view", opening="keep-door", notes="view"),
        case("keep-door-save-pact", opening="keep-door", intent="save-pact"),
        case("prior-eye", opening="recon", rest=False),
        case("prior-eye-no-book", opening="recon", book="lodging", rest=False),
        *[case(f"lost-{k}", notes=k) for k in (1, 13, 33)],
        case("obstructed", corridor="blocked"),
        case("unknown", corridor="unmeasured"),
        case("observed-risk", corridor="investigate"),
        case("occupied", landing="rockfall"),
        case("changed", landing="late"),
        case("changed-both", opening="keep-door", landing="late"),
        case("wizard-only", caster="wizard"),
    ]


def requests():
    tasks = [case for n in SEEDS for case in cases(n)]
    require(
        len({(q["label"], q["world"]["seed"]) for q in tasks}) == len(tasks) == 28 * 32,
        "incomplete cases",
    )
    return tasks


def run(work, workers):
    require(
        not work.is_relative_to(ROOT) and not work.exists(),
        "new external work directory required",
    )
    work.mkdir(parents=True)
    tasks = requests()
    packs = edition.cold(work)
    records = {}
    for arm, folder in packs.items():
        print(arm, folder.name, len(tasks), flush=True)
        rows = study.launch.jobs(
            [*study.launch.NODE, str(folder / "verify.mjs"), str(folder)],
            tasks,
            workers,
            3,
        )
        verify_bundle(folder, folder.name)
        require(
            [(r["seed"], r["label"], r["witness"]["kind"]) for r in rows]
            == [(q["world"]["seed"], q["label"], arm) for q in tasks],
            "wrong arm",
        )
        records[arm] = {"folder": folder.name, "records": digest(rows)}
        write(work / (arm + ".jsonl"), study.launch.lines(rows))
    write(
        work / "runs.json",
        encode(
            {
                "plan": digest(tasks),
                "parents": edition.PARENTS,
                "arms": records,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.work.resolve(), a.workers)
