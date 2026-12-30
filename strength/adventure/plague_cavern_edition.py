"""Build an opt-in cavern child, leaving the verified logistics release alone."""
import argparse
import shutil
import tempfile
from pathlib import Path

from . import plague_edition, plague_cavern_rules, party_edition
from .native_edition import once
from .live_pilot import HERE, encode, refresh_runtime_manifests, sha, tree, write

MODULES = ('plague_cavern.mjs', 'plague_cavern_policy.mjs')


def host(raw):
    """Checked seams in a new entry; the parent's entry is shipped unchanged."""
    def bind(old, new):
        nonlocal raw
        raw = once(raw, old.encode(), new.encode())

    bind('import {bindSaprophyticPlague}', 'import {installCavernSites,bindCavern} from "./plague_cavern.mjs";\nimport {bindSaprophyticPlague}')
    bind("from './plague_disease.mjs'", "from './plague-cavern-disease.mjs'")
    bind('export function openPlague(', 'export function openCavern(')
    bind('  const ids=[...ORIGINAL,', "  need(!includeNutritionWitness,'the cavern edition uses the original four PCs');\n  let cavern;\n  const ids=[...ORIGINAL,")
    bind('  const initialIds=items.map', '  const chapter=installCavernSites({places,edges,items,poses,npc,npcRows,addNpc});\n  const initialIds=items.map')
    bind("componentText:'diamonds',weightLb:0.1,sourceRef:'P2:actual-300GP-diamonds'", "componentText:'a diamond worth 300+ GP, which the spell consumes',weightLb:0.1,sourceRef:'P2:actual-300GP-diamonds'")
    bind('state:{hp:a.hp,maxHp:4,', 'state:{hp:a.hp,maxHp:a.p.hp,')
    bind('speed:Math.max(0,30-5*a.exhaust)', 'speed:Math.max(0,a.p.speed-5*a.exhaust)')
    bind('return x.known&&y.known&&distance(x.point,y.point)<=n+1e-7;', 'return x.known&&y.known&&(cavern?.connected(x,y)??true)&&distance(x.point,y.point)<=n+1e-7;')
    bind("return x.known&&y.known&&!conditions.get(a)?.has('Blinded')", "return x.known&&y.known&&(cavern?.connected(x,y)??true)&&!conditions.get(b)?.has('Invisible')&&!conditions.get(a)?.has('Blinded')")
    bind('    return {from,to,fromPoint,toPoint,feet,cost,turn:turn.id,duration};', '    const passengers=cavern.path(id,d,{from,to,feet,fromPoint,toPoint});\n    return {from,to,fromPoint,toPoint,feet,cost,turn:turn.id,duration,passengers};')
    bind("return {ok:true,apply:true,effects:[moveEffect(ctx.actorId,m.from,m.to,m.from+'>'+m.to)]};", 'return cavern.walkEffects(ctx,m);')
    bind("      moving.delete(ctx.actorId);poses.set(ctx.actorId,offset(ctx.actorId));queue({at:clock(),kind:'contacts'});", "      cavern.walkArrive(ctx,moving.get(ctx.actorId));\n      moving.delete(ctx.actorId);poses.set(ctx.actorId,offset(ctx.actorId));queue({at:clock(),kind:'contacts'});")
    bind("      need(d.itemId!=='library-book'", "      cavern.itemAccess(d.itemId);\n      need(d.itemId!=='library-book'")
    bind("    precheck(){throw Error('source world events are not player declarations');}", "    observes:['threat','reservoir','spread','recurrence','evacuation'],\n    precheck(){throw Error('source world events are not player declarations');}")
    bind("      if(w.kind==='road-pace-lost'&&", "      if(w.kind.startsWith('cavern:'))return cavern.worldPlan(w);\n      if(w.kind==='road-pace-lost'&&")
    bind("      if(w.kind==='initial-patient'){", "      if(w.kind.startsWith('cavern:'))return cavern.worldApply(ctx,w);\n      if(w.kind==='initial-patient'){")
    bind('  session=new AdventureSession(', '''  cavern=bindCavern({ids,adapters,adapter,body,member,party,places,poses,conditions,prone,position,zone,
    within,visible,ordinary,able,clock,dice,queue,observe,info,effect,note,inventory,dropNow,actualExhaust,
    session:()=>session,disease:()=>disease,moving});
  session=new AdventureSession(''')
    bind('    creature:id=>({type:', '    networkActive:()=>cavern.networkActive(),\n    creature:id=>chapter.creatures[id]??({type:')
    bind("queue({at:57600,kind:'npc-meal-start',subject:row.id});", "if(nutrition.has(row.id))queue({at:57600,kind:'npc-meal-start',subject:row.id});")
    bind('    return copy({now:clock(),actorId:id,own:', '    return copy({cavern:cavern.view(id),now:clock(),actorId:id,own:')
    bind("coverage:'logistics/individual-contagion slice only; all cave and regional completion remain unbound'", "coverage:'3B cavern project; see cavern coverage and unresolved effects'")
    bind('      unbound:[', '      cavern:cavern.report(),\n      unbound:cavern.unbound,\n      parentUnbound:[')
    start = raw.index(b'      parentUnbound:[')
    return raw[:start] + raw[raw.index(b'      executionGaps:', start):]


