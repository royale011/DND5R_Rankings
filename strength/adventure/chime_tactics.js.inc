          // The DM announces uses as they occur in this separate capability
          // comparison. No chance, future save, exact HP or charge is exposed
          // to the blind controller. The schedule stops at the agreed turn.
          if(s.turn().round<=pressure && target.called<5){
            const name=({Wizard:'Disintegrate',Bard:pressureSpell,Paladin:'Banishment'})[id];
            if(name){
              const levels=id==='Wizard'?[6,7,8,9]:id==='Paladin'?[5,4]:[5,6,7,8,9,4];
              const rank=levels.find(k=>v.own.state.slots[k-1]>0);
              if(rank&&cast(s,id,name,rank))continue;
            }
            if(tryAction(s,id,'pass'))continue;
          }
