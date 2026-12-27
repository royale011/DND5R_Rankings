"""Vary only tower direct damage selections. The legacy battle is copied, never modified."""

import json
import shutil
from pathlib import Path

from strength.adventure import lily_rights
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import sha

if __package__:
    from . import lily_deal
else:
    import lily_deal
HERE = Path(__file__).parent
SOURCE = "5b8bad25b99d64784c2d26a449d8bed35e80fc8c4b3165748174e68d5a27dcbf"
CORE = "tier-adventure-days/trial/combat.mjs"
TREATMENTS = (
    "previous",
    "public",
    "one",
    "protect",
    "stove",
    "edge",
    "oneDie",
    "twoDice",
)
CASES = (0, 305, 337, 376, 417, 463, 505, 509)


def checked_card():
    from strength.adventure import feat_evidence, field_origins, opening_index
    from strength.adventure.chain_catalog import read
    from strength.adventure.validation import digest

    with opening_index.full_vocabulary() as mods:
        import casting_book

        public = feat_evidence.AccessSources(None)
        printed = feat_evidence._adept_rows(public)
        require(
            printed[1][:3] == ("Shatter", "XPHB", 2)
            and read("spells/spells-xphb.json", "/spell/303")["school"] == "V",
            "wrong grant or school",
        )
        subject = public.subject(casting_book.base_subject("Artificer"))
        require(subject.value["source"] == "EFA", "different class")
        feats = [
            (x, ref)
            for x, ref in feat_evidence.rules._feature_rows(public, subject)
            if x["source"] == "EFA"
        ]
        spells = [x["level"] for x, ref in feats if x["name"] == "Spellcasting"]
        eligible = [
            x["level"]
            for x, ref in feats
            if x["name"] == "Ability Score Improvement"
            and "of your choice for which you qualify" in str(x["entries"])
        ]
        slots = [
            tuple(feat_evidence._slots(public, subject, t, False)[0]) for t in (4, 5)
        ]
        require(
            spells == [1]
            and eligible.count(4) == 1
            and slots == [(3, 0, 0, 0, 0), (4, 2, 0, 0, 0)],
            "advancement",
        )
        selected = []
        # Base class variants have no subclass branch. Trace the base producer.
        for w, choices in field_origins.branches(mods, "Artificer", 5, False):
            for card, raw, prepared in choices:
                require(
                    bool(card.feat_at) == prepared["evocation"]
                    and ("Shatter" in prepared["known"]) == bool(card.feat_at),
                    "untraceable grant",
                )
                if card.feat_at:
                    require(
                        w == 0.1
                        and card.feat_at == 4
                        and card.variant == "标准·塑能4"
                        and tuple(raw["slots"]) == slots[1]
                        and not getattr(card, "paid", ""),
                        "feat cost",
                    )
                    selected.append(digest(prepared))
        require(
            selected
            == ["8700614707cdbc2aa7a51ec18f6890be03991b62b7a02a0b2a4b183a3280dbdf"],
            "changed funded card",
        )
        return selected[0]


FUEL = {"oneDie": 1, "twoDice": 2}


def inputs(name):
    require(name in TREATMENTS, "different conditions")

    def derive(volume, script, out):
        tmp = out / "copy"
        home = tmp / "standard/runtime/standard"
        shutil.copytree(volume / "standard", tmp / "standard")
        (tmp / "engines.json").write_bytes((volume / "engines.json").read_bytes())
        src = home / CORE
        require(
            sha(src.read_bytes().replace(b"\r\n", b"\n")) == SOURCE,
            "changed chamber code",
        )
        for p in ("lily_aim.mjs", "damage_policy.mjs"):
            (src.parent / p).write_bytes((HERE / p).read_bytes())
        patch = lily_rights.prior.sim.race.sim.patch
        patch(
            src,
            [
                (
                    "function chooseSpell(a,foes,near,desperate,reach){",
                    """import * as lilyAiming from './lily_aim.mjs';
const lilyMode="""
                    + json.dumps("edge" if name in FUEL else name)
                    + """;
function chooseSpell(a,foes,near,desperate,reach){
  if(lilyMode!=='previous'){
    const p=a.p,visible=foes.length;
    const own=lilyAiming.comparison(p,near,weapon(p,near),FULL.has(p.cls)?cantrip(p):null);
    return lilyAiming.pick(a,visible,near,desperate,reach,own,lilyMode);
  }""",
                ),
                (
                    "  if(day.recordArea&&foes.length>=2&&actualCount>1)day.areaAttempted=true;",
                    """  lilyAiming.paid(n,i,Math.min(actualCount,foes.length),foes.length,lilyMode);
  if(day.recordArea&&foes.length>=2&&actualCount>1)day.areaAttempted=true;""",
                ),
            ],
        )
        patch(
            src,
            [
                (
                    "  let dealt=0;\n  const enervatingCandidate=",
                    """  const given=lilyAiming.fuel(a,i,n,Math.min(actualCount,foes.length),"""
                    + str(FUEL.get(name, 0))
                    + """,payFuel);
  dmg+=given;
  let dealt=0;
  const enervatingCandidate=""",
                ),
                (
                    "  damagingCast(a,pay,dealt>0);",
                    "  if(given&&!(dealt>0))throw Error('no damage for boost');\n  damagingCast(a,pay,dealt>0);",
                ),
            ],
        )
        src.write_text(
            src.read_text()
            + "\nimport {face as payFuel} from '"
            + (out / "scene/outpost_gate.mjs").as_uri()
            + "';\n"
        )
        patch(
            out / "scene/lily_engagement.mjs",
            [
                (
                    "  assert.equal(a.hd, q.dice.length);",
                    "  lilyPayment.settle(a,c,q);\n  assert.equal(a.hd, q.dice.length);",
                ),
                (
                    "function transfer(a, c, initialState) {",
                    "import * as lilyPayment from '"
                    + (src.parent / "lily_aim.mjs").as_uri()
                    + "';\nfunction transfer(a, c, initialState) {",
                ),
            ],
        )
        d = out / "controlled.mjs"
        d.write_text(
            script.read_text().replace(
                "from './lily_", "from '" + script.parent.as_uri() + "/lily_"
            )
        )
        patch(
            d,
            [
                (
                    "const output = [];",
                    """const aim=await import('./copy/standard/runtime/standard/tier-adventure-days/trial/lily_aim.mjs');
const output = [];""",
                ),
                (
                    "        trail = null;",
                    "        aim.begin(seed,base,"
                    + json.dumps(checked_card())
                    + ");trail=null;",
                ),
                (
                    "        collect(entry.all, ep, trail);",
                    """        collect(entry.all, ep, trail);
        entry.usage??={};aim.report(trail);aim.finish(entry.usage);""",
                ),
            ],
        )
        return tmp, d

    return derive


def run(people, volume, doses, out, n, tag, *, ids=CASES, seed=53000000, limit=7):
    plan = json.loads((volume / "engines.json").read_bytes())
    require(all(plan[i][0] == "standard" and i in CASES for i in ids), "wrong engine")
    lily_deal.run(
        people,
        volume,
        doses,
        out,
        n,
        focus=ids,
        seed=seed,
        limit=limit,
        overlay=inputs(tag),
    )