def disease(raw):
    # Keep existing infections, accumulated Exhaustion, spoiled food and symptom ticks.
    raw = once(raw, b'record,sourceRef})', b'record,sourceRef,networkActive})')
    raw = once(raw, b"if(a.dead)return {status:'dead'};", b"if(a.dead)return {status:'dead'};\n    if(!networkActive())return {status:'network-severed'};")
    raw = once(raw, b'contagious(id){return !body', b'contagious(id){return networkActive()&&!body')
    raw = once(raw, b'    publicSymptoms(id)', b'''    transmission(){return {connected:networkActive(),
      livingCases:[...states].filter(([id,s])=>s.infection&&!body(id).dead).map(([id])=>id),
      contagiousCases:[...states].filter(([id,s])=>s.infection&&!body(id).dead&&networkActive()).map(([id])=>id)};},
    sever(ctx){
      once(ctx,'sever-network');
      for(const {infection} of states.values())if(infection)infection.compelled=false;
      event('mycelial-connection-lost',{existingInfectionsRemain:true});
    },
    publicSymptoms(id)''')
    return once(raw, b'i.compelled=true;', b"if(!networkActive())return {changed:false};i.compelled=true;")


def build(work):
    parent = plague_edition.build(work)
    work = Path(work).resolve()
    original = tree(parent)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp) / 'edition'
        shutil.copytree(parent, dest)
        (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        for name in MODULES:
            shutil.copyfile(HERE / name, adv / name)
        # The flight graph already contains the L7 junction link. Remove the
        # redundant manual link from the child installation, not shared Session.
        cavern = adv / 'plague_cavern.mjs'
        cavern.write_bytes(once(cavern.read_bytes(), b".concat([['junction','kitchen'],['cave','out-of-contact']])",
                                b".concat([['cave','out-of-contact']])"))
        write(adv / 'plague-cavern-host.mjs', host((adv / 'plague.mjs').read_bytes()))
        write(adv / 'plague-cavern-disease.mjs', disease((adv / 'plague_disease.mjs').read_bytes()))
        write(adv / 'plague-cavern-sources.json', encode(plague_cavern_rules.evidence()))
        write(adv / 'plague-cavern-build.json', encode({
            'parent': parent.name, 'parentFiles': original, 'importer': sha(Path(__file__).read_bytes()),
            'scope': 'Project cavern in the original Session/party; no full chapter or ranking.'}))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'changed cavern address')
        else:
            dest.rename(out)
    party_edition.require(tree(parent) == original, 'changed logistics parent')
    return out


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work', type=Path, required=True)
    print(build(cli.parse_args().work))
