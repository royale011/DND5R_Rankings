"""An independent one-wagon objective and a continuous trip on the signed 1A engine."""

import json
from pathlib import Path

from strength.storage import ROOT

from . import captive_edition as ed
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

HERE = Path(__file__).parent
MOD = "adventure/adventure-pabtso.json"
CH1 = "/adventureData/0/data/1/entries/"
CH2 = "/adventureData/0/data/2/entries/6/entries/4/entries/"
DAY = ed.DAY
ROOM = ed.ROOM
CASE = ed.grid.source.HARNESS
RULES = {
    "tether": (MOD, CH1 + "6/entries/6/entries/2"),
    "retrieve-oxen": (MOD, CH1 + "6/entries/3"),
    "hand-over": (MOD, CH2 + "2/entries/0"),
    "ask-barthen": (MOD, CH2 + "1"),
    "tip": (MOD, CH1 + "6/entries/4/entries/8/entries/2"),
    "loss": (MOD, CH1 + "6/entries/4/entries/8/entries/0"),
    "time": (MOD, CH1 + "6/entries/0"),
    "drive": (MOD, CH1 + "5/entries/1/items/2"),
    "shop": (MOD, CH2 + "0"),
    "warden": (MOD, CH1 + "7/entries/4/entries/7/entries/4"),
    "warned": (MOD, CH1 + "7/entries/4/entries/9/entries/7"),
    "village": (MOD, CH1 + "7/entries/5/entries/1/items/0"),
    "travel": ("book/book-xphb.json", "/bookData/0/data/1/entries/15/entries/6/entries/3"),
    "vehicle": ("book/book-xphb.json", "/bookData/0/data/1/entries/15/entries/6/entries/4"),
    "extended": ("book/book-xdmg.json", "/bookData/0/data/1/entries/8/entries/6/entries/3/entries/3"),
    "haul": ("book/book-xphb.json", "/bookData/0/data/6/entries/7/entries/1/entries/0"),
    "ox": ("bestiary/bestiary-mpmm.json", "/monster/180"),
    "rest": ("variantrules.json", "/variantrule/147"),
    "carry": ("variantrules.json", "/variantrule/24"),
}


def sources():
    return {
        "wagon-" + k: {"ref": f"5etools-src/data/{f}#{pin}", "sha256": digest(read(f, pin))}
        for k, (f, pin) in RULES.items()
    }


def span(text, start, stop):
    require(text.count(start) == 1, "different seam " + start)
    return text[text.index(start) : text.index(stop, text.index(start))]


