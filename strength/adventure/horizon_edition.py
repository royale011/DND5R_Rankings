"""Versioned 2D extension. Replays the parent actors, physical session and clock."""

from pathlib import Path
import tempfile
import json

from . import cove_eye_edition as eye, cove_trials as cove
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode, verify_bundle

PARENT = "fdc5031287bcdfa091ddeb56478fd78807dfc0e1ed242b51d7c4651dcf08057c"
MODULES = ("horizon_map.mjs", "horizon_policy.mjs")


def edit(data):
    def update(file, *pairs):
        eye.install(data, file + ".mjs", pairs)

    def block(file, start, stop, body):
        src = data[file + ".mjs"].decode()
        require(src.count(start) == src.count(stop) == 1, "ambiguous extension")
        i = src.index(start)
        update(file, (src[i : src.index(stop, i)], body))

    update(
        "storm",
        ("[2,3,4].includes(collapseRound)", "[2,3,4,10].includes(collapseRound)"),
        (
            "  const canReadBook=id=>",
            """  const stock=!!extension&&!tools;
  const original=equipment.reduce((n,e)=>n+(rules[physical[e.id].name]?.row.value??0),0);
  const purse=extension?.cash??(15000-original);
  check(Number.isSafeInteger(purse)&&purse>=0&&purse<=15000-original,'cash out of budget');
  const gear=rules["Thieves' Tools"];
  if(stock){
    equipment.push({id:'rogue-tools',kind:'item',zone:'square'});
    physical['rogue-tools']={name:"Thieves' Tools",lb:gear.row.weight};
  }
  const store={stock,purse,seconds:extension?.shoppingSeconds,cost:gear.row.value,lb:gear.row.weight,
    print:gear.ref,rule:extension?.supplyRef};
  const canReadBook=id=>""",
        ),
        ("day=extension?.bind({action", "day=extension?.bind({store,action"),
        (
            "const gearCp=equipment.reduce((n,e)=>n+(rules[physical[e.id].name]?.row.value??0),0);",
            "const gearCp=original+(day?store.purse-day.report().purchase.balance:0);",
        ),
        (
            "initialCp:15000,spentCp:gearCp,remainingCp:15000-gearCp",
            "initialCp:15000,reservedCp:15000-original-purse,spentCp:gearCp,remainingCp:original+purse-gearCp",
        ),
    )
    update(
        "storm",
        (
            "import {readFileSync}",
            "import {lookouts} from './horizon_map.mjs';\nimport {readFileSync}",
        ),
        ("restEnd=ctx.now+3600", "restEnd=ctx.now+(extension?.safeSeconds??3600)"),
        (
            "  const contactLog=[];",
            """  b6Guards.forEach((g,i)=>g.point=lookouts.pirates[i]);
  b13Guards.forEach((g,i)=>g.point=i?lookouts.mantles[i-1]:lookouts.dragon);
  const contactLog=[];""",
        ),
        (
            "Project Cove day route, encounters and surveyed Dimension Door; see storm_cove.md, not full map 7.2.",
            "Traced corridor and assumed holds, hearing, approaches, initiative and arrival cover. See horizon.md.",
        ),
    )
    update(
        "storm_cove",
        (
            "import {bindEye}",
            "import {layout,checkpoint,passageEdge,offset,inverse} from './horizon_map.mjs';\nimport {bindTable} from './horizon_policy.mjs';\nimport {bindEye}",
        ),
        ("paths.push(...passages);", "paths.push(...passages);layout(coords,paths);"),
        ("function extension({corridor,", "function extension({safeSeconds,corridor,"),
        (
            "return {map,bind,book:field.book,sideDoor};",
            "return {map,bind,safeSeconds,book:field.book,sideDoor};",
        ),
        ("openStormCove({corridor=", "openStormCove({safeSeconds=3600,corridor="),
        (
            "check(['ledge','exposed']",
            "check([0,3600,3605,3606,4500].includes(safeSeconds)&&['ledge','exposed']",
        ),
        (
            "extension:extension({corridor,",
            "extension:extension({safeSeconds,corridor,",
        ),
        (
            "const remaining=t=>",
            "const table=bindTable(h,{routeFor,source:ref(DD),received});\n    const remaining=t=>",
        ),
        (
            "source,survey:id=>briefings",
            "source,promised:()=>table.promised(),survey:id=>briefings",
        ),
        (
            "!['B5-lock>B6-entry','B6-entry>B5-lock','B5-lock>B7','B7>B5-lock'].includes(e.id)",
            "!passageEdge(e.from,e.to)",
        ),
        (
            "e.from==='cove'&&e.to==='square'&&received(id)",
            "e.from==='cove'&&['square','rest-stop'].includes(e.to)&&received(id)",
        ),
        (
            "vision.visit(id,zone);",
            "vision.visit(id,zone);\n      zone=checkpoint(zone);",
        ),
        (
            "offset:[-45,70,0],returnOffset:[45,-70,0]",
            "offset:[...offset],returnOffset:[...inverse]",
        ),
        ("adapters:[meet,", "adapters:[table.talk,meet,"),
        ("view:id=>({scout:", "view:id=>({plans:table.view(id),scout:"),
        (
            "structuredClone({eye:vision",
            "structuredClone({plans:table.report(),eye:vision",
        ),
    )
    update(
        "cove_scout",
        ("'report','eye']", "'report','eye','coordinate','protect']"),
        ("study,survey,message})", "study,survey,message,promised})"),
        (
            "  if(!choice||",
            """  if(window==='short-rest'&&['coordinate','protect'].includes(study)){
    if(survey&&(!promised||study==='protect'))choice=[knock,door];
    if(!survey&&ordinary.includes(door))choice=['Invisibility','Arcane Eye'];
  }
  if(!choice||""",
        ),
        (
            "ordinary,book,survey,message});",
            "ordinary,book,survey,message,promised:short&&locks.promised()});",
        ),
        (
            "at(scout)==='square'&&at(wizard)==='square'",
            "['square','rest-stop'].includes(at(scout))&&at(wizard)===at(scout)",
        ),
        (
            "source:observation.actionId,lock:observation.lock",
            "source:observation.actionId,zone:at(wizard),lock:observation.lock",
        ),
    )
    block(
        "cove_eye",
        "  // The scout reports",
        "  let direction=",
        """  // Actual route to the first padlock. Subsequent branch selection
  // is a declared exploration condition, never supplied in the report.
  const path=['cove',...segments.slice(0,threshold).map(x=>x.to)];
""",
    )
    block(
        "cove_eye",
        "      rec.spotting=",
        "      if(step.to!=='B13-entry')",
        """      rec.observers=seen(step,corridor);
      if(rec.observers.some(x=>x.sight===null||x.response==='unresolved')){
        finish(corridor==='investigate'?'response-unknown':'unknown-cover');
        h.unbound();
        h.missing('Unresolved local response to sighting the sensor, not automatic combat.');
        return;
      }
""",
    )
    update(
        "cove_eye",
        (
            "import {isDeepStrictEqual",
            "import {segments,threshold,offset,inverse,seen} from './horizon_map.mjs';\nimport {isDeepStrictEqual",
        ),
        ("'blocked','unmeasured'", "'blocked','unmeasured','investigate'"),
        ("visited.length<4", "visited.length<path.length"),
        ("visited.length===4", "visited.length===path.length"),
        ("step.to==='B8'", "step.to==='B9'"),
        (
            "offset:[-45,70,0],returnOffset:[45,-70,0]",
            "offset:[...offset],returnOffset:[...inverse]",
        ),
        ("for(let i=0;i<10;i++)", "for(let i=0;i<segments.length+2;i++)"),
    )
    update(
        "storm_cove",
        ("import {bindTable}", "import {supplies,bindTable}"),
        (
            "function extension({safeSeconds,",
            "function extension({cash,shoppingSeconds,safeSeconds,",
        ),
        (
            "const table=bindTable",
            "const shop=supplies(h,received);\n    const table=bindTable",
        ),
        ("adapters:[table.talk,", "adapters:[shop.sale,table.talk,"),
        ("view:id=>({plans:", "view:id=>({purse:shop.view(id),plans:"),
        ("structuredClone({plans:", "structuredClone({purchase:shop.report(),plans:"),
        (
            "return {map,bind,safeSeconds,",
            "return {map,bind,cash,shoppingSeconds,supplyRef:rules.supplies.ref,safeSeconds,",
        ),
        (
            "openStormCove({safeSeconds=",
            "openStormCove({cash=null,shoppingSeconds=600,safeSeconds=",
        ),
        (
            "check([0,3600,",
            "check(Number.isSafeInteger(shoppingSeconds)&&shoppingSeconds>0&&shoppingSeconds<=86400&&[0,3600,",
        ),
        (
            "extension:extension({safeSeconds,",
            "extension:extension({cash,shoppingSeconds,safeSeconds,",
        ),
    )
    update(
        "cove_scout",
        ("['standard','locks']", "['standard','locks','recon']"),
        (
            "if(window==='long-rest'&&opening==='locks')",
            """if(window==='long-rest'&&opening==='recon')choice=['Invisibility','Arcane Eye'];
  if(window==='long-rest'&&opening==='locks')""",
        ),
    )
    data["storm_cove_policy.mjs"] = (HERE / "horizon_play.mjs").read_bytes()
    return data


