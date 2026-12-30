"""If Stealth bonuses tie, can a lightly armored scout do better?"""

import sys
from pathlib import Path

from . import scout_options as options
from . import scout_runs as runner
from .ritual_trials import load


def relevant(x):
    s = x.get("survey")
    if not s:
        return False
    first = next(m for m in s["members"] if m["id"] == s["lead"])
    return first["mail"] and any(
        not m["mail"] and m["stealth"] == first["stealth"] for m in s["members"]
    )


def queries(rows):
    return [dict(x["q"], recon="armor") for x in rows if relevant(x)]


def patch(files):
    runner.change(
        files,
        runner.BOOK,
        [
            (
                "    const lead=surveyRules.leader(crew);",
                """    const bonus=Math.max(...crew.map(a=>a.stealth));
    const even=crew.filter(a=>a.stealth===bonus&&!a.mail);
    const lead=even.reduce((a,b)=>a.hp*b.max>b.hp*a.max||a.hp*b.max===b.hp*a.max&&a.ac>=b.ac?a:b);
    need(even.some(t=>t.id===lead.id&&t.stealth===lead.stealth),'expected a light scout');""",
            )
        ],
    )


def run(work, n):
    for tag, slot in options.GROUPS:
        base = options.folder(work, tag)
        name = "aid-" + slot
        qs = queries(load(base, name))
        if not qs:
            continue
        dest = work / "armor" / tag
        codes = runner.old.edition(base, dest, patch)
        rows = runner.old.launch(dest, dest, name, codes[name], qs, n)
        for phase, siblings in runner.faces(rows).items():
            key = phase + "-" + slot
            if siblings:
                runner.old.launch(dest, dest, key, codes[key], siblings, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
