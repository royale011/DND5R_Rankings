"""Resume the original V13 preparation on a staff sighting, preserving concurrent actions."""

from pathlib import Path

from . import bayvisit_edition as prior
from . import bayvisit_report as parent
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import encode

HERE = Path(__file__).parent
CH = "adventure/adventure-kftgv.json"
ENTRY = "/adventureData/0/data/1/entries/"


def facts():
    out = {
        i: read(CH, ENTRY + i)
        for i in [
            "6/entries/4/entries/4",
            "6/entries/4/entries/8",
            "6/entries/4/entries/5",
            "7/entries/2/entries/14",
            "7/entries/2/entries/15",
            "7/entries/2/entries/16",
        ]
    }
    require(
        "Persuasion" in str(out["6/entries/4/entries/4"])
        and "five stalls" in str(out["7/entries/2/entries/16"]),
        "different museum",
    )
    out["influence"] = read("actions.json", "/action/27")
    require(out["influence"]["name"] == "Influence", "wrong action")
    return out


def unpack(label):
    _, plan, staff, magic = label.split("-")
    return plan, staff == "service", magic == "wand"


def build(root, label):
    addr = parent.CODES[label][0]
    p = root / "museum-code" / addr
    if not p.exists():
        p = prior.build(root, *unpack(label))
    require(p.name == addr, "wrong source")
    files = opened(p)
    text = files["museum.mjs"].decode()
    begin = text.index(
        "      encounter??={at:clock(),actors:[who],status:'staff-contact'"
    )
    end = text.index(";\n    }", begin)
    change(
        files,
        "museum.mjs",
        [
            (text[begin:end], "      spotted()"),
            (
                "  const storage=()=>({events:stepsInBay,",
                (HERE / "artwing_visit.js.inc").read_text()
                + "\n  const storage=()=>({response:staffProof(),events:stepsInBay,",
            ),
            (
                "shift:actorId===traveler?heard:null,",
                "staff:fieldObservation(actorId),shift:actorId===traveler?heard:null,",
            ),
            (
                "    while(!stopped()){\n      for(const w of inbox",
                "    while(!stopped()&&!interruption){\n      for(const w of inbox",
            ),
            (
                "  const player=Object.freeze({talents,",
                """  const player=Object.freeze({interrupted:()=>interruption,acknowledge(){
    need(interruption,'unwarranted conversation');
    interruption=false;
  },talents,""",
            ),
        ],
    )
    files["visits.json"] = encode(facts())
    return seal(root / "museum-code", files)


def driver(label):
    s = prior.driver(*unpack(label))
    i = s.index("  {\n    p.wait(close-300);")
    j = s.index("  const begin=(id,op)=>", i)
    s = s[:i] + (HERE / "artwing_guest.js.inc").read_text() + s[j:]
    s = s.replace(
        "const packet={q,",
        """const responseLog=r.events.filter(t=>['completion','world'].includes(t.type)&&
   ['appeal-to-guard','return-to-gala','return-armor','staff-report','check-door','change-shelter','examine-bay','leave-bay','enter-bay','fit-suit','take-post'].includes(t.adapterId))
   .map(t=>[t.at,t.actorId??null,t.adapterId,t.changes.map(x=>[x.id,x.at,x.holder])]);
 const packet={q,responseLog,""",
    )
    require("const packet={q,responseLog," in s, "unrecorded actions")
    return s
