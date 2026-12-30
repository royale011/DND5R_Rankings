        if(current==='Paladin'&&!a.lay&&canTouch(current,target)){
           // A payment distinct from Lay on Hands, on this actual turn.
           const rank=a.slots.findIndex(n=>n>0)+1;
           if(rank&&castAt(current,'Cure Wounds','slot',rank,target)){
              const gift=Math.max(1,sum(2*rank,8,current,'touch-cure',target)+a.p.prime);
              const n=wake(target,gift,'Cure Wounds');
              log(current,'recovery-cast',target,rank,gift,n);continue;
           }
        }
        // In the absence of another conscious healer, the Wizard may give up
        // the ninth slot for actual rescue rather than the preannounced buff.
        if(current==='Wizard' && !living().some(id=>['Paladin','Cleric'].includes(pc(id).p.cls))){
          if(castAt(current,'Heal','wish',6,target)){
             const n=wake(target,70,'Heal');log(current,'recovery-cast',target,9,70,n);continue;
          }
        }
