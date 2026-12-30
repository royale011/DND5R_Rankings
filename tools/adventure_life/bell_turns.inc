  // No substitution of the old role's equipment, attacks or contact authority.
  // Native party and spell inventories are shared with all earlier and later stages.
  let windowResult=null;
  const resolveBalcony=()=>{
    if(edition==='original')return {old:true};
    need(!windowResult&&together('demiplane2','secret')&&crowd&&fit()&&!encounter&&!active.size,'unexpected approach');
    const dx=row('death-knight');
    const place={Wizard:[-5,0],Bard:[0,5],Rogue:[5,0],Paladin:[0,-5],Neverember:[0,0]};
    const fallenAt=new Map();
    let reads=0,changed=0;
    const reachPoints=(from,to)=>{
       const ds=from.map((v,i)=>Math.abs(v-to[i])).sort((x,y)=>x-y);
       const extra=Math.floor(ds[0]/10)*5;reads++;changed+=Number(extra>0);
       return ds[1]+(ruler==='alternating'?extra:0);
    };
    const reach=(a,b)=>reachPoints(place[a],place[b]);
    const canTouch=(a,b)=>reach(a,b)<=5;
    const position=(a,b)=>{
        if(canTouch(a,b))return true;
        // Adjacent to the foe throughout. The Paladin has a free hand and
        // may walk to an open corner before touching an opposite ally.
        const saved=place[a];
        for(const x of [-5,5])for(const y of [-5,5]){
           if(Object.values(place).some(p=>p[0]===x&&p[1]===y))continue;
           place[a]=[x,y];
           const price=reachPoints(saved,place[a]);
           if(canTouch(a,b)&&canTouch(a,fighter)&&price<=pc(a).p.speed){
              log(a,'reach',saved,place[a],price);return true;
           }
        }
        place[a]=saved;return false;
    };
    const effect=windowResult={start:clock(),turns:[],rolls:[],spells:[],phase:[],obtained:false,regime:edition};
    const {turns,rolls,spells}=effect;effect.placement=structuredClone(place);
    const fighter='Neverember',subject='Bard';
    const living=()=>ids.filter(able);
    const tally=()=>ids.map(id=>{
       const a=pc(id);
       return [id,a.p.cls,a.hp,a.dead,a.stable,a.slots.slice(),a.channel??null,a.lay??null,!!a.di,a.hd,a.successes,a.failures];
    });
    const members=Object.fromEntries(party.actors.map(m=>[m.id,m]));
    const log=(who,act,...args)=>turns.push([clock()-effect.start,who,act,...args]);
    const extra=Object.fromEntries(ids.map(id=>[id,{ward:false,shield:false,damage:0,visibleHealing:0}]));
    let hp=dx.hp.average,lr=3,charges=3,counter=true,stunned=false,pendingOrb=true;
    let rd=0,current=null;
    const call=new Map();
    function roll(n,who,tag,enemy=''){
      const part=[rd,current,who,tag,enemy],name=JSON.stringify(part),k=call.get(name)??0;
      call.set(name,k+1);
      const value=balconyFace(seed,n,'balcony-v1',...part,k);
      rolls.push([n,...part,k,value]);return value;
    }
    const sum=(n,d,who,part,other='')=>Array.from({length:n},()=>roll(d,who,part,other)).reduce((a,b)=>a+b,0);
    const values=[...ids,fighter].map((id,i)=>{
       const dex=id===fighter?Math.floor((dx.dex-10)/2):pc(id).p.stat[1];
       const bonus=dex+(id===fighter?12:0);
       return [id,roll(20,id,'initiative')+bonus,i];
    }).sort((a,b)=>b[1]-a[1]||a[2]-b[2]);
    const order=effect.order=values.map(v=>v[0]);
    const relative=(from,to)=>(order.indexOf(to)-order.indexOf(from)+order.length)%order.length;
    effect.first=tally();effect.roster=ids.map(id=>[id,members[id].identity,members[id].selection]);
    const fighterAura=id=>pc(id).p.cls==='Paladin'?0:able('Paladin')?pc('Paladin').p.stat[5]:0;
    const save=(id,attr,dc,tag)=>{
       const face=roll(20,id,tag);
       return face+pc(id).p.save[attr]+fighterAura(id)>=dc;
    };
    function wake(id,amount,how){
       const a=pc(id);need(!a.dead&&amount>0,'target unavailable');
       const start=a.hp;if(!start)extra[id].prone=true;a.hp=Math.min(a.p.hp,a.hp+amount);a.stable=false;a.failures=a.successes=0;
       log(id,'restored',how,start,amount,a.hp);
       return a.hp-start;
    }
    function quote(id,spell,route,rank){
       if(!able(id)||hands(id)>=2)return null;
       const m=members[id];
       const before=m.io.snapshot();
       for(const g of m.sourceInventory)if(g.resource===spell&&g.families?.includes(route)){
         const req={actorId:id,adapterId:'watch-balcony',claim:{spell,route,rank,grantId:g.grantId}};
         const options=m.io.enumerate(req,before);
         const q=options.find(x=>x.cost.rank===rank&&x.cost.duration===6);
         if(q)return {g,before,q,req};
       }
       return null;
    }
    function castAt(id,spell,route,rank,target){
       need(current===id,'wrong turn');
       const offer=quote(id,spell,route,rank);if(!offer)return false;
       const {g,before,q,req}=offer;
       const m=members[id];
       need(m.io.commit(req,{...q,expectedVersion:before.version}),'expired grant');
       const after=m.io.snapshot();
       need(q.cost.spell===spell&&q.cost.route===route&&q.cost.rank===rank,'other spell');
       need(after.state.slots.every((v,i)=>v===before.state.slots[i]-Number(q.cost.slotRank===i+1)),'wrong slot');
       spells.push([clock()-effect.start,id,target,spell,route,rank,g.grantId,before.state.slots,after.state.slots,
          before.state.diLongRests,after.state.diLongRests]);
       log(id,'spell',spell,route,target);
       return true;
    }
    const wounded=()=>ids.filter(id=>!pc(id).dead&&pc(id).hp<pc(id).p.hp).sort((a,b)=>pc(a).hp/pc(a).p.hp-pc(b).hp/pc(b).p.hp||relative(current,a)-relative(current,b));
    function relief(id){
       const a=pc(id);
       if(a.p.cls!=='Cleric')return false;
       const patients=wounded();
       const lost=patients.filter(b=>pc(b).hp===0);
       const total=patients.reduce((n,k)=>n+pc(k).p.hp-pc(k).hp,0);
       const life=a.p.short==='Life';
       const personal=(rank,net)=>{if(life&&net>0){wake(id,rank+2,'Blessed Healer')}};
       if(life&&a.channel>0&&lost.length>1){
          // A worn amulet and a free hand. No charge or benefit from an off-site helper.
          let left=100;a.channel--;
          const pool=Object.fromEntries(lost.map(k=>[k,1]));left-=lost.length;
          for(const k of patients){
             const cap=Math.floor(pc(k).p.hp/2)-pc(k).hp-(pool[k]??0);
             if(cap<=0)continue;
             const n=Math.min(left,cap);pool[k]=(pool[k]??0)+n;left-=n;
          }
          for(const [k,n]of Object.entries(pool))if(n>0){
             extra[id].visibleHealing+=wake(k,n,'Preserve Life');
             need(pc(k).hp<=pc(k).p.hp/2,'half maximum');
          }
          log(id,'channel',a.channel,100-left);return true;
       }
       if((lost.length>1||total>=240)&&castAt(id,'Mass Heal','slot',9,patients)){
          let budget=700,other=0;
          for(const k of patients){
             if(!budget)break;
             const n=Math.min(budget,pc(k).p.hp-pc(k).hp);
             const actual=wake(k,n+(life?11:0),'Mass Heal');
             budget-=n;if(k!==id)other+=actual;
          }
          extra[id].visibleHealing+=other;personal(9,other);return true;
       }
       const patient=patients[0];
       if(patient&&pc(patient).hp*2<=pc(patient).p.hp&&castAt(id,'Heal','slot',6,patient)){
          const n=wake(patient,70+(life?8:0),'Heal');extra[id].visibleHealing+=n;
          personal(6,id===patient?0:n);return true;
       }
       if(lost.length){
          if(castAt(id,'Healing Word','slot',1,patient)){
             const n=wake(patient,(life?8:sum(2,4,id,'word'))+a.p.prime+(life?3:0),'Healing Word');
             personal(1,n);extra[id].visibleHealing+=n;
          }
       }
       return false;
    }
    function damage(id,amount,source){
       const a=pc(id);need(able(id),'struck an unavailable target');
       const old=a.hp;
       a.hit(amount,{die:n=>roll(n,id,'save-con')});
       if(!a.hp){extra[id].prone=true;if(a.dead)fallenAt.set(id,clock());}
       if(!a.hp&&extra[id].ward){extra[id].ward=false;a.hp=1;a.dead=false;}
       log(fighter,source,id,amount,old,a.hp,a.dead);
    }
    function injured(id,raw,why){
       const a=pc(id);
       if(able(id))return damage(id,raw,why);
       if(a.dead||!raw)return;
       a.stable=false;a.failures++;
       if(a.failures>=3||raw>=a.p.hp){a.dead=true;fallenAt.set(id,clock());}
       log(id,'wound',why,raw,a.failures,a.dead);
    }
    function mark(){
       const seen=living().map(id=>({id,value:extra[id].damage+extra[id].visibleHealing}));
       if(!seen.length)return null;
       const best=Math.max(...seen.map(x=>x.value));
       const choices=seen.filter(x=>x.value===best);
       return choices[roll(choices.length,fighter,'focus')-1].id;
    }
    function slash(){
       const id=mark();if(!id)return;
       const a=pc(id),s=extra[id];
       const face=roll(20,fighter,'blade',id),attack=face+11;
       const defense=()=>armor(id)+(s.shield?5:0);
       const hit=()=>face===20||face!==1&&attack>=defense();
       if(hit()&&face!==20&&a.react&&!s.shield&&a.prepared.has('Shield')&&hands(id)<2){
          const src=members[id].sourceInventory.find(g=>g.resource==='Shield'&&g.families?.includes('slot'));
          const bill=src&&a.can('Shield',1,{offTurn:true,adventureFamily:'slot'});
          if(bill){
             const was=a.slots.slice();need(a.pay('Shield',bill),'shield payment');
             s.shield=true;a.react=false;
             spells.push([clock()-effect.start,id,id,'Shield','slot',bill[1],src.grantId,was,a.slots.slice(),0,0]);
          }
       }
       if(!hit()){log(fighter,'miss',id,face);return;}
       const n=face===20?2:1;
       let amount=sum(2*n,6,fighter,'slash',id)+5+sum(3*n,8,fighter,'necro',id);
       if(a.p.cls==='Rogue'&&a.react){amount=Math.floor(amount/2);a.react=false;log(id,'dodge');}
       damage(id,amount,'blade');
    }
    function strike(id){
       const a=pc(id),pal=id==='Paladin',rogue=id==='Rogue';
       const ability=a.p.stat[pal?0:1], face=roll(20,id,'melee');
       const attack=face+ability+a.p.pb+(pal?Number(row('rod').bonusWeapon):0);
       if(face===1||face!==20&&attack<20){log(id,'miss',face);return;}
       if(counter&&face!==20&&attack<26){counter=false;log(fighter,'parry',id,attack);return;}
       const crit=face===20?2:1;
       let n=sum(crit,pal?6:rogue?6:4,id,'weapon')+ability+(pal?3:0);
       if(pal){
          need(held(id,'rod')&&attuned===id,'wrong rod');
          n+=sum(crit,8,id,'radiant-strikes');
          if(a.bonus&&a.prepared.has('Divine Smite')&&optionsNow.smite){
             const free=!a.used.has('newtown:paladin-smite');
             const rank=free?1:([3,2,1].find(z=>a.slots[z-1])??0);
             if(rank){
               const old=a.slots.slice();
               if(free)a.used.add('newtown:paladin-smite');
               else need(!a.slotTurn&&a.slots[rank-1]>0&&a.pay('Divine Smite',['slot',rank]),'failed smite');
               a.bonus=false;
               const harm=sum((2+rank)*crit,8,id,'smite');
               n+=harm;log(id,'smite',rank,free,old,a.slots.slice(),harm);
             }
          }
       }
       if(rogue&&living().some(k=>k!==id))n+=sum(10*crit,6,id,'sneak');
       hp=Math.max(0,hp-n);extra[id].damage+=n;
       log(id,'hit',face,n,hp);
    }
    // The caller knows the visible Bloodied condition and the observed turn order.
    // The policy cannot see the next attack, hidden HP, feedback from other openings or the score.
    function opportunity(id){
       const others=order.filter(k=>k!==fighter&&k!==id&&able(k)&&relative(id,k)<relative(id,fighter)).sort((a,b)=>relative(id,a)-relative(id,b));
       if(others.length<2||!fit())return null;
       const canPay=k=>pc(k).slots.slice(6).some(Boolean)||k===rodHolder&&held(k,'rod')&&rod>0&&k===attuned;
       for(const [j,k]of others.entries())for(const payer of others.slice(j+1))if(hands(k)<2&&canPay(payer))
          return {touch:k,payer};
       return null;
    }
    function hero(id){
       const a=pc(id);
       a.round();extra[id].shield=false;
       if(!a.hp&&!a.dead&&!a.stable){
          a.deathSave({die:n=>roll(n,id,'death')});
          log(id,'save',a.hp,a.dead,a.failures,a.successes);
       }
       if(a.dead)fallenAt.set(id,fallenAt.get(id)??clock());
       if(!able(id))return;
       if(extra[id].prone){extra[id].prone=false;log(id,'stand');}
       if(relief(id))return;
       if(id==='Paladin'){
          const patient=wounded().find(w=>pc(w).hp*2<=pc(w).p.hp);
          if(patient&&a.lay>0&&position(id,patient)){
             const paid=Math.min(a.lay,pc(patient).p.hp-pc(patient).hp,50);
             const old=a.lay;
             a.lay-=paid;a.bonus=false;extra[id].visibleHealing+=wake(patient,paid,"Lay on Hands");
             log(id,"lay",patient,old,a.lay);
          }
          for(let n=0;n<2&&hp>0;n++)strike(id);
          return;
       }
       if(id==='Rogue'||a.p.cls==='Ref'){strike(id);return;}
       const timing=hp*2<=dx.hp.average&&rd>1&&contactPlan==='release'?opportunity(id):null;
       if(timing){
          // Prefer a regular prepared Power Word over expensive duplication.
          // The Wizard reserves the only 9th slot for the declared Foresight
          // while no one is in immediate danger.
          const urgent=ids.some(k=>pc(k).hp*2<=pc(k).p.hp);
          const via=quote(id,'Power Word Stun','slot',8)?'slot':
            id===subject?'grand':urgent?'wish':null;
          if(via&&castAt(id,'Power Word Stun',via,8,fighter)){
            need(hp<=150,'unseen threshold');
            stunned=true;effect.window={...timing,id,via,rd,at:clock(),hp};
            log(id,'stun',timing,hp);return;
          }
       }
       if(id==='Wizard'){
          for(const rank of [5,4,3,2,1])if(castAt(id,'Magic Missile','slot',rank,fighter)){
            const amount=sum(rank+2,4,id,'darts')+rank+2;hp=Math.max(0,hp-amount);extra[id].damage+=amount;
            log(id,'darts',amount,hp);return;
          }
       }
       // Hand free to assist. Don't borrow the replaced combatant's weapon.
       log(id,'hold');
    }
    function enemy(){
       charges=3;counter=true;
       if(!pendingOrb)pendingOrb=roll(6,fighter,'recharge')>=5;
       if(rd===1||!pendingOrb||hp*2<=dx.hp.average||living().length<3){
          for(let k=0;k<3&&living().length;k++)slash();
       }else{
          // This area is usable only once the wights have been drawn clear.
          pendingOrb=false;const n=sum(10,6,fighter,'fire')+sum(10,6,fighter,'orb');
          // A point fifteen feet overhead covers all four intruders,
          // the caster and no square ten feet below the balcony.
          // Unlike the PCs the knight ignores the necrotic component only.
          const fire=rolls.filter(r=>r[1]===rd&&r[4]==='fire').reduce((v,r)=>v+r.at(-1),0);
          let passed=roll(20,fighter,'own-fire')+6>=18;
          if(!passed&&lr){lr--;passed=true;}
          const selfLoss=passed?Math.floor(fire/2):fire;
          hp=Math.max(0,hp-selfLoss);
          log(fighter,'orb',n,fire,selfLoss,hp,lr);
          for(const k of ids){
             const a=pc(k);if(a.dead)continue;
             const success=able(k)&&save(k,1,18,'orb-save');
             const evasive=k==='Rogue'&&able(k);
             const damage=success?(evasive?0:Math.floor(n/2)):(evasive?Math.floor(n/2):n);
             injured(k,damage,'orb');
          }
       }
    }
    // Five participants in close reach. The two reserved actions occur
    // on actual later turns and cannot jump the death knight's next turn.
    const first=clock();
    for(rd=1;rd<=20&&hp>0&&living().length&&!stunned;rd++){
       for(let j=0;j<order.length&&hp>0&&living().length&&!stunned;j++){
          current=order[j];
          advance(first+6*(rd-1)+j);
          if(current===fighter)enemy();
          else{
            hero(current);
            if(hp>0&&!stunned&&charges>0&&!pc(current).dead&&living().length){
               charges--;log(fighter,'legendary',charges);slash();
            }
          }
       }
    }
    // Continue until the fee can be paid by the actual survivors. Dead
    // PCs require an in-time reversal. Ordinary healing is never resurrection.
    if(!hp&&living().length&&!fit()){
      let pos=order.indexOf(current);
      for(let j=1;j<=order.length*10&&living().length&&!fit();j++){
        const prior=pos;
        pos=(pos+1)%order.length;
        advance(clock()+(prior===order.length-1?2:1));
        if(pos===0)rd++;
        current=order[pos];
        if(current===fighter||pc(current).dead)continue;
        const a=pc(current);a.round();
        if(a.hp===0){
          if(!a.stable)a.deathSave({die:n=>roll(n,current,'after-save')});
          if(a.dead)fallenAt.set(current,clock());
          log(current,'after-save',a.hp,a.dead,a.stable);
          if(!able(current))continue;
        }
        if(a.p.cls==='Cleric'){
          const dead=ids.find(k=>pc(k).dead&&clock()+6-(fallenAt.get(k)??-1e6)<=60);
          if(dead&&a.di&&position(current,dead)&&castAt(current,'Revivify','intervention',3,dead)){
             const body=pc(dead);body.dead=false;wake(dead,1,'Revivify');
             log(current,'revived',dead,clock()-fallenAt.get(dead));continue;
          }
          if(ids.some(k=>!pc(k).hp&&!pc(k).dead)&&relief(current))continue;
        }
        const target=ids.find(k=>!pc(k).hp&&!pc(k).dead);
        if(!target)continue;
        if(!position(current,target))continue;
        if(current==='Paladin'&&a.lay>0){
           const paid=Math.min(a.lay,25),was=a.lay;a.lay-=paid;
           wake(target,paid,'Lay on Hands');log(current,'lay',target,was,a.lay);continue;
        }
        if(!pc(target).stable){
           const save=roll(20,current,'first-aid',target)+a.p.mod.Medicine;
           if(save>=10){pc(target).stable=true;pc(target).failures=pc(target).successes=0;}
           log(current,'first-aid',target,save);
        }
      }
    }
    const usable=hp===0||stunned;
    effect.end=clock();effect.hp=hp;effect.lr=lr;effect.outcome=stunned?'stunned':hp?'unresolved':'destroyed';
    effect.grid={reads,changed};
    effect.last=tally();effect.obtained=usable&&fit();
    note('balcony-conclusion',{hp,access:effect.obtained,stunned});
    if(!effect.obtained)return {halt:true};
    if(stunned){
       const e=effect.window;
       const after=t=>first+6*(e.rd-1)+order.indexOf(e.id)+t+Math.floor((order.indexOf(e.id)+t)/order.length);
       e.contactAt=after(relative(e.id,e.touch));e.payAt=after(relative(e.id,e.payer));e.deadline=after(relative(e.id,fighter));
       need(e.at<e.contactAt&&e.contactAt<e.payAt&&e.payAt<e.deadline,'no window');
    }
    return {touch:effect.window?.touch,payer:effect.window?.payer,contactAt:effect.window?.contactAt,payAt:effect.window?.payAt};
  };
