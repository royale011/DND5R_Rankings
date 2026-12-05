"""Replay the two named careers whose own feature/skill inputs changed."""

from __future__ import annotations
import gzip, json, sqlite3, tempfile
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from strength.damage.named_cards import card
from strength.storage import atomic_bytes
from . import named_profiles as profiles, named_loadout as loadout, named_control as control
from .route_trials import BASE, PARENT
from .route_revision import RANGED
from .core import packed, sha

MONK = "build:武僧 ／ 游侠：高速多段攻击猎手"


def controls(k, l, new):
    import combat

    with tempfile.TemporaryDirectory() as work:
        file = Path(work) / "level.gz"
        with (
            patch.object(control, "addr", lambda *args: file),
            patch.object(combat, "ROUTE_RULES", new),
            patch.object(
                profiles,
                "literary",
                lambda obj: loadout.literary(obj, ranger_skill="Athletics" if new else None),
            ),
        ):
            control.measure(BASE, k, "default", l)
        return json.loads(gzip.decompress(file.with_suffix(".controlled.gz").read_bytes()))


def main():
    import sys
    from .core import PUB

    sys.path.insert(0, str(PUB))
    import legacy_checks

    output = []
    with closing(sqlite3.connect((BASE / "function-builds.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        for k, first in ((RANGED, 6), (MONK, 11)):
            for l in range(first, 21):
                row = (k, "default", l)
                original, info = [
                    json.loads(gzip.decompress(v))
                    for v in db.execute(
                        "select controlled,description from build join loadout using(identity,variant,level) where identity=? and variant=? and level=?",
                        row,
                    ).fetchone()
                ]
                source = card(BASE, k, l, "default")
                with patch.object(profiles, "literary", lambda c: loadout.literary(c, ranger_skill=None)):
                    previous = profiles.inputs(source)
                if json.loads(packed(previous)) != info["paid_character"]:
                    raise ValueError(("prior loadout", row))
                info["paid_character"] = profiles.inputs(source)
                if k == RANGED:
                    assert (
                        "Athletics" not in previous["trained"]
                        and "Athletics" in info["paid_character"]["trained"]
                    )
                    assert (
                        info["paid_character"]["skills"]["Athletics"]
                        == previous["skills"]["Athletics"] + source["proficiency"]
                    )
                    assert info["paid_character"]["expertise"] == previous["expertise"]
                before = controls(k, l, False)
                after = controls(k, l, True)
                diff = []
                for label in ("panel", "alarm", "civil", "ward", "joint"):
                    if before[label] != original[label]:
                        raise ValueError(("unmatched controlled arm", row, label))
                    if label != "panel" and before[label] != after[label]:
                        raise ValueError(("unexpected auxiliary change", row, label))
                for i, (a, b) in enumerate(zip(before["panel"], after["panel"], strict=True)):
                    for j, (x, y) in enumerate(zip(a, b, strict=True)):
                        if x != y:
                            diff.append([i, j, x, y])
                if any(k != MONK or (i, j) not in ((1, 1), (5, 1)) for i, j, x, y in diff):
                    raise ValueError((row, diff))
                output.append([*row, info, after, diff])
                print(l, k, diff, flush=True)
    atomic_bytes(
        Path(sys.argv[1]),
        gzip.compress(packed(dict(parent=PARENT, program=sha(Path(__file__)), rows=output)).encode(), mtime=0),
    )


if __name__ == "__main__":
    main()
