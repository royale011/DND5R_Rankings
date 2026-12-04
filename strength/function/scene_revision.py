"""Reversible encounter corrections over the signed scenario bundles, December 2026."""
from pathlib import Path

VERSION = 'visible-transfer-20261205'
RECEIPT = 'function-scene-revision.json'


def install(files):
    trial='tier-adventure-days/trial/'
    jobs='tier-adventure-days/field-trial/jobs.mjs'
    high=trial+'high.mjs'
    feat='published-coverage/official_feat_runtime.mjs'
    driver='function_vector_driver.mjs'
    def edit(k,old,new):
        if files[k].count(old)!=1:
            raise ValueError(('scene revision anchor',k,old[:72],files[k].count(old)))
        files[k]=files[k].replace(old,new)
    # The general replay bundle predates the Splicer field adapter. The
    # source-only specialist edition already installs this exact hook.
    if 'specialistPet.fieldGround(' not in files[jobs]:
        source=Path(__file__).resolve().parents[2]/'docs/work-notes/published-coverage'
        for name in ('specialist_splicer.mjs','specialist_facts.mjs','specialist-target-facts.json'):
            files['published-coverage/'+name]=(source/name).read_text('utf8')
        files[jobs]="import * as specialistPet from '../../published-coverage/specialist_splicer.mjs';\n"+files[jobs]
        edit(jobs,'fresh(d);let stopped=false;',"""fresh(d);let stopped=false;
      const web=specialistPet.fieldGround(d,q,approach,c,barbsFieldSave);
      if(web?.success)return turn?.5:1;
      if(web?.main)continue;""")
    # The old roll (including the real origin feat) is kept. The reactor is the
    # caster, in their own room. No second die and no action on a remote ally.
    edit(feat,'function plainAbility(a,dc,modifier,dice){',
         'function plainAbility(a,dc,modifier,dice,flash=false){')
    edit(feat,"return (paidChoice(a.p)==='Tactical Combatant'?honed(a,dc,total,dice):total)>=dc;",
    """const score=paidChoice(a.p)==='Tactical Combatant'?honed(a,dc,total,dice):total;
  if(score>=dc)return true;
  if(flash&&a.genius>0&&a.react&&score+Math.max(1,a.p.prime)>=dc){
    a.react=false;a.genius--;a.w.sceneCount?.('flash');return true;
  }
  return false;""")
    for path,dc,rng in ((high,'19','d.rd[i]'),(jobs,'10+rank','d.r')):
        start='plainAbility(a,'+dc+','
        line=next(l for l in files[path].splitlines() if start in l)
        edit(path,line,line.replace(','+rng+')',','+rng+',d.w.sceneRevision)'))
    # The printed robot is grounded, STR 20 and DEX 14, not immune to
    # Restrained. A stationary operator still needs to lose their action.
    edit(jobs,"if(t!==3&&(cast(d,'Web')||cast(d,'Entangle')))stopped=",
    """if(t===3&&d.w.sceneRevision&&q.name==='Combat Robot'&&p.gear.has('cube')&&a.hp>0&&!a.rageOn){
          // One fresh, attuned XDMG cube in this independent post, not eight free walls.
          const available=a.special.sceneCube??10;
          if(available>=5){
            a.special.sceneCube=available-5;a.con='Wall of Force';
            d.w.sceneCount?.('Wall of Force/cube');return 1;
          }
        }
        if(t===3&&d.w.sceneRevision&&d.w.tryRestraint!==false&&q.name==='Combat Robot'&&
          (a.can('Web')||a.can('Entangle'))){
          const spell=a.can('Web')?'Web':'Entangle', payment=cast(d,spell);
          if(!payment)throw Error('unpaid restraint');
          a.con=spell;d.w.sceneCount?.(spell+'/'+payment[0]);
          const dc=payment[0]==='web'?13:p.dc;
          stopped=!barbsFieldSave(d,spell==='Web'?2:5,dc,{urgent:true});
        }else if(t!==3&&(cast(d,'Web')||cast(d,'Entangle')))stopped=""")
    # Earlier guaranteed routes (notably upcast Fly) retain priority. Exact
    # arrival is scored, even after a mishap. It is not a passenger survival test.
    edit(jobs,"if(group===3&&fly&&['slot','lesserSpellSurge'].includes(fly[0])){a.pay('Fly',fly);return 1;}",
    """if(group===3&&fly&&['slot','lesserSpellSurge'].includes(fly[0])){a.pay('Fly',fly);return 1;}
    if(t===3&&group===3&&d.w.sceneRevision&&p.speed>=10){
      // Willing, visible passengers start at 0, 10 and 20 ft in one line.
      // Move to the middle, spending 10 ft. The landing is in sight, no token.
      const ticket=a.can('Teleport');
      if(ticket){
        a.pay('Teleport',ticket);d.w.sceneCount?.('Teleport/'+ticket[0]);
        for(;;){
          const roll=d.r.die(100);
          if(roll<=5){
            const damage=d.r.sum(3,10);
            d.w.sceneCount?.('mishap');d.w.sceneCount?.('forcePerTraveller',damage);
            a.hit(damage,d.r);continue;
          }
          const result=roll<=13?'similar':roll<=24?'offTarget':'onTarget';
          d.w.sceneCount?.(result);return Number(roll>=25);
        }
      }
    }""")
    # Train the optional restraint line separately. A legal new spell should
    # not force a runner already stopped reliably in melee to be let through.
    edit(driver,'const scores=[];',"""const scores=[];
    world.tryRestraint=true;
    if(world.sceneRevision&&spec.kind==='field'&&spec.task===7&&!spec.branch&&t===2){
      let best=-1,choice=false;
      for(const enabled of [false,true]){
        world.tryRestraint=enabled;
        let score=0;
        for(let i=0;i<spec.screen;i++)score+=run(0,seat,i,spec.train)[0];
        if(score>best){best=score;choice=enabled;}
      }
      world.tryRestraint=choice;
    }""")
    # No part of a screen/training sample contributes to the cost tallies.
    edit(driver,'spec={...supplied,...job};',"""spec={...supplied,...job};
  world.sceneRevision=spec.sceneRevision!==false;""")
    edit(driver,'const sums=[],paths=[];',"""const sums=[],paths=[],costs={};
    world.sceneCount=(k,n=1)=>{costs[k]=(costs[k]??0)+n;};""")
    edit(driver,'all[seat]={policy,mean:sums.map(x=>x/spec.samples),traces:paths};',
         'delete world.sceneCount;all[seat]={policy,mean:sums.map(x=>x/spec.samples),traces:paths,costs};')
    return files
