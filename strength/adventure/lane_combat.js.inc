    const atReveal=new Set(line.filter(id=>shaftState.below[id].ready));
    const lamp=()=>shaftState.kind==='torch'?summit:pc[ids.indexOf(line[0])];
    const lit=p=>lightUntil()>frame.now&&range(p,lamp())<=40;
    const adjacent=(a,b)=>closeEnough(a,b)&&(
      a[0]===b[0]||a[1]===b[1]||[[a[0],b[1]],[b[0],a[1]]].every(c=>area.some(x=>!distCell(c,x))));
    const diagonal=(a,b)=>Number(a[0]!==b[0]&&a[1]!==b[1]);
    const units=(except=-1)=>[...activeEnemies().map(t=>t.xy),
      ...ids.flatMap((id,i)=>i!==except&&arrived.has(id)&&!day.party[i].dead?[pc[i]]:[])];
    const touches=(p,seen)=>seen.filter(r=>adjacent(r.xy,p)).length;
    const crossing=(from,to,enemy,ready,visible=true,disengaged=false)=>threatens({
      start:range(from,enemy),end:range(to,enemy),reach:5,visible:visible&&adjacent(from,enemy),ready,disengaged
    });
    function exposures(path,seen){
      return seen.filter(t=>path.slice(1).some((p,j)=>crossing(path[j],p,t.xy,t.reaction)));
    }
    function summary(taken,seen){
      if(seen.some(t=>!distCell(t.xy,summit)))return {count:0,cost:15,safe:0};
      const open=p=>!taken.some(v=>!distCell(v,p));
      const next=area.filter(p=>adjacent(p,summit)&&open(p));
      const safe=next.filter(p=>!exposures([summit,p],seen).length&&!touches(p,seen));
      return {count:next.length,cost:next.some(p=>!distCell(p,summit))?0:next.length?5:15,safe:safe.length};
    }
    function rankEntry(plans,id,rd){
      const seen=activeEnemies().filter(r=>lit(r.xy));
      const ranked=plans.map(m=>({...m,risks:exposures(m.path,seen).length,
          contact:touches(m.path.at(-1),seen)}));
      const choose=chooseCell(ranked,v=>[v.used,deal.arrival==='watch'?v.risks:0,
          deal.arrival==='blind'?0:v.contact],v=>v.path.at(-1).join(','),deal.seed,id,rd,'shaft-exit');
      if(!choose)return null;
      return {...choose.plan,selection:choose.choice};
    }
    // An enemy reaction is not its main action. The same reaction cannot
    // recur until that enemy's own turn starts, including across rounds.
    function answerGuard(r,i,from,to,why){
      const a=day.party[i],id=ids[i],wolf=r.name==='Wolf',chief=r.id==='Klarg';
      need(r.reaction&&able(a)&&r.e.hp>0,'unavailable strike');
      r.reaction=false;
      const tag='lane/'+r.id+'/'+id+'/'+why;
      const adv=prone.has(id)||wolf&&activeEnemies().some(v=>v!==r&&adjacent(v.xy,from)&&!(v.id==='Klarg'&&roomState.bound));
      const dis=chief&&roomState.bound;
      const roll=shot(r.id,id,range(r.xy,from),4,a.p.ac+(i===0&&shieldOn?5:0),adv,dis,tag);
      const initial=roll.hit;
      if(i===0&&a.p.cls==='Wizard'&&a.react&&roll.hit&&!roll.critical&&!shieldOn&&deal.guard!=='off'){
        const price=protect(a,id,'Shield');
        if(price){
          shieldOn=true;roll.ac+=5;
          const value=adv===dis?roll.faces[0]:adv?Math.max(...roll.faces):Math.min(...roll.faces);
          roll.hit=value+4>=roll.ac;
          witness('Shield',{id,rank:price[1],ac:roll.ac,target:r.id,selfTurn:true});
        }
      }
      const factor=roll.critical?2:1;
      const extra=chief&&flag&&frame.boundary.round===1&&10+a.p.mod.Perception<14;
      const amount=roll.hit?2+sum(tag+'-damage',factor*(wolf||chief?2:1),wolf?4:chief?8:6,r.id)+
        (extra?sum(tag+'-extra',factor*2,6,r.id):0):0;
      const cold=roll.hit&&i===2&&frostUntil>frame.now&&a.temp>0;
      const incurred=harm(i,amount,roll.critical);
      if(cold){
        const hpBefore=r.e.hp;r.e.hp=Math.max(0,r.e.hp-5);
        witness('cold-retaliation',{id,target:r.id,hpBefore,hpAfter:r.e.hp});
      }
      if(i===2&&a.temp<=0)frostUntil=0;
      const die=wolf&&roll.hit&&able(a)?draws(tag+'-bite',20,r.id,id):null;
      if(die!==null&&die+a.p.save[0]<11)prone.add(id);
      witness('opportunity',{...roll,...incurred,why,from,to,by:r.xy,initial,adv,dis,die,
         prone:prone.has(id),weapon:wolf?'Bite':chief?'Morningstar':'Scimitar',channel:'reaction',sourceRef:ref('oa')});
    }
    function answerParty(r,from,to){
      const targets=standing().filter(t=>crossing(from,to,t.xy,day.party[t.i].react,lit(from)));
      targets.sort((a,b)=>a.id.localeCompare(b.id));
      for(const t of targets){
        if(r.e.hp<=0)break;
        const a=day.party[t.i],id=t.id;
        if(a.p.cls==='Wizard'&&a.prepared.has('Shield')&&a.slots.some(Boolean)){
          witness('hold-reaction',{id,target:r.id,from,to});continue;
        }
        const blade=t.i===3&&rogueWeapon==='Rapier'&&held('Rapier')===id;
        const dagger=a.p.cls==='Ref'&&held('ref-dagger')===id&&typeof subWeapon!=='undefined'&&subWeapon==='ref-dagger';
        if(!blade&&!dagger&&a.p.stat[0]<0)continue;
        const tag='parting/'+id+'/'+r.id;
        const roll=shot(id,r.id,range(t.xy,from),a.p.pb+a.p.stat[blade||dagger?1:0],r.e.m.ac,false,prone.has(id),tag);
        const sneak=blade&&!prone.has(id)&&standing().some(w=>w.id!==id&&adjacent(w.xy,from));
        const n=roll.critical?2:1;
        const amount=roll.hit?Math.max(0,blade||dagger?sum(tag,n,blade?8:4,id)+a.p.stat[1]+
            (sneak?sum(tag+'-sneak',n,6,id):0):1+a.p.stat[0]):0;
        a.react=false;
        witness('counter-passage',{...roll,...damage(r,amount),from,to,by:t.xy,sneak,
          weapon:blade?'Rapier':dagger?'Dagger':'Unarmed Strike',channel:'reaction',sourceRef:ref('oa')});
      }
    }
    function dangerStep(i,from,to,withdraw,why){
      const id=ids[i],a=day.party[i];
      const eligible=activeEnemies().filter(r=>crossing(from,to,r.xy,r.reaction,lit(from)));
      if(!eligible.length)return true;
      witness('parting-window',{id,from,to,why,withdraw,eligible:eligible.map(t=>t.id)});
      if(withdraw)return true;
      const rest=eligible.slice();
      while(rest.length&&able(a)&&!prone.has(id)){
        const r=peer(id,frame.boundary.round,'opportunity-'+why+'-'+rest.length,rest,t=>t.id);
        rest.splice(rest.indexOf(r),1);
        answerGuard(r,i,from,to,why);
      }
      return able(a)&&!prone.has(id);
    }
    function leave(i,channel,why){
      if(channel!=='bonus'&&channel!=='main')return false;
      const a=day.party[i];
      need(channel==='main'||(i===3&&day.lv>=2&&a.bonus),'invalid withdrawal');
      own(i,ids[i],'Disengage',ref(channel==='bonus'?'Cunning Action':'Disengage'),
        ()=>({id:ids[i],channel,why,round:frame.boundary.round}),channel);
      if(channel==='bonus')a.bonus=false;
      return true;
    }
    function clearMouth(i,rd,ledger){
      const id=ids[i],a=day.party[i],from=pc[i];
      const next=line.find(t=>!arrived.has(t));
      if(deal.lane==='wait'||!next||!atReveal.has(next)||!activeEnemies().length||
        !able(a)||prone.has(id)||!adjacent(from,summit)||ledger.left<5)return;
      const heldCells=units(i),seen=activeEnemies().filter(t=>lit(t.xy));
      const before=summary([...heldCells,from],seen),contact=touches(from,seen);
      const options=[];
      for(const to of area){
        if(!distCell(from,to)||!distCell(summit,to)||!adjacent(from,to)||isPit(to)||
           heldCells.some(t=>!distCell(t,to)))continue;
        // Do not carry the only light out of reach of a currently seen combatant.
        if(shaftState.kind!=='torch'&&id===line[0]&&heldCells.some(p=>range(p,to)>40))continue;
        const fees=ledger.withdrawn?0:exposures([from,to],seen).length;
        const after=summary([...heldCells,to],seen);
        options.push({to,legal:true,feet:measure(deal.grid,from,to,ledger.phase),risks:fees,
             near:touches(to,seen),after});
      }
      const selection=lanePlan({before,options,left:ledger.left,contact,cunning:i===3&&day.lv>=2,
         bonus:a.bonus,main:!ledger.main,policy:deal.lane,seed:deal.seed,id,round:rd});
      if(!selection)return;
      const {plan,choice}=selection;
      ledger.withdrawn=leave(i,plan.pay,'yield')||ledger.withdrawn;
      if(plan.pay==='main')ledger.main=true;
      const move=dangerStep(i,from,plan.to,ledger.withdrawn,'yield');
      if(move)pc[i]=plan.to;
      witness('yield-space',{id,next,from,before,contact,plan,choice,move,ledger:{...ledger},at:pc[i]});
    }
