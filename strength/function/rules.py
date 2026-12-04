"""Task propositions and action permissions. These are distinct from the stored participant probabilities."""
from __future__ import annotations
import json
import re
from .core import *

SCC="r1/spell/SCC/Silvery%20Barbs"
BANNERS={"command":"r1/item/KibblesWarlordPlayerPack/Banner%20of%20Command","life":"r1/item/KibblesWarlordPlayerPack/Banner%20of%20Life",
         "dauntless":"r1/item/KibblesWarlordPlayerPack/Dauntless%20Standard","everlasting":"r1/item/KibblesWarlordPlayerPack/Everlasting%20Banner"}
LABELS={SCC:"Silvery Barbs",BANNERS["command"]:"Banner of Command",BANNERS["life"]:"Banner of Life",
        BANNERS["dauntless"]:"Dauntless Standard",BANNERS["everlasting"]:"Everlasting Banner"}


def publish_rules(w):
    f=PUB/"warlord-banners.json";sid=w.evidence(f)
    for key,r in zip(("command","life","dauntless","everlasting"),json.loads(f.read_bytes())["items"],strict=True):
        w.meta.execute("INSERT INTO resource_rule VALUES (?,?,?,?)",(BANNERS[key],"316",sid,packed(r)))
    fp=PUB/"barbs-rules.md";s=w.evidence(fp)
    w.meta.execute("INSERT INTO resource_rule VALUES (?,?,?,?)",(SCC,"SCC",s,packed({
        "actor":"caster","target":"visible_creature","range_ft":60,"activation":"reaction",
        "trigger":"eligible creature succeeds on an attack, check or saving throw","reroll":"use the lower face",
        "grant":"other creature next eligible d20 with advantage","slot_or_free":"one legal payment",
        "timing":"one reaction until the start of the actor's next turn; slot expenditure competes on the same turn"})))
    for resource in LABELS:
        for typ in ("day","field","controlled"):
            w.meta.execute("INSERT INTO dependency VALUES (?,?,?,?,?)",
                (resource,typ,"*","candidate_or_party",packed({"eligibility":"same-book and real character selection" if resource!=SCC else
                    "prepared caster or teammate, successful visible target within 60 feet; ban may restore the spent choice",
                    "replay":"same fixed roster, prep window, inventory, and RNG"})))
    fieldfile=NOTES/"tier-adventure-days/field-trial/tasks.md"
    w.evidence(fieldfile)
    current=0
    for line in fieldfile.read_text("utf8").splitlines():
        m=re.fullmatch(r"## T([1-4])",line)
        if m:current=int(m[1])
        if not current or not line.startswith("|"):continue
        cols=[v.strip() for v in line.strip("|").split("|")]
        if len(cols)!=4 or cols[0] not in FIELDS:continue
        i=FIELDS.index(cols[0])
        for j in (0,1):
            w.meta.execute("INSERT OR REPLACE INTO proposition VALUES (?,?,?,?,?,?,?)",
                ("field",i,j,current,cols[j+1],"probability_or_delivered_share","two independently confirmed physical site outcomes"))
    for i,row in enumerate(w.cards):
        w.meta.execute("INSERT INTO proposition VALUES (?,?,?,?,?,?,?)",("day",i,0,row["tier"],row["name"],
            "party_delivery_share",packed({"combat":row["combat_delivery"],"civil":row["civil_delivery"],"clock":row["clock"]})))
    # Each case points to its own executable/operator and remains distinct even
    # when another class achieves the same terminal probability.
    prompts={}
    protocol=NOTES/"base-class-trial/protocol.md";w.evidence(protocol)
    for line in protocol.read_text("utf8").splitlines():
        parts=[v.strip() for v in line.strip("|").split("|")] if line.startswith("|") else []
        if len(parts)==5 and parts[0] in AXES:prompts[parts[0]]=parts[1:]
    if set(prompts)!=set(AXES):raise ValueError("the independent task propositions are incomplete")
    for i,axis in enumerate(AXES):
        for j in range(4):
            for t in range(1,5):
                w.meta.execute("INSERT INTO proposition VALUES (?,?,?,?,?,?,?)",("controlled",i,j,t,
                    prompts[axis][j],"task_delivery_share","the matching independent ability probe at this tier"))
    from strength.scale import DisplayBands
    converter=DisplayBands.existing()
    w.meta.execute("CREATE TABLE IF NOT EXISTS cap(actor INTEGER,tier INTEGER,env INTEGER,cap_start REAL,source INTEGER,PRIMARY KEY(actor,tier,env)) WITHOUT ROWID")
    source=w.evidence(PREVIEW/"scores.csv")
    for r in rows(PREVIEW/"scores.csv"):
        for index,name in enumerate(("标准资格上限","设定资格上限")):
            w.meta.execute("INSERT INTO cap VALUES (?,?,?,?,?)",(w.actor(r["身份"]),int(r["Tier"]),index,
                           converter.archived_cap_start(r[name]),source))
    for t,db in w.shards.items():
        rows_=[("ambient","scc.reroll","success_after","probability","reactor","visible successful creature"),
               ("ambient","scc.grant","next_d20_advantage","boolean","reactor","different recipient"),
               ("ambient","banner.life","restored_hp","HP","banner bearer","one eligible creature"),
               ("ambient","banner.everlasting","leadership_dice_gained","dice","banner bearer","self"),
               ("ambient","banner.command","targetable_distance","feet","banner bearer","legal feature target"),
               ("ambient","banner.dauntless","frightened_save_success","probability","holder","self or nearby ally")]
        db.executemany("INSERT INTO outcome(trial,template,quantity,unit,actor_role,target_role) VALUES (?,?,?,?,?,?)",rows_)
