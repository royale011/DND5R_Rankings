"""Rebuild the accepted linear baseline once, from the pinned roster and full precision scores."""

from __future__ import annotations
import argparse, hashlib, json
from collections import Counter
from .storage import PUBLIC, checksum, write_json
from .scoring import Scores
from .scope import public_keys
from .runtime import data_folder

PREVIOUS = PUBLIC / "percentiles/official-subclasses-equal-class-2026-12-04-v1.json"
REFERENCE_ID = "official-subclasses-equal-class-2026-12-05-linear-v3"
EDITION = "v2.41.4-strength-602518e4ec911ddb"


def digest(d):
    return hashlib.sha256(
        json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def rebuild():
    previous = json.loads(PREVIOUS.read_bytes())
    if digest(previous) != "c81d2ac3b0b9276f186e3200f703c2ef1437f3a1ac329fc6a720d8c32d024748":
        raise ValueError("Unexpected reference roster")
    root = data_folder(version=EDITION)
    eligible = public_keys(root)
    records = Scores(root).evaluate()
    # Keep the query population (including private comparisons) strictly outside
    # the calibration. Verify each frozen member against public source authority.
    import csv
    with (root / "public-scope.csv").open(encoding="utf-8-sig", newline="") as stream:
        official = {row["identity"] for row in csv.DictReader(stream)
                    if row["status"] == "included" and row["authority"] in
                    {"wotc_official", "wotc_official_digital"}}
    roster = {row["identity"]:row["class"] for row in previous["official_subclasses"]}
    eligible_official = {k:r.subject.class_name for (k,t),r in records.items()
                         if t==1 and k in official and r.subject.kind=="subclass" and r.subject.shelf=="same"}
    if roster != eligible_official:
        raise ValueError("The official-only reference differs from public source authority")


    def lookup(k, t):
        r = records[k, t]
        if k not in eligible or r.subject.shelf != "same" or r.subject.kind != "subclass":
            raise ValueError((k, t))
        return r.primary.continuous

    subjects = [
        dict(item, scores=[lookup(item["identity"], t) for t in range(1, 5)])
        for item in previous["official_subclasses"]
    ]
    if len(set(r["identity"] for r in subjects)) != 143 or len(set(r["class"] for r in subjects)) != 13:
        raise ValueError("Official cohort changed")
    published = {}
    for t in range(1, 5):
        xs = Counter(
            r.primary.continuous
            for (k, j), r in records.items()
            if t == j and k in eligible and r.subject.shelf == "same"
        )
        if sum(xs.values()) != [559, 559, 537, 537][t - 1]:
            raise ValueError("Printed cohort changed")
        published[str(t)] = [list(pair) for pair in sorted(xs.items())]
    return dict(
        schema=2,
        status="accepted",
        approved_date="2026-12-05",
        reference_id=REFERENCE_ID,
        release=EDITION,
        manifest_sha256=checksum(root / "release.json"),
        score_format="score-percentile-v3",
        class_weight=previous["class_weight"],
        ties='highest score and above receive P100, otherwise strictly lower weight plus half tied weight',
        endpoint="highest-tie-100",
        score_field="primary.continuous",
        shelf="same",
        roster_reference=previous["reference_id"],
        official_subclasses=subjects,
        published_score_counts=published,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    a = parser.parse_args()
    data = rebuild()
    file = PUBLIC / "percentiles" / (REFERENCE_ID + ".json")
    if a.check:
        if json.loads(file.read_bytes()) != data:
            raise ValueError("Stale frozen reference")
        from .percentiles import approved

        approved()
    elif not file.exists():
        write_json(file, data)
    elif json.loads(file.read_bytes()) != data:
        raise ValueError("Choose a new reference ID before changing an accepted calibration")
    print(digest(data))
