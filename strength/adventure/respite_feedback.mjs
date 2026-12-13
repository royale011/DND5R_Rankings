// Knowledge, not a roll trace: no observer, threshold or die enters this type.
import assert from 'node:assert/strict';
const kinds=['hide','pick-passage','unlock'];

export function feedback(mode){
  assert.ok(['known','concealed'].includes(mode));
  const last=new Map(),events=[],current=new Set();
  function record(who,action,place,passed,at){
    assert.ok(kinds.includes(action)&&typeof passed==='boolean');
    const signal=action==='hide'&&mode==='concealed'?'undisclosed':passed?'success':'failure';
    const entry=Object.freeze({who,action,place,signal,at,serial:(last.get(who)?.serial??0)+1});
    last.set(who,entry);events.push(entry);current.add(who);
  }
  return {record,personal:who=>last.get(who)??null,report:()=>structuredClone(events),
    visit(who,where){if(last.get(who)?.place!==where)current.delete(who);},
    here:who=>current.has(who)};
}

// Null means there is no personal feedback on this attempt. An unseen failure
// or a low successful total cannot manufacture permission for another roll.
export function retry(signal,{who,action,place,after,available,safe}){
  return safe===true&&available===true&&signal?.signal==='failure'&&
    signal.who===who&&signal.action===action&&signal.place===place&&signal.serial>after;
}

export function decisions(s,turn,find,style,limit){
  assert.ok(['known','once'].includes(style)&&Number.isSafeInteger(limit)&&limit>0&&limit<=64);
  const own=id=>s.view(id).observation.visible;
  return function perform(id,action,channel){
    assert.ok(kinds.includes(action));
    const place=own(id).at;
    if(action==='hide'&&own(id).stillHidden===true)return true;
    let used=0,previousFailure=null;
    while(used<limit){
      const previous=own(id).lastCheck?.serial??0;
      let offered=false;
      const ok=turn(id,v=>{
        if(offered)return action==='unlock'?find(v,'open-door',d=>d.channel==='free'):null;
        const d=find(v,action,q=>!channel||q.channel===channel);
        // A fresh object interaction and the check are different things.
        if(!d&&action==='pick-passage')return find(v,'hold',q=>q.item==='rogue-tools'&&q.channel==='free');
        if(previousFailure){
          const here=v.observation.visible;
          if(here.at!==place||!here.sameAttempt||here.lastCheck?.serial!==previousFailure.serial||
            !retry(here.lastCheck,{who:id,action,place,after:previousFailure.after,
              available:!!d,safe:action!=='hide'||place==='cove'}))return null;
        }
        if(d)offered=true;
        return d;
      });
      if(!ok)return false;
      if(!offered)return false;
      const now=own(id),status=now.lastCheck;
      if(!status||status.serial<=previous||status.action!==action||status.who!==id||status.place!==place)return false;
      used++;
      if(status.signal!=='failure'||style==='once')return true;
      // After entry, do not fish for a better Hide result. A shut lock has
      // its own visible feedback; a new attempt still needs a current offer.
      const safe=place===now.at&&(action!=='hide'||place==='cove');
      if(!safe)return true;
      if(!now.sameAttempt)return false;
      previousFailure={serial:status.serial,after:previous};
    }
    s.pauseAttempts();
    return false;
  };
}
