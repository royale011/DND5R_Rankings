        if(target){
          // Only a conscious observer in the inner chamber can signal.
          // This is a brief, prearranged call on their turn. In this plan
          // the four enter together. Nobody receives HP numbers from allies.
          if(warn && v.hurt && !calledOff && s.turn().round<=pressure && target.called<cap && !target.asleep){
            signals.push({at:s.now(),round:s.turn().round,id,hp:v.own.state.hp});
            calledOff=true;
          }
          if(target.asleep){
            if(v.chime>0&&tryAction(s,id,'chime'))return 'chime-cast';
          }else{
            // A single volley is precommitted. It needs no announcement of
            // resistance and cannot drain five charges with three casters.
            const press=!calledOff&&s.turn().round<=pressure&&
              (cap===0 || target.called<cap);
            if(press&&!(parallel&&id===rod)){
              const name=({Wizard:'Disintegrate',Bard:pressureSpell,Paladin:'Banishment'})[id];
              if(name){
                const levels=id==='Wizard'?[6,7,8,9]:id==='Paladin'?[5,4]:[5,6,7,8,9,4];
                const rank=levels.find(k=>v.own.state.slots[k-1]>0);
                if(rank&&cast(s,id,name,rank))continue;
              }
            }else if(id===rod&&tryAction(s,id,'rod-attack',{strikes:2}))continue;
          }
        }
