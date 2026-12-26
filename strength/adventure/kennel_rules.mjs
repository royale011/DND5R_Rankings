// No unobserved relationship or hidden clock belongs in a player's choice.
import assert from 'node:assert/strict';

export const arms=['ordinary','keeperA','keeperB','bond','stand','fire','literal','wait','placate','retreat','lit','boarding','handler','guarded','immediate','loose'];
export function facts(mode){
  assert.ok(arms.includes(mode));
  return {
    keeper:mode==='keeperA'?'watch-a':mode==='keeperB'?'watch-b':
      ['bond','stand','fire','guarded','immediate','loose'].includes(mode)?'both':null,
    attackVisitors:mode==='literal',onShot:mode==='fire',
    cue:mode==='immediate'?'strike':mode==='loose'?'loose':'pull',holdLine:mode==='stand',nextRound:mode==='wait',
    calm:mode==='placate',withdraw:mode==='retreat',preferHandler:mode==='handler',report:mode!=='guarded'
  };
}
export function goaded(rule,{victim,witnessed,down,shot,direct=false}){
  if(!witnessed)return false;
  if(direct)return true;
  return ['watch-a','watch-b'].includes(victim)&&(rule.keeper==='both'||rule.keeper===victim)
     &&(down||rule.onShot&&shot);
}
export function chain({loose,roll}){
  assert.ok(Number.isInteger(roll)&&roll>0&&roll<=20&&typeof loose==='boolean');
  const dc=loose?10:15;
  const pass=roll+1>=dc;
  return {dc,pass,loose:pass||loose,free:pass&&loose};
}
export function choose({wounded,canSee,free,alarm,corner,calm,canCalm,withdraw,holdLine}){
  if(free&&canSee&&calm&&canCalm)return 'calm';
  if(free&&canSee&&withdraw&&!wounded)return 'leave';
  if(free&&canSee)return 'defend';
  if(alarm&&corner&&!holdLine&&!wounded)return 'step-away';
  if(alarm&&corner&&holdLine)return 'wait';
  return 'continue';
}
// The three new turns occupy a single initiative band. Ties keep the current
// PCs first, then the standing sentries, then the new group. Leave each of
// the original six timestamps unchanged.
export function turnClock(){
  let round=0,used=0;
  return e=>{
    assert.equal(e.count,9);
    if(e.round!==round){round=e.round;used=0;}
    const offset=e.index>=19?Math.max(0,used-1):used++;
    assert.ok(offset>=0&&offset<=5);
    return offset;
  };
}
