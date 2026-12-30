"""Substitutions for the two bounded local runners, never a global bypass."""

import sys
from pathlib import Path

from bench import edit, prepare

HERE = Path(__file__).parent


def change(data, name, fn):
    file = "adventure/" + name + ".mjs"
    data[file] = fn(data[file].decode()).encode()


def common(files, day):
    # A snapshot may be recognized by identity only when its contents
    # were recursively sealed by the original projection maker.
    key = "adventure/last_tree.mjs"
    tree = files[key].decode()
    tree = edit(
        tree,
        "    return value;\n  };",
        "    if(saved&&value&&typeof value==='object') paidData.add(value);\n    return value;\n  };",
    )
    files[key] = (
        tree
        + "\nconst paidData=new WeakSet();export const issuedSnapshot=value=>paidData.has(value);\n"
    ).encode()

    def session(code):
        value = "live" if day == "2A" else "input"
        code = edit(
            code,
            "function data(x) {" if day == "3A" else "function data(x){",
            """function data(x){
  if(x===null||typeof x==='string'||typeof x==='boolean'||Number.isFinite(x))return x;""",
        )
        code = edit(
            code, "  #snapshot(id) {", "  #issued = new WeakMap();\n  #snapshot(id) {"
        )
        line = (
            "    const prior=this.#saved.get(id);"
            if day == "2A"
            else "    const previous=this.#last.get(id);"
        )
        cache = "this.#saved" if day == "2A" else "this.#last"
        code = edit(
            code,
            line,
            f"""    const copy=this.#issued.get({value});
    if(copy && {cache}.get(id)===copy){{
      if(validateCopies)guard(copy,data({value}));
      return copy;
    }}
"""
            + line,
        )
        code = edit(
            code,
            cache + ".set(id,s);",
            f"if(issuedSnapshot({value}))this.#issued.set({value},s);\n    "
            + cache
            + ".set(id,s);",
        )
        return (
            """import {issuedSnapshot} from './last_tree.mjs';
import {deepStrictEqual as guard} from 'node:assert/strict';
const validateCopies=process.env.OBSERVE_COSTS==='check';
"""
            + code
        )

    change(files, "session", session)


def town(files):
    def scenarios(s):
        # Position arrays are read-only until custody or a crossing changes.
        # On that first write start an owned mutable copy. No keyed work
        # is allowed to outlive the authority's matching ledger.
        s = edit(
            s,
            "projected=structuredClone(positions);",
            """projected=positions;
    if(!Object.isFrozen(projected))projected=structuredClone(positions);""",
        )
        s = edit(
            s,
            " function stage(effects){",
            """ function stage(effects){
  if(effects.length && Object.isFrozen(projected))projected=structuredClone(projected);""",
        )
        s = edit(
            s,
            "export function giantsRegistry(",
            """const positionTables=new WeakMap();
function location(ps,id){
   if(!Object.isFrozen(ps))return ps.find(v=>v.id===id);
   let t=positionTables.get(ps);
   if(!t){
     t=new Map();
     for(const v of ps){
       need(Object.isFrozen(v)&&!t.has(v.id),'unverified positions');
       t.set(v.id,v);
     }
     positionTables.set(ps,t);
   }
   const v=t.get(id);
   if(process.env.OBSERVE_COSTS==='check')need(v===ps.find(q=>q.id===id),'different lookup');
   return v;
}
export function giantsRegistry(""",
        )
        s = edit(
            s,
            "positions.find(p=>p.id===r.id)?.at===zone(r)",
            "location(positions,r.id)?.at===zone(r)",
        )
        s = edit(
            s,
            "ps.find(p=>p.id===id)?.at===zone(byId.get(id))",
            "location(ps,id)?.at===zone(byId.get(id))",
        )
        return s

    change(files, "giants_turns", scenarios)

    def session(s):
        # Consecutive synchronized calls only. Re-open at each clock edge,
        # world callback, custody change, or exit. Never cross a public write.
        s = edit(
            s,
            "  #recordNativeNPC(event,q,before,step) {",
            "  #recordNativeNPC(event,q,before,step,snap) {",
        )
        s = edit(
            s,
            "    const next=this.#stage(effects,adapter);",
            """    const next=this.#stage(effects,adapter);
    const after=snap??this.#all();
    if(validateCopies)guard(after,this.#all());""",
        )
        s = edit(
            s,
            "nativeStep:step.id,payment,before,after:this.#all(),...this.#install(next),effects,detail}));",
            """nativeStep:step.id,payment,before,after,...this.#install(next),effects,detail}));
    return effects.length ? null : after;""",
        )
        s = edit(
            s,
            "  #runNative() {\n    const lane=this.#nativeLane,before=this.#all();",
            """  #runNative(retained) {
    const lane=this.#nativeLane,before=retained??this.#all();
    if(validateCopies&&retained)guard(before,this.#all());""",
        )
        s = edit(
            s,
            """      const step=this.#emit('native-step',this.#nativeFields({...q,before,after:this.#all()}));
      for(const e of npcEvents??[])this.#recordNativeNPC(e,q,before,step);""",
            """      let after=this.#all();
      const step=this.#emit('native-step',this.#nativeFields({...q,before,after}));
      for(const e of npcEvents??[])after=this.#recordNativeNPC(e,q,before,step,after);""",
        )
        s = edit(
            s,
            "else requireThat(seconds(lane.due)&&lane.due>=this.#now,'invalid native wakeup');",
            """else requireThat(seconds(lane.due)&&lane.due>=this.#now,'invalid native wakeup');
      return after;""",
        )
        s = edit(
            s,
            "while(this.#nativeLane?.due===t)this.#runNative();",
            "let held=null;while(this.#nativeLane?.due===t)held=this.#runNative(held);",
        )
        s = edit(
            s,
            "  #all() { return Object.fromEntries([...this.#actors.keys()].map(id => [id, this.#snapshot(id)])); }",
            """  #rosterIDs;
  #all(){
    const keys=this.#rosterIDs??=Object.freeze([...this.#actors.keys()].sort());
    const group={};
    for(const id of keys)group[id]=this.#snapshot(id);
    Object.freeze(group);vetted.add(group);
    return group;
  }""",
        )
        return s

    change(files, "session", session)


