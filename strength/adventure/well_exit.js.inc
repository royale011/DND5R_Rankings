    function followThrough(i,rise,spent,stage,prior,rd){
      const id=ids[i],p=day.party[i].p,b=rung(id),a=day.party[i];
      // This continuation can only run AFTER a witnessed, paid strike.
      if(!b.exposed||!frame.used.has('main')||guardAtLip()||b.depth!==5||
         !able(a)||prone.has(id)||!lit(summit))return;
      const price=10;
      const available=p.speed-rise-spent;
      const extra=price>available;
      const clear=units(i).every(t=>distCell(t,summit)!==0);
      const possible=!extra||(i===3&&day.lv>=2&&a.bonus&&!frame.used.has('bonus')&&available+p.speed>=price);
      const step=well.advance&&clear&&possible;
      witness('lip-opening',{id,available,price,extra,clear,possible,step,spent,rise});
      if(!step)return;
      if(extra){
        own(i,id,'Dash',ref('Cunning Action'),()=>({id,feet:spent+price,bonus:true}), 'bonus');
        a.bonus=false;
      }
      // No movement through an occupied floor square, and no lateral attack
      // through rock. Subsequent movement is a normal paid surface step.
      arrived.add(id);b.depth=0;b.exposed=false;pc[i]=summit;
      const total=spent+price,ledger={...budget({speed:p.speed,climb:total,stand:rise,dash:extra}),
        phase:0,withdrawn:false,main:true};
      witness('at-lip',{id,planned:total,pay:'move',position:summit,path:[summit],risks:0,
        afterStrike:true});
      witness('emerge',{id,stage,position:summit,path:[summit],feet:total,planned:total,speed:p.speed,
        prior,dashed:false,debt:total,rise,afterStrike:true});
      clearMouth(i,rd,ledger);
    }