def build(work, base=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "use an external directory")
    parent = eye.build(work, base)
    names = verify_bundle(parent, PARENT)
    require(parent.name == PARENT, "unexpected recon revision")
    data = edit({key: (parent / key).read_bytes() for key in names})
    from .storm_cove_edition import CHAPTER, COVE

    pointer = COVE + "2"
    text = json.loads((ROOT / "5etools-src/data" / CHAPTER).read_bytes())
    for token in pointer.split("/")[1:]:
        text = text[int(token)] if isinstance(text, list) else text[token]
    require(
        sha(encode(text))
        == "2a49905e993ada86776d8574faecac57be540ca4709295eb5bb211f6123a6efb",
        "supply passage changed",
    )
    c = json.loads(data["storm_cove.json"])
    c["rules"]["supplies"] = dict(
        ref="5etools-src/data/" + CHAPTER + "#" + pointer, sha256=sha(encode(text))
    )
    data["storm_cove.json"] = encode(c)
    for name in MODULES:
        data[name] = (HERE / name).read_bytes()
    manifest = encode({key: sha(raw) for key, raw in data.items()})
    path = work / sha(manifest)
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            dest = Path(tmp) / "child"
            for name, raw in data.items():
                write(dest / name, raw)
            write(dest / "manifest.json", manifest)
            dest.rename(path)
    verify_bundle(path, path.name)
    verify_bundle(work / cove.NATIVE, cove.NATIVE)
    return path