def road(files):
    def spells(s):
        body = "function current(spell){return effects.filter(e=>e.spell===spell&&live(e));}"
        return edit(
            s,
            body,
            body
            + """
 function affects(spell,id){
    for(const e of effects)if(e.spell===spell&&e.targets.has(id)&&live(e))return true;
    return false;
 }""",
        ).replace(
            "return {add,current,expire,end,live,",
            "return {add,current,expire,end,live,affects,",
        )

    change(files, "steading_effects", spells)

    def turns(s):
        for name in ["Hypnotic Pattern", "Invisibility"]:
            s = edit(
                s,
                "effects.current('" + name + "').some(e=>e.targets.has(r.id))",
                "effects.affects('" + name + "',r.id)",
            )
        # Each observation still refreshes its timestamp. Do not expose a
        # dead body, alarm, last action, or visibility outside actual sight.
        old = """      k.actions.set(r.id, {
        at: clock(),
        stupor: hypnotized(r),
        down: r.actor.hp === 0,
        dead: r.actor.dead,
        action: r.lastAction ?? null,
      });"""
        s = edit(
            s,
            old,
            """      const at=clock(),stupor=hypnotized(r),down=r.actor.hp===0,dead=r.actor.dead,action=r.lastAction??null;
      const prev=k.actions.get(r.id);
      if(!prev||prev.at!==at||prev.stupor!==stupor||prev.down!==down||
          prev.dead!==dead||!Object.is(prev.action,action))
        k.actions.set(r.id,{at,stupor,down,dead,action});""",
        )
        return s

    change(files, "steading_turns", turns)


