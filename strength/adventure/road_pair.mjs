// A second character can follow actual directions. A description never
// reveals the image to them and never gives them the paper.
import {distance,EPS} from './steading_geometry.mjs';
import assert from 'node:assert/strict';
export function joint({pcs,orders,clock,moveBody,navigate,note,missing,own,silenceAt,
   blockedSound,stock,knowledge,geometry}){
  const [,,hand,guide]=pcs;
  const leg=['camp'];
  let wait='rear',staging=false;
  function move(r,v,budget){
    if(r!==hand||clock()<=10290||wait==='ready')return false;
    if(v.foes.some(f=>f.visible&&!f.sleepObserved&&!f.stuporObserved))return false;
    if(wait==='rear'){
      if(r.node!=='junction2'){missing('No agreed second patrol');return true;}
      note({action:'second-return',at:clock(),id:r.id,from:r.xy});
      wait='camp';
    }
    if(leg.length){
      navigate(r,leg,budget);
      if(!leg.length)assert.ok(distance(r.xy,geometry.points.camp)<EPS);
    }else if(!staging){
      const p=[590,-900,0];
      moveBody(r,p,budget,{area:'camp'});
      if(distance(p,r.xy)<EPS){
        staging=true;
        note({action:'stand-by',id:r.id,point:r.xy});
      }
    }
    return true;
  }
  function collect(r){
    assert.ok(r===guide);
    const marks=knowledge.get(r.id).search;
    assert.ok(marks.has('pit')&&marks.has('d33-secret')&&marks.has('cask'));
    orders[r.id].goal='return';
    r.hasDirections=true;
    note({action:'found-without-crossing',id:r.id,from:r.xy});
  }
  function report(r){
    assert.ok(r===guide&&r.hasDirections&&wait==='camp');
    if(!staging||hand.actor.dead||hand.actor.hp===0||r.area!=='camp'||
       distance(r.xy,hand.xy)>30||silenceAt(r.xy)||silenceAt(hand.xy)||
       blockedSound(r.xy,hand.xy)||!stock.inventory.forActor(r.id).read().canSpeak){
      missing('No handover of observations');return;
    }
    own(r,'describe route','project:3A-firsthand-route',()=>{
      r.hidden=null;
      wait='ready';hand.delegate=true;
      hand.directions={at:clock(),from:r.id};
      orders[r.id].goal='hold';orders[hand.id].goal='explore';
      return {to:hand.id,from:r.xy,listener:hand.xy,feet:distance(r.xy,hand.xy),
       message:['opened door','floor edge','apparent barrel','suspected image']};
    });
  }
  return {move,collect,report};
}
