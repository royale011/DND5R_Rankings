"""Build the physical D33 access child from the immutable Steading edition."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from . import steading_edition, steading_guide_rules
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree
from .native_edition import once

CONTRACT_SHA = '8ef177b843319433c9ba6a93e0fb8f846a2d1c9c7f06d78562dbb0a401ad76d7'


def patch(path, seams):
    data = path.read_bytes()
    for old, new in seams:
        data = once(data, old.encode(), new.encode())
    path.write_bytes(data)


def install(adv):
    # Opt-in seams on the child's copies only. Reuse existing movement,
    # inventory, initiative and payment rather than cloning them.
    patch(adv/'steading.mjs', [
        ('arrowCount=20}={})', 'arrowCount=20,extension=null}={})'),
        (" items.push(item('camp-ink'", " for(const q of extension?.items??[])items.push(item(q.id,q.name,q.holder));\n items.push(item('camp-ink'"),
        ('variant,orders,stock,sourceStatus', 'variant,orders,stock,extension,sourceStatus'),
        ('entities:[],evidenceIdentities:[token],adapters:', 'entities:[],evidenceIdentities:[token],deadline:extension?{at:EPOCH+10800,sourceRef:REF}:null,adapters:'),
        ("['main','goal','releaseConcentration','challenge'].includes(k)", "(['main','goal','releaseConcentration','challenge'].includes(k)||extension&&['mapHandling','watchPoint'].includes(k))"),
        ("(!q.goal||['intercept'", "(q.mapHandling===undefined||['take','hold','drop','stow','none'].includes(q.mapHandling))&&(q.watchPoint===undefined||['junction','junction2'].includes(q.watchPoint)||extension?.localWatch&&q.watchPoint==='road')&&(!q.goal||['intercept'"),
    ])
    patch(adv/'steading_turns.mjs', [
        ('variant,orders,stock,sourceStatus', 'variant,orders,stock,extension=null,sourceStatus'),
        ("fn,channel='main'){", "fn,channel='main',readings=[]){"),
        ('cost:{[channel]:1}},effects:[],detail:{action:name', 'cost:{[channel]:1}},effects:readings,detail:{action:name'),
        ('function item(r,kind,itemId,to=null,{main=false}={})', "function item(r,kind,itemId,to=null,{main=false,source=ref('Utilize'),after}={})"),
        ("own(r,kind+' '+itemId,ref('Utilize'),", "own(r,kind+' '+itemId,source,"),
        ('declaredPlan:plan};},channel);', 'declaredPlan:plan,...after?.()};},channel);'),
        ("   if(edge?.gate==='pit-cover'){missing(", "   if(edge?.gate==='pit-cover'&&!access?.pit(r,edge,point,budget-used,passageCost(r,edge))){\n    if(access)return used;\n    missing("),
        # Project forward watch: the second force physically prepares in the
        # foyer. It still awaits the clock or an audible warning.
        ("  r.held=['greatclub'];r.items=", """  if(extension?.localWatch&&r.force===2){
    r.xy=[-20-r.formation*20,-40,0];r.node='gateIn';r.area='foyer';r.forwardWatch=true;}
   r.held=['greatclub'];r.items="""),
        ('r.alarmAt??EPOCH+5880;', 'r.alarmAt??(r.forwardWatch?EPOCH+480:EPOCH+5880);'),
        ("r.path=r.load?['service','store']", "r.path=r.forwardWatch?[]:r.load?['service','store']"),
        ("'junction2','exit2']:['gateIn','gateOut','road','bridgeW','bridgeE','junction','exit'];note({action:'dispatch-authorized'", "'junction2','exit2']:[...(r.forwardWatch?[[-15,-40,0]]:[]),'gateIn','gateOut','road','bridgeW','bridgeE','junction','exit'];note({action:'dispatch-authorized'"),
        ('  for(const n of rows){if(n===r||n.actor.dead||n.area', """  if(extension?.localWatch&&kind==='alarm'&&r.force===1&&r.area==='outside'&&doors.get('front-gate').open){
   const mouth=[0,0,0];
   for(const n of rows)if(n.forwardWatch&&n.area==='foyer'&&!interrupted(n)&&
      distance(r.xy,mouth)+distance(mouth,n.xy)<=120&&!blockedSound(r.xy,mouth)&&!blockedSound(mouth,n.xy))
    alarmReceipt(r.id,'actual first sortie shout through the open gate along a clear 120-foot sound path',n);
  }
  for(const n of rows){if(n===r||n.actor.dead||n.area"""),
        ("  if(r.id==='camp-guide-01'){", """  if(r.id==='camp-guide-01'&&access){
   if(!mapReceipt)access.accept(r,currentSpeed(r),mapOpened,receipt=>{
    mapReceipt=receipt;note({action:'usable-locator-received',...receipt});
   });
   return true;
  }
  if(r.id==='camp-guide-01'){"""),
        ("  if(!['explore','return'].includes(orders[r.id].goal))return list;", """  const alternate=access?.menu(r,{node,mapOpened,goal:orders[r.id].goal,handling:orders[r.id].mapHandling});
  if(alternate)return alternate;
  if(!['explore','return'].includes(orders[r.id].goal))return list;"""),
        ("function mapAction(r,choice,budget){const k=knowledge.get(r.id);", """function mapAction(r,choice,budget){const k=knowledge.get(r.id);
   if(access?.act(r,choice,budget,{mapOpened,open:()=>{mapOpened=true;},clearHandling:()=>{delete orders[r.id].mapHandling;}}))return true;"""),
        ("    else if(r.node==='camp'){if(stock.inventory.inspect('d33-rift-map')?.holder===r.id){", """    else if(r.node==='camp'){if(access){
     if(access.present(r))moveBody(r,[r.xy[0]-5,r.xy[1],r.xy[2]],budget,{area:'camp'});
    }else if(stock.inventory.inspect('d33-rift-map')?.holder===r.id){"""),
        ("  if(['explore','return'].includes(v.order.goal)&&(v.own.invisible", """  if(access&&v.order.main==='wait')return true;
   const handling=access&&v.order.mapHandling&&v.exploration.find(q=>q.kind.startsWith('paper-'));
   if(handling){mapAction(r,handling,budget);return true;}
   if(access?.recover(r,orders[r.id]))return true;
   if(['explore','return'].includes(v.order.goal)&&(v.own.invisible"""),
        (" const adapter={id:'steading-source'", """ const access=extension?.create({stock,clock,geometry,knowledge,interrupted,item,own,check,
    navigate,ground,near,visible,illuminated,classify,moveBody,note,day,save,damage,byId,blockedSound,silenceAt,
    cast,effects,bodies,doors});
  const adapter={id:'steading-source'"""),
        ('material:[...gaps.values()]', 'material:[...gaps.values(),...(access?.pitGaps()??[])]'),
        ("if(status().forces.some(f=>f.passed.length))", "if(!access&&status().forces.some(f=>f.passed.length))"),
        ("if(mapReceipt&&status().forces.every(f=>f.halted)){done=true;stopReason='local-chain-complete';return true;}", """if(mapReceipt&&status().forces.every(f=>f.halted||access&&f.passed.length)){
     done=status().forces.every(f=>f.halted);stopReason=done?'local-chain-complete':'locator-received-after-missed-intercept';return true;}"""),
        ("     for(const q of f)if(q.halted", """     if(access)for(const q of f){
      const r=byId.get(q.members[0]);if(q.passed.length&&!r.passedObserved){r.passedObserved=true;
       note({action:'intercept-window-lost',force:q.id},[{kind:'observed',subject:q.id,field:'march',value:'passed'}]);}}
     for(const q of f)if(q.halted"""),
    ])


def build(work):
    work = Path(work).resolve()
    if work == ROOT or work.is_relative_to(ROOT):
        raise ValueError('use a workspace outside the repository')
    rules = steading_guide_rules.evidence()
    contract = (HERE/'card_contracts.mjs').read_bytes()
    if sha(contract) != CONTRACT_SHA:
        raise ValueError('unreviewed 3A card contract')
    parent = steading_edition.build(work)
    before = tree(parent)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(parent,dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        install(adv)
        for file in ('steading_guide.mjs','steading_pit.mjs','steading_guide_policy.mjs','card_contracts.mjs','objectives.mjs'):
            shutil.copyfile(HERE/file,adv/file)
        binding_file = adv/'steading-binding.json'
        binding = json.loads(binding_file.read_bytes())
        spell = rules['Dimension Door']
        if binding['refs']['spells-xphb:Dimension Door']['objectSha256'] != spell['ref']['objectSha256']:
            raise ValueError('D33 Dimension Door differs from the native payment source')
        spike = rules['Iron Spike']
        binding['refs']['d33:Iron Spike'] = spike['ref']
        binding['raw']['d33:Iron Spike'] = spike['raw']
        binding_file.write_bytes(encode(binding))
        (adv/'steading-guide-binding.json').write_bytes(encode(dict(
            sources=rules, parent=parent.name, contractSha256=CONTRACT_SHA,
            revision='3A-reliable-next-locator-v1', fixture='project:3A-D33-foot-access-v1',
            importerSha256=sha(Path(__file__).read_bytes()))))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        (dest/'manifest.json').write_bytes(manifest)
        if out.exists():
            if tree(out) != tree(dest):
                raise ValueError('existing D33 child differs from its manifest')
        else:
            dest.rename(out)
    if tree(parent) != before:
        raise ValueError('Steading ancestor was modified')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', required=True)
    print(build(parser.parse_args().work))