def resource(files, day):
    def casting(s):
        # Both sealed scripts keep these source references private and frozen.
        # A frozen spell *descriptor* is not evidence of live entitlement.
        s = edit(
            s,
            "const equal=(s,t)=>digest(sorted(s))===digest(sorted(t));",
            """const equal=(s,t)=>{
  const a=sorted(s), b=sorted(t);
  if(a.length!==b.length)return false;
  for(let i=0;i<a.length;i++){
    if(typeof a[i]!=='string'||typeof b[i]!=='string')return digest(a)===digest(b);
    if(a[i]!==b[i])return false;
  }
  return true;
};
const validateTerms=process.env.OBSERVE_COSTS==='check';
function sealTerms(x){
  if(x&&typeof x==='object'){
    for(const q of Object.values(x))sealTerms(q);
    Object.freeze(x);
  }
  return x;
}""",
        )
        # The cache belongs to one native actor and one immutable source index.
        s = edit(
            s,
            "  function snapshot(){",
            """  const descriptors=new WeakMap(),charges=new WeakMap();
  function terms(print,route){
    if(!Object.isFrozen(print))return index.describe(print,route);
    let known=descriptors.get(print);
    if(!known){known=new Map();descriptors.set(print,known);}
    if(!known.has(route))known.set(route,sealTerms(index.describe(print,route)));
    const q=known.get(route);
    if(validateTerms)verifyTerms(q,index.describe(print,route));
    return q;
  }
  function quote(d,route,grant){
    // Only ordinary slot casts have no external sponsorship to bind.
    // Reactions, special actions and book permissions are still checked.
    if(route!=='slot'||grant!==null||!Object.isFrozen(d))return effectiveCast(d,route,grant);
    if(!charges.has(d))charges.set(d,sealTerms(effectiveCast(d,route,null)));
    if(validateTerms)verifyTerms(charges.get(d),effectiveCast(d,route,null));
    return charges.get(d);
  }
  function snapshot(){""",
        )
        s = edit(
            s, "const d=index.describe(print,route);", "const d=terms(print,route);"
        )
        s = edit(
            s,
            "try {cast=effectiveCast(d,route,authority);}",
            "try {cast=quote(d,route,authority);}",
        )
        return (
            "import {deepStrictEqual as verifyTerms} from 'node:assert/strict';\n" + s
        )

    def index(source):
        if day == "2A":
            source = edit(
                source,
                "  const index={sources:rows.map(r=>r.ref),print:n=>unique(packet.index.spells.filter(r=>r.ref.name===n)),",
                """  const spellPrints=new Map();
  for(const {ref} of packet.index.spells)spellPrints.set(ref.name,spellPrints.has(ref.name)?null:ref);
  const index={sources:rows.map(r=>r.ref),print:n=>spellPrints.get(n)??null,""",
            )
        return edit(
            source,
            "  const index={sources:rows.map(r=>r.ref),print:n=>spellPrints.get(n)??null,",
            """  const byClass=new Map();
  for(const item of packet.index.features){
    if(!byClass.has(item.className))byClass.set(item.className,new Map());
    const names=byClass.get(item.className);
    if(!names.has(item.ref.name))names.set(item.ref.name,new Map());
    const ranks=names.get(item.ref.name);
    ranks.set(item.level,ranks.has(item.level)?null:item.ref);
  }
  const index={sources:rows.map(r=>r.ref),print:n=>spellPrints.get(n)??null,""",
        ).replace(
            "feature:(c,n,l)=>unique(packet.index.features.filter(r=>r.className===c && r.ref.name===n && r.level===l)),",
            "feature:(c,n,l)=>byClass.get(c)?.get(n)?.get(l)??null,",
        )

    change(files, "native_payments", casting)
    change(files, "native_source", index)
    if day == "3A":
        key = "adventure/casting_inventory.mjs"
        source = files[key].decode()
        a = source.index("  function projection(id){")
        b = source.index("  function components(", a)
        original = source[a:b].replace(
            "function projection(id)", "function auditInventory(id)"
        )
        files[key] = (
            "import {deepStrictEqual as assertKit} from 'node:assert/strict';\n"
            + source[:a]
            + original
            + """
  const compareKit=process.env.OBSERVE_COSTS==='check';
  function projection(id){
    now();
    // Read the current holder, hands and quantities in one pass over stock.
    const onPerson=[],grip=[];
    let shield=false,count=0;
    for(const x of stock.values()){
      if(!x.alive||x.holder!==id)continue;
      if(x.held){
        count+=x.hands;
        if(x.shield===true)shield=true;
        grip.push({id:x.id,kind:x.kind,quantity:x.quantity,valueCp:x.valueCp});
      }
      onPerson.push({id:x.id,kind:x.kind,held:x.held,quantity:x.quantity,valueCp:x.valueCp});
    }
    const inv={revision,canSpeak:canSpeak(id),freeHand:people.get(id).hands>count,wearingArmor:people.get(id).wearingArmor===true,usingShield:shield,held:grip,onPerson};
    if(compareKit)assertKit(inv,auditInventory(id));
    return inv;
  }
"""
            + source[b:]
        ).encode()


def files(raw, day):
    resource(raw, day)
    common(raw, day)
    if day == "2A":
        town(raw)
    else:
        road(raw)


def driver(text, day):
    if day == "2A":
        return text
    text = edit(
        text,
        "function finish(spec){",
        """let prefixHash=null;
const editionTag=folder.split('/').at(-1);
function finish(spec){""",
    )
    text = edit(
        text,
        "const records=t.session.audit(), stamp=createHash('sha256');",
        "const records=t.session.audit();let stamp=createHash('sha256');",
    )
    start = text.index("const normalize=obj=>")
    end = text.index("assert.ok(boundaryCount>0", start)
    return text[:start] + (HERE / "digest.inc").read_text() + "\n" + text[end:]


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:4]), accelerate=(files, driver))
