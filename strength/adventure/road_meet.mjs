// Only the caster's own sight or an actual local handover authorizes the search.
import { distance,EPS } from './steading_geometry.mjs';
import assert from 'node:assert/strict';

export function response(v){
  if(!v.own.able || v.foes.some(e=>e.visible&&!e.stuporObserved&&!e.sleepObserved))return 'unsafe';
  const wizard=v.allies.find(m=>m.id==='wizard');
  if(!wizard?.visible)return 'check';
  if(wizard.down)return 'aid';
  if(!wizard.dead)return 'stand-by';
  return v.spells.includes('Mage Hand') ? 'succeed' : 'no-tool';
}

export function rendezvous({orders,byId,moveBody,navigate,geometry,missing,note,clock}){
  let phase='post';
  const camp=['camp'], base=['junction'];
  const point=geometry.points;
  // The return leg is the reverse of the known branch. A globally
  // shortest path would cut through the unseen wolf yard and dining hall.
  const waitPoint=[585,-35,0];
  return (r,v,budget)=>{
    if(r.id!=='warlock'||phase==='done'||clock()<=10230)return false;
    if(orders[r.id].watchPoint!=='junction2')return false;
    const contact=response(v);
    if(contact==='unsafe')return false;
    if(phase==='post'){
      if(r.node!=='junction2'){missing('Prior rendezvous point was not reached');return true;}
      phase='back';
      note({action:'meet-start',id:r.id,from:r.xy,reason:'agreed rendezvous',wizardVisible:v.allies[0].visible});
    }
    if(phase==='back'){
      navigate(r,camp,budget);
      if(!camp.length){
        assert.ok(distance(r.xy,point.camp)<EPS);
        phase='main';
        note({action:'reach-camp',id:r.id,point:r.xy});
      }
      return true;
    }
    if(phase==='main'){
      navigate(r,base,budget);
      if(!base.length){
        assert.ok(distance(r.xy,point.junction)<EPS);
        phase='meet';
        note({action:'reach-front',id:r.id,point:r.xy});
      }
      return true;
    }
    if(phase==='meet'){
      moveBody(r,waitPoint,budget,{area:'outside'});
      if(distance(r.xy,waitPoint)<EPS)phase='check';
      return true;
    }
    assert.equal(phase,'check');
    const seen=v.allies.find(m=>m.id==='wizard');
    note({action:'meet-check',id:r.id,point:r.xy,witness:seen,decision:contact,
          tools:v.spells,known:v.knowledge.places});
    phase='done';
    if(contact==='succeed'){
      assert.ok(byId.get('wizard').actor.dead);
      orders[r.id].goal='explore';
      r.delegate=true;
    }else{
      orders[r.id].goal='hold';
      if(contact==='aid'||contact==='check')missing('No verified handover at the rendezvous');
    }
    return true;
  };
}
