"""Source-bound negotiations. Reuse the last edition's combat, inventory and clock."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import after_urn, handoff_arm, handoff_door
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
FIXTURES = {
    "Help": ("actions.json", "/action/21"),
    "Influence": ("actions.json", "/action/27"),
    "Offer H": ("variantrules.json", "/variantrule/129"),
    "Disengage": ("actions.json", "/action/9"),
    "Dimension Door": ("spells/spells-xphb.json", "/spell/99"),
    "Phaia": ("bestiary/bestiary-tftyp.json", "/monster/74"),
    "Communicating": (
        "book/book-xphb.json",
        "/bookData/0/data/1/entries/16/entries/2/entries/3/entries/2",
    ),
    "Attitude": ("book/book-xdmg.json", "/bookData/0/data/1/entries/7/entries/3"),
    "Morale": ("book/book-xdmg.json", "/bookData/0/data/1/entries/9/entries/10"),
    "Thayans": (
        "adventure/adventure-tftyp-dit.json",
        "/adventureData/0/data/1/entries/5/entries/4/entries/6/entries/1",
    ),
    "Encounters": (
        "adventure/adventure-tftyp-dit.json",
        "/adventureData/0/data/1/entries/5/entries/7",
    ),
}
PROFILES = {
    "promise": ("word", True, False, "gatehouse"),
    "assured": ("help", True, False, "gatehouse"),
    "half": ("help", True, False, "gatehouse"),
    "volley": ("support", True, False, "gatehouse"),
    "no-protection": ("word", False, False, "gatehouse"),
    "clear": ("help", True, True, "gatehouse"),
    "temple": ("help", True, True, "other-gate"),
    "door": ("help", True, True, "court"),
    "quiet": ("help", True, False, "gatehouse"),
}


def pins():
    return {f + "#" + p: digest(read(f, p)) for f, p in FIXTURES.values()}


def text(f):
    return (HERE / f).read_text()


def files_at(parent):
    files = opened(parent)
    d = json.loads(files["doomvault.json"])
    require(d["rules"]["Necromancer"]["row"]["int"] == 17, "wrong original")
    for tag, (file, p) in FIXTURES.items():
        row = read(file, p)
        d["rules"][tag] = dict(
            ref="5etools-src/data/" + file + "#" + p, row=row, sha256=digest(row)
        )
    require(
        d["rules"]["Phaia"]["row"]["_copy"]["name"] == "Necromancer", "wrong creature"
    )
    require(
        "dimension door"
        in str(d["rules"]["Necromancer"]["row"]["spellcasting"][0]["spells"]["4"]),
        "no spell",
    )
    files["doomvault.json"] = encode(d)
    files["terms.mjs"] = (HERE / "terms.mjs").read_bytes()
    change(
        files,
        "doomvault.mjs",
        [
            (
                "const player=Object.freeze({view:publicView,",
                """function listen(id){
    const d=session.view(id).attempts.find(s=>s.adapterId==='interview'&&s.target==='phaia');
    need(d&&full.view(id).phaiaOffer,'no bargain to hear');
    const [q]=session.quotes(id,d);need(q&&q.duration===6,'missing speech reservation');
    session.start(q);session.advanceTo(clock());reconcile();
  }
  const player=Object.freeze({listen,view:publicView,""",
            ),
            ("openDoomvault({level=9", "openDoomvault({proposal,level=9"),
            (
                "bindApproach({rules,loc",
                "bindApproach({proposal,transport:(ids,from,to)=>moveEffect(ids,from,to,'teleport'),rules,loc",
            ),
            (
                "target==='syranna'?'Explain the entry and glyph keys.':",
                "target==='syranna'?'Explain the entry and glyph keys.':target==='phaia'?'Stop the ritual. Tell us about the vault. Keep your pendant and walk away.':",
            ),
        ],
    )
    scene = "doomvault_approach.mjs"
    original = files[scene].decode()

    def section(a, b):
        start = original.index(a)
        return original[start : original.index(b, start)]

    change(
        files,
        scene,
        [
            (
                "export function bindApproach(w){",
                "import {assess,influence} from './terms.mjs';\nexport function bindApproach(w){",
            ),
            (
                "  function afterHit(h){",
                """  function afterHit(h){
    if(h.id==='phaia'&&h.amount>0&&pcIds.includes(h.by)&&visible('phaia',h.by))
      blows.push({by:h.by,amount:h.amount,at:clock()});""",
            ),
            (
                "  const canRest=id=>",
                text("terms_room.js.inc") + "  const canRest=id=>",
            ),
            (
                "const leverage=actor=>able(actor)&&able('phaia')&&same(actor,'phaia')&&!flight&&body('phaia').hp*2<=body('phaia').maxHp&&labAt!==null;",
                "const leverage=actor=>here()&&present(actor)&&answer?.actor===actor&&answer.trust;",
            ),
            (
                "terms:'stop the ritual; leave alive in exchange for lore and key access'",
                "terms:'stop ritual and share lore, safe passage with own key, no pursuit'",
            ),
            ("g==='urn-wight'&&!pact).map", "g==='urn-wight'&&!pact&&!flight).map"),
            (
                "laboratoryCeasefire:area(id)==='31'&&cooperating()&&!visibleTargets(id).some(g=>g==='urn-wight'&&!pact)",
                "laboratoryCeasefire:area(id)==='31'&&flight",
            ),
            (
                section(
                    "    npcAction('2e-phaia-flee'",
                    "    adapters.push(mutation('2e-room-effect'",
                ),
                "    social(ordinary,yes,npcAction);\n",
            ),
            (section("  function canFlee()", "  function moveVia("), ""),
            ("if(canFlee())act('phaia',['2e-phaia-flee']);", "leave();"),
            (
                "labAt!==null&&!pact&&!flight&&able('phaia')",
                "labAt!==null&&!flight&&able('phaia')",
            ),
        ],
    )
    f = "doomvault_approach_policy.mjs"
    t = files[f].decode()
    old = t[
        t.index("  // A prearranged signal:") : t.index(
            "  if(!march(p,['area31','g31-rim']"
        )
    ]
    change(
        files,
        f,
        [
            (
                "for(const id of moving)p.turn(id,v=>{",
                "for(const id of moving){p.turn(id,v=>{",
            ),
            (
                "    });\n  }\n  return group.every",
                "    });if(path.at(-1)==='area31'&&p.view(id).visible.phaiaOffer)p.listen(id);}\n  }\n  return group.every",
            ),
            (
                "!options.waitForFlight)return missiles(v,5)",
                "!options.waitForFlight&&!options.quiet)return missiles(v,5)",
            ),
            (old, text("terms_policy.js.inc")),
        ],
    )
    return files


def build(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    parent = after_urn.build(root)
    require(parent.name == after_urn.CODE, "wrong antecedent")
    return seal(root / "vault", files_at(parent))


def driver():
    raw = after_urn.driver()

    def edit(f, t):
        nonlocal raw
        require(raw.count(f) == 1, "controller drift")
        raw = raw.replace(f, t)

    edit(
        "const day=openDoomvault({seed:q.seed",
        """const [approachPlan,protection,confident,exit]=PROFILE[q.policy];
 const day=openDoomvault({proposal:{strict:q.policy==='half',terms:protection,confident,exit},seed:q.seed""".replace(
            "PROFILE", encode(PROFILES).decode()
        ),
    )
    edit(
        "reachLaboratory(p,{post:q.post})",
        "reachLaboratory(p,{post:q.post,approachPlan,quiet:q.policy==='quiet'})",
    )
    edit(
        "return {q,urn,leverage",
        """const decision=r.history.filter(e=>['support-terms','consider-terms','withdraw-carefully','reach-field','vanish-court','departure-unfinished','actual-departure'].includes(e.kind));
 const activity=audit.filter(e=>e.type==='completion'&&['support-terms','offer-terms','interview','report','withdraw-carefully','reach-field','vanish-court','use-house','usurp-aperture','take-aperture'].includes(e.adapterId))
  .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration.target??e.declaration.to??null]);
 const contact=audit.findIndex(e=>e.type==='completion'&&e.actorId==='wizard'&&e.declaration?.to==='area31');
 const approachStamp=hash(audit.slice(0,contact<0?audit.length:contact+1));
 const whereabouts=r.positions.find(p=>p.id==='phaia');
 const pendant=r.keys.find(k=>k.id==='phaia-key');
 const seals=r.gateEvents.filter(e=>e.actor==='phaia'||e.creator==='phaia');
 const knowledge=Object.fromEntries(['wizard','warlock'].map(id=>[id,p.view(id).facts.map(c).filter(k=>k.subject==='vault'||k.predicate==='need-disruption').map(k=>k.predicate)]));
 return {q,decision,activity,approachStamp,whereabouts,pendant,seals,knowledge,urn,leverage""",
    )
    return raw


def assignments(policy):
    for tactic in ("chase", "defend-chase"):
        for q in handoff_arm.plans(tactic):
            yield q | dict(plan="self", policy=policy)


def registered(policy):
    require(policy in PROFILES, "unknown policy")
    for q in assignments(policy):
        # Eight openings per level and batch for each of the route and refusal probes.
        if (
            policy in ("no-protection", "door", "temple", "quiet")
            and q["seed"] % 1000 > 8
        ):
            continue
        yield q


def play(root, n, policies, limit=None):
    code = build(root)
    trials = [q for s in policies for q in list(registered(s))[:limit]]
    handoff_door.execute(root, n, code, driver(), "terms", trials)


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:] or list(PROFILES))