def build(dest, parent):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "external stage")
    dest.mkdir(exist_ok=True)
    files = opened(parent)
    refs = sources()
    require(refs == json.loads((HERE / "wagon_sources.json").read_text()), "different road conditions")
    binding = json.loads(files[ed.BIND])
    require(binding["gear"]["wagon"]["lb"] == 400, "recheck weight")
    binding["refs"].update(refs)
    files[ed.BIND] = encode(binding)
    files["adventure/wagon_rules.mjs"] = (HERE / "wagon_rules.mjs").read_bytes()
    files[DAY] = (
        b"import {camp,shop,shift,weigh,itinerary,LOAD,OPEN} from './wagon_rules.mjs';\n" + files[DAY]
    )
    src = files[DAY].decode()
    install(
        files,
        ROOM,
        [
            ("['driver1','driver2','bearer1','bearer2','horse1','horse2']", "['bearer1','bearer2']"),
            ("project:1A-cleared-trail-road-H6-return-v1", "project:1A-Barthen-return-v1"),
        ],
    )
    card = "adventure/card_contracts.mjs"
    install(
        files,
        card,
        [
            (
                span(files[card].decode(), "card('1A',", "// Work/payment"),
                """card('1A',9,'pabtso','Barthen and Sildar','The recipient takes possession of this intact wagon at the village.',
  part('cargo',75,transfer('supply-wagon','barthen',at('barthen','village'),at('provisions','village'),
    heldBefore('provisions','supply-wagon'),S('supply-wagon','cargo','intact'))),
  part('guide',25,safeArr('guide','village',n('living','guide'))));
""",
            )
        ],
    )
    install(
        files,
        DAY,
        [
            ("const H=3600,END=24*H;", "const H=3600,END=72*H;"),
            (
                span(src, "const limits=Object.freeze([", "export function openAmbush"),
                """const limits=Object.freeze([
    'Conditional one-wagon route. Secured outer approaches H1-H5, hired litter pair, walking party.',
    'No scripted execution or theft. A courier can warn the leader. Report a missed patrol separately.',
    'Four hours of travel before the junction. Normal pace, staffed daylight delivery, guarded rest.',
    '72 hours is an observation bound. The party may continue after a verified long rest.',
 ]);
\n""",
            ),
            (
                span(src, "  const carts=[1,2].map", "  const loans=[]"),
                (HERE / "wagon_entities.js.inc").read_text(),
            ),
            (
                span(src, "  action('send-cart'", "  // Isolate a warning"),
                (HERE / "wagon_delivery.js.inc").read_text(),
            ),
            (
                "world('initial','road',()=>ok(carts.map(c=>obs(c.id,'cargo','intact')))",
                "world('initial','road',()=>ok([obs('supply-wagon','cargo','intact')])",
            ),
            ("    retrieve(!rest);", "    retrieve(p.order==='deliver'||!rest);"),
            (
                "spellAid=payload;journal().guidance=payload;",
                "spellAid=payload;journal().guidance=payload;schedule('road-expiry',payload.until,{by:payload.by});",
            ),
            ("const edges=[['trail'", "const edges=[['village','junction',12*5280],['trail'"),
            (
                "    if(wild&&legs.has(z)&&tracked&&!npc.status().h6.started){",
                """    if(z==='village'&&plan.order==='deliver'&&metShop&&!npc.status().h6.started)return [{to:'junction'}];
    if(z==='junction'&&plan.order==='deliver'&&!metShop&&tracked&&!tethered)return [{to:'village'}];
    if(wild&&legs.has(z)&&tracked&&!npc.status().h6.started){""",
            ),
            (
                "    const legs=to==='h6'?",
                """    if(wagonStage(from,to)){
      need(whole(from)&&!tethered,'lost wagon');
      roster.push(...wagonCrew);
    }
    const legs=to==='h6'?""",
            ),
            ("const seconds=to==='village'?4*H:", "const seconds=to==='village'||from==='village'?4*H:"),
            (
                "    const capacity=carried?check.capacity:roster.includes(bearerIds[0])&&held('litter')===bearerIds[0]?litterLb:0;",
                """    const capacity=carried?check.capacity:roster.includes(bearerIds[0])&&held('litter')===bearerIds[0]?litterLb:0;
    const movesCart=roster.includes('supply-wagon');
    if(movesCart)need(hereDriver(travel.driver,from)&&whole(from)&&!tethered&&freight.legal,'missing transport');
    const cargoWeight=k=>k==='provisions'?freight.lb:k==='supply-wagon'?freight.wagon:weight(k);""",
            ),
            (
                "  function journey(from,to){",
                "  const hereDriver=(who,z)=>ids.includes(who)&&at(who)===z&&able(actor(who));\n  function journey(from,to){",
            ),
            (
                "transfer(from,to,roster,ctx.positions,weight,capacity)",
                "transfer(from,to,roster,ctx.positions,cargoWeight,capacity+(movesCart?freight.draft:0))",
            ),
            (
                "startTravel:{...leg,actionId:ctx.actionId}",
                "startTravel:{...leg,driver:leg.roster.includes('supply-wagon')?ctx.actorId:null,actionId:ctx.actionId}",
            ),
            (
                "        npc.relocated(payload.to,travel.roster);",
                "        recordLeg(travel,ctx.now);npc.relocated(payload.to,travel.roster);",
            ),
            ("lastLongRestFinished:null", "lastLongRestFinished:-4*H"),
            (
                "护送两车通过官道路口；获知向导去向后，将活着的向导带回村。",
                "将一辆完整货车交给凡达林的巴森补给站，把活着的希尔达送回村。",
            ),
            ("两名车夫、列账借用装备在场。", "队员亲自驾车，保留原有借用装备。"),
            ("const wages=(2+hired)*wageCp", "const wages=hired*wageCp"),
            ("vehiclesCp:2*(item('wagon').cp+item('horse price').cp)", "vehiclesCp:0"),
            ("+2*(item('wagon').cp+item('horse price').cp)+wages", "+wages"),
            (
                "conditions:{cargoLbEach:200,driverLbEach:180",
                "conditions:{cargoLbEach:plan.cargo,driverLbEach:0",
            ),
            (
                "    const score=evaluateObjectives(s,cardContracts['1A'],{missing:material});",
                """    if(!trip.received&&!b.road.lost&&mobile().length)
      material.push({part:'cargo',reason:'Cargo not yet collected on an open route',sourceRef:ref('wagon-hand-over')});
    const score=evaluateObjectives(s,cardContracts['1A'],{missing:material});""",
            ),
            (
                "    return {at:s.now,score,battle:b,carts:structuredClone(carts),",
                "    return {at:s.now,score,battle:b,trip:structuredClone(trip),carts:[],",
            ),
            (
                "contact:via.contact,external:npc.interior().warned",
                "contact:via.contact,external:npc.interior().warned||trip.threat==='overdue'",
            ),
            (
                "const player=Object.freeze({ids:mobile(),",
                "const player=Object.freeze({prepareLastLeg,acceptGoods,ids:mobile(),",
            ),
            (
                "{processCaptive,wild,ids,now:",
                "{processCaptive,wild,order:plan.order,paidRoad,prepareLastLeg,acceptGoods,beforeDen,readyBody:()=>{journal().ready={at:s.now,body:body()};},ids,now:",
            ),
            (
                span(src, "    // Sending real drivers", "    if(!recoverParty())return;"),
                """    act('inspect-trail');
""",
            ),
            (
                "    if(rest){p.restStart();",
                "    if(p.order==='pursue')p.paidRoad('tether');\n    if(rest&&p.order==='pursue'){p.restStart();",
            ),
            (
                "    if(p.wild){",
                """    if(p.order==='deliver'){
      if(!go('village'))return stop('no-arrival');
      p.acceptGoods(true);
      if(!go('junction'))return stop('cannot-return');
      p.readyBody();
    }
    if(p.wild){""",
            ),
            (
                "    if(!go('threshold')||!p.processCaptive('threshold')||!act('light')||!go('h6')||!battle('h6'))return stop('H6-not-cleared');",
                """    if(!go('threshold')||!p.processCaptive('threshold')||!act('light'))return stop('approach-open');
    p.beforeDen();
    if(!go('h6')||!battle('h6'))return stop('H6-not-cleared');""",
            ),
            (
                "    if(!go('threshold')||!go('junction')||!go('village'))return stop('return-incomplete');",
                """    if(!go('threshold')||!go('junction'))return stop('return-incomplete');
    p.prepareLastLeg();
    if(!go('village'))return stop('road-incomplete');
    p.acceptGoods(false);""",
            ),
        ],
    )
    install(
        files,
        CASE,
        [
            (
                "  return {checkpoint,front,combat,addressed:receipt()",
                (HERE / "wagon_receipt.js.inc").read_text()
                + "  return {haul,checkpoint,front,combat,addressed:receipt()",
            ),
        ],
    )
    return seal(dest, files)
