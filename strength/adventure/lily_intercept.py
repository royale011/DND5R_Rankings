"""Derive a traceable T16/T17 checkpoint from the verified admission branch."""

import json
from pathlib import Path

from strength.adventure import lily_contact as contact
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent


def check_sources():
    rules = json.loads((HERE / "lily_alarm.json").read_bytes())
    require(len(rules) == 22, "missing responses")
    for key, value in rules.items():
        require(digest(read(*key.split("#"))) == value, "check " + key)
    return digest(rules)


def patch(file, actions):
    text = file.read_text()
    for a, b in actions:
        require(text.count(a) == 1, "unrecognized source: " + a)
        text = text.replace(a, b)
    file.write_text(text)


def hook(folder):
    check_sources()
    source = contact.bind(folder)
    (folder / "scene" / "lily_first.mjs").write_bytes(
        (HERE / "lily_first.mjs").read_bytes()
    )
    patch(
        source,
        [
            (
                "import {terms}",
                "import {advance,apply} from './lily_first.mjs';\nimport {terms}",
            ),
            (
                "export function clash(engine, cards, seed, mode) {",
                "export function clash(engine,cards,seed,mode,opening) {",
            ),
            (
                "  const foes = ['Green Hag'",
                "  if(opening)apply(day,opening);\n  const foes = ['Green Hag'",
            ),
            (
                "  const { day, q, track, frame, local } = clash(engine, cards, seed, mode);",
                """  const opener=conditions.early?advance(conditions.members??cards,intro,seed,conditions.early):null;
  if(opener){
    intro.at=opener.clock;
    intro.state=opener.snapshot;
    result.opener=opener;
  }
  const { day, q, track, frame, local } = clash(engine, cards, seed, mode,opener);
  result.hpLost=day.party.reduce((n,a)=>n+a.p.hp-a.hp,0);""",
            ),
            (
                "        frame.remaining = e.hp;",
                "        frame.remaining=e.hp;frame.leftRound=r;",
            ),
            (
                "    escapeHP: frame.remaining ?? 0,",
                "    escapeHP: frame.remaining ?? 0, escapeRound:frame.leftRound??null,",
            ),
        ],
    )
    for kind in ("scene", "rescue"):
        folder_ = folder / kind
        patch(
            folder_ / "lily_panel.mjs",
            [
                (
                    "  let seen;",
                    """  if(site.opener) {
    who.counters=new Map(site.opener.counters);
    who.curedBefore=site.opener.released;
  }
  let seen;""",
                )
            ],
        )
        patch(
            folder_ / "lily_visit.mjs",
            [
                (
                    "{ support }) {",
                    "{ support, martial = false, early = undefined }) {",
                ),
                (
                    "if (total < 18 && support) {",
                    "if (total < 18 && (support || martial)) {",
                ),
                (
                    "const room = { done: new Set(), inView, observed: false };",
                    "const room = {done: new Set(who.curedBefore?[0]:[]),inView,observed:false};",
                ),
            ],
        )
    patch(
        folder / "scene" / "lily_visit.mjs",
        [
            (
                "let total = d20(who, crew, a, tag, 0, 'Athletics');",
                """let total = d20(who, early?crew.filter(b=>b!==early):crew, a, tag, 0, 'Athletics');
  if(early)total+=who.roll(tag+'-guide',a,4);""",
            )
        ],
    )
    return source


def launch(people, volume, previous, out, n, ids, reps, styles):
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            t.resolve().is_relative_to(ROOT.resolve())
            for t in (people, volume, previous, out)
        ),
        "use new external work",
    )
    require(
        len(set(ids)) == len(ids)
        and all(type(i) is int and 0 <= i < 570 for i in ids)
        and type(reps) is int
        and 1 <= reps <= 16
        and len(styles) == len(set(styles)),
        "bad sample",
    )
    old = contact.previous.old
    census = old.old.roster
    require(
        census.signature(volume, census.hands.lily_people.load(people))
        == census.audit(),
        "unmatched squad",
    )
    contract = previous / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "other plan",
    )
    file = hook(out)
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_intercept.mjs"),
                str(volume),
                str(people / "party.json"),
                str(file),
                str(contract),
                str(out / f"{i}.part"),
                json.dumps(ids[i::n]),
                str(reps),
                json.dumps(styles),
            ],
            timeout=2200,
        )
        for i in range(n)
    ]
    for q in run_jobs(jobs, n):
        require(
            not q.error and not q.timed_out and q.exitcode == 0,
            q.key + " " + q.stderr.decode()[-540:],
        )
