    function decideStun(id,timing) {
       // Party observations only. The mage has declared the Foresight plan before leaving.
       const ahead=k=>relative(id,k)>0&&relative(id,k)<relative(id,fighter);
       const blows=turns.filter(v=>v[1]===fighter&&v[2]==='blade');
       const one=Math.max(0,...blows.map(v=>v[5]-v[6]));
       const sequence=new Map();
       for (const v of blows) {
          const phase=Math.floor(v[0]/6);
          const key=phase+':'+v[3];
          sequence.set(key,(sequence.get(key)??0)+v[5]-v[6]);
       }
       const series=Math.max(0,...sequence.values());
       const follow=turns.some(v=>v[1]===fighter&&v[2]==='legendary');
       const wounded=ids.filter(k=>pc(k).hp*2<=pc(k).p.hp);
       const support=(ally,who)=>{
          const unit=pc(ally);
          if(!ahead(ally)||!able(ally)||hands(ally)>=2)return false;
          const risk=follow&&unit.hp<=one;
          if(risk)return false;
          // A touch pledge cannot presume a future move through intervening bodies.
          if(unit.p.cls==='Paladin'&&canTouch(ally,who)&&unit.lay>0)return true;
          // If we forgo the stun, nobody is committed to a handoff.
          // Check the same rescuer's availability to heal instead.
          return unit.p.cls==='Cleric'&&
             ((unit.channel>0&&(unit.p.short==='Life'||who!==ally))||
              (unit.prepared.has('Heal')&&unit.slots[5]>0));
       };
       const need=wounded.filter(k=>follow&&pc(k).hp<=one||
          (pc(k).hp<=series&&!ids.some(ally=>support(ally,k))));
       const paidSpell=!!quote(id,'Power Word Stun','slot',8);
       const role=id===subject?'grand':'wish';
       const priority=paidSpell?'slot':role==='grand'?role:
          wounded.length&&(!pc(id).prepared.has('Foresight')||need.length)?role:null;
       effect.choices??=[];
       effect.choices.push({at:clock()-first,id,one,series,follow,wounded,need,
         hp:ids.map(k=>pc(k).hp),order:order.slice(),timing,paidSpell,
         forecast:pc(id).prepared.has('Foresight'),priority});
       return priority;
    }
