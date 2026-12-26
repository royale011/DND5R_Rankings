// Public signals only. The action after contact is a separate question.
import assert from 'node:assert/strict';

export function atEntrance({underAttack=false,intercepted=false,visibleHarm=false,withdraw=true,
  safeMeeting=true,canHelp=true,now,firstAction,withTeam,deadline=null}){
  assert.ok([underAttack,intercepted,visibleHarm,withdraw,safeMeeting,canHelp].every(x=>typeof x==='boolean'));
  assert.ok([now,firstAction,withTeam].every(Number.isSafeInteger)&&now>=0&&firstAction>=now&&withTeam>=firstAction);
  if(deadline!==null)assert.ok(Number.isSafeInteger(deadline)&&deadline>=0);
  if(underAttack||intercepted)return 'contact';
  if(visibleHarm&&canHelp)return 'intervene';
  if(deadline!==null&&firstAction<=deadline&&withTeam>deadline&&canHelp)return 'intervene';
  if(!withdraw)return 'blocked';
  if(!safeMeeting)return 'retreat';
  return 'meet';
}

// A failed opening does not make the entire den an unavoidable fight.
export function perimeter({post,noise=false,cross='none',quietLook=false}){
  assert.ok(typeof post==='boolean'&&typeof noise==='boolean'&&typeof quietLook==='boolean'&&
    ['none','wade','scout'].includes(cross));
  if(!post)return {event:'clear',canLeave:true,guardsSeen:false};
  if(noise)return {event:'bows',canLeave:false,guardsSeen:false};
  if(cross==='wade')return {event:'contact',canLeave:false,guardsSeen:true};
  if(cross==='scout')return {event:'initiative',canLeave:false,guardsSeen:true};
  return {event:quietLook?'observe':'approach',canLeave:true,guardsSeen:false};
}
