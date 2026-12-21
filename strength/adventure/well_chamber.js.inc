    // Only a recorded, present climber can interact with the lip.
    const well=deal.well;
    const atFoot=new Set(),displaced=new Set(),armed=new Set();
    const indexOf=id=>ids.indexOf(id);
    const sheet=id=>day.party[indexOf(id)];
    const rung=id=>shaftState.below[id];
    const onFloor=id=>arrived.has(id)||atFoot.has(id);
    const ahead=()=>line.find(id=>!onFloor(id));
    const here=()=>line.map(id=>({id,depth:rung(id).depth,ready:rung(id).ready,
      above:arrived.has(id),foot:atFoot.has(id),awake:able(sheet(id))}));
    const guardAtLip=()=>activeEnemies().find(e=>!distCell(e.xy,summit));
    const seesLip=id=>!!id&&able(sheet(id))&&well.mode!=='closed'&&lastRung({
      ...rung(id),lit:lit(summit),above:onFloor(id),foe:!!guardAtLip()});
    const exposed=()=>seesLip(ahead())?ahead():null;
    const alarm=new Set();
    function reportFall(id,depth){
      if(!lit(summit))return;
      // A falling adventurer passes the climbers, not the whole upper room.
      for(const h of below(here(),depth)){
        if(h.awake&&h.id!==id&&!displaced.has(h.id))alarm.add(h.id);
      }
      witness('fall-seen',{id,observers:[...alarm]});
    }
    function response(id){
      if(!well.aid||!alarm.has(id)||!atFoot.size||!rung(id).ready||rung(id).exposed)return false;
      if([...atFoot].some(j=>able(sheet(j)))||!survivorBelow())return false;
      const candidates=below(here(),0);
      if(candidates.at(-1)?.id!==id)return false;
      const i=indexOf(id),a=sheet(id),b=rung(id);
      const feet=2*span(b.depth),speed=a.p.speed;
      if(feet>speed||prone.has(id)||b.due!==null||b.helped)return false;
      b.helped=true;
      const die=face(deal.seed,20,'aid-shaft',id),bonus=a.p.mod.Athletics;
      const roll=die+bonus;
      witness('base-choice',{id,depth:b.depth,die,bonus,feet,speed,sourceRef:ref('H3')});
      // A struggle costs ten minutes, not a fresh check on the next turn.
      if(roll>=6&&roll<10){
        b.due=frame.now+600;b.returning=true;
        witness('slow-rescue',{id,due:b.due});
        return true;
      }
      if(roll<=5){
        down(id,'missed-descent');return true;
      }
      b.ready=false;b.depth=30;b.landing=false;b.lands=frame.now;
      atFoot.add(id);roomState.base=[...atFoot];
      witness('reached-base',{id,feet,speed});
      waitBelow(id);return true;
    }
    function survivorBelow(){
      // The observer only has to know someone fell and is not moving.
      return [...atFoot].some(j=>!able(sheet(j)));
    }
    function withdrawLip(id,rise,spent){
      const i=indexOf(id),a=sheet(id),b=rung(id),free=a.p.speed-rise-spent;
      // Reverse just the last five feet onto the known and vacant handhold.
      if(free<10||here().some(t=>t.ready&&!t.foot&&!t.above&&t.depth===10))return false;
      own(i,id,'Disengage',ref('Disengage'),()=>{
        b.exposed=false;b.depth=10;b.waiting=true;
        return {id,well:true,retreat:true,from:5,to:10,price:10,free};
      });
      return true;
    }
    function down(id,why){
      const b=rung(id);
      need(!onFloor(id)&&!displaced.has(id)&&b.depth<30,'unverified lost grip');
      const depth=b.depth;
      displaced.add(id);
      const people=here(),p=people.find(t=>t.id===id),caster=people.find(t=>t.id==='wizard');
      const a=sheet(id);
      const seen=canSeeFall(caster,p,people,lit(summit),well.sight);
      const spell=seen&&well.feather&&deal.fall&&day.party[0].p.cls==='Wizard'&&
        held('wizard-pouch')==='wizard'&&span(depth)>=10&&wardFall();
      const bill=landing(deal.seed,id,depth,!!spell,why==='missed-descent');
      witness('lost-grip',{id,why,depth,seen,slow:!!spell,sourceRef:ref('well-fall'),
        others:people.map(t=>[t.id,t.depth,t.ready,t.above,t.foot,t.awake])});
      // Intermediate contact is an explicit stress test, not another
      // landing. Charge each falling body its own vertical drop once.
      if(!a.hp||why==='missed-descent')reportFall(id,depth);
      if(!spell&&well.bump==='column'){
        for(const t of below(people,depth)){
          if(displaced.has(t.id))continue;
          const u=sheet(t.id);
          const ev=avoid(deal.seed,id,t.id,t.depth,u.p.save[1],!able(u),'passing');
          witness('crossing-climber',{...ev,sourceRef:ref('well-collision')});
          if(ev.hit){
            prone.add(t.id);
            down(t.id,'collision');
            break;
          }
        }
      }
      // Corpses are not additional living targets. The nearest still
      // occupied landing is the one physically under the falling body.
      const other=[...atFoot].reverse().find(t=>!sheet(t).dead&&rung(t).landing&&rung(t).lands<=frame.now);
      let contact=null;
      if(other&&well.bump!=='clear'&&!spell){
        contact=avoid(deal.seed,id,other,30,sheet(other).p.save[1],!able(sheet(other)),'landing');
        if(contact.hit)prone.add(other);
      }
      const amount=split(bill.amount,!!contact?.hit);
      const strike=(k,n)=>{
        const i=indexOf(k),t=sheet(k),before=health(t);
        if(!t.dead&&n>0){
          roomState.gripping=[k];roomState.drawn=[...armed];
          harm(i,n,false);
          delete roomState.gripping;delete roomState.drawn;
        }
        return {id:k,amount:n,before,after:health(t)};
      };
      const victim=contact?.hit?strike(other,amount.other):null;
      const ownLoss=strike(id,amount.own);
      if(a.hp===0&&ownLoss.before.hp>0)reportFall(id,depth);
      if(amount.own||!a.hp)prone.add(id);
      b.depth=30;b.ready=false;b.exposed=false;b.landing=true;b.due=null;
      atFoot.add(id);
      roomState.base=[...atFoot];
      witness('shaft-impact',{id,depth,...bill,slow:!!spell,contact,victim,ownLoss,
        landingAt:frame.now+(spell?Math.ceil(bill.height/10):0),
        sourceRef:ref(contact?'well-collision':'well-fall')});
      b.lands=frame.now+(spell?Math.ceil(bill.height/10):0);
    }
    function lipGuard(e){
      const id=exposed();
      if(!id||!upperThreat(rung(id),e.xy,summit))return null;
      return {id,i:indexOf(id),below:true,xy:summit};
    }
    function checkGrip(t,r,save){
      const id=t.id,a=sheet(id),b=rung(id);
      witness('lip-defense',{id,guard:r.id,depth:b.depth,hp:a.hp,save,prone:prone.has(id),ac:a.p.ac});
      if(!grips({hp:a.hp,prone:prone.has(id),supported:well.brace,secured:false})){
        down(id,!a.hp?'unconscious':'prone');
      }
    }
    function reachGuard(i,rise,spent){
      const id=ids[i],a=day.party[i],p=a.p,b=rung(id);
      if(well.mode==='closed'||!b.ready||b.depth!==5||!guardAtLip())return;
      b.exposed=true;
      const target=guardAtLip(),enemy=target.id,rd=frame.boundary.round;
      const hand=freeHand(!!data.qualified[picks[day.lv][i]].shield,well.mode==='fight');
      witness('lip-contact',{id,enemy,depth:b.depth,rise,spent,left:p.speed-rise-spent,
        hand,visible:seesLip(id),mode:well.mode,guard:target.e.hp,slots:a.slots.slice()});
      if(!seesLip(id))return;
      const bound=target.id==='Klarg'&&roomState.bound,cover=well.cover;
      const tag='well/'+id+'/'+enemy;
      const end=(label,detail)=>{
        const after=target.e.hp;
        return {id,enemy,depth:b.depth,well:true,label,cover,rd,after,...detail};
      };
      const attack=(label,bonus,die,mod,melee,sneak=false)=>{
        const roll=shot(id,enemy,5,bonus,target.e.m.ac+cover,bound,!melee,tag+'/'+label);
        const n=roll.critical?2:1;
        const extra=sneak&&roll.hit?sum(tag+'/sneak',n,6,id):0;
        const total=roll.hit?Math.max(0,(die?sum(tag+'/damage',n,die,id):0)+mod+extra):0;
        if(label==='Ray of Frost'&&roll.hit)target.speedUntil=i;
        return end(label,{...roll,sneak,extra,...damage(target,total)});
      };
      if(!hand){
        if(withdrawLip(id,rise,spent))return;
        own(i,id,'Dodge',ref('well-dodge'),()=>{b.dodge=true;return end('Dodge',{});});
        return;
      }
      if(i===3&&held('Rapier')===id){
        rogueWeapon='Rapier';armed.add(id);
        const help=standing().some(h=>adjacent(h.xy,target.xy));
        own(i,id,'Rapier',ref('Rapier'),()=>attack('Rapier',p.stat[1]+p.pb,8,p.stat[1],true,bound||help));
        return;
      }
      if(i===0&&p.cls==='Ref'&&held('ref-dagger')===id){
        armRef();armed.add(id);
        own(i,id,'Ref Dagger',ref('Dagger'),()=>attack('Ref Dagger',p.stat[1]+p.pb,4,p.stat[1],true));
        return;
      }
      if(i===0&&p.cls==='Wizard'){
        const rank=cast(i,'Magic Missile',1);
        if(rank){
          own(i,id,'Magic Missile',ref('Magic Missile'),()=>{
            const darts=Array.from({length:rank+2},(_,j)=>draws(tag+'/dart',4,id,j)+1);
            return end('Magic Missile',{rank,darts,...damage(target,darts.reduce((x,y)=>x+y,0))});
          });return;
        }
      }
      if(i===2&&a.bonus&&!a.temp&&held('warlock-pouch')===id){
        const price=a.can('Armor of Agathys',1,{adventureFamily:'slot',material:true});
        if(price&&a.pay('Armor of Agathys',price)){
          need(price[1]===1,'pact slot');a.bonus=false;a.temp=5;frostUntil=frame.now+3600;
          witness('Armor of Agathys',{id,rank:1,until:frostUntil,well:true});
        }
      }
      const name=p.cls==='Wizard'?'Ray of Frost':i===2?'Eldritch Blast':null;
      if(name&&cast(i,name,0)!==null){
        own(i,id,name,ref(name),()=>attack(name,p.prime+p.pb,i===2?10:8,0,false));return;
      }
      own(i,id,'Unarmed Strike',ref('unarmed'),()=>attack('Unarmed Strike',p.stat[0]+p.pb,0,1+p.stat[0],true));
    }
    function waitBelow(id){
      const b=rung(id),i=indexOf(id),a=sheet(id);
      if(b.lands>frame.now)return;
      if(b.landing&&able(a)){
        const rise=prone.has(id)?Math.floor(a.p.speed/2):0;
        if(a.p.speed>=rise+5){
          prone.delete(id);b.landing=false;
          witness('clear-base',{id,rise,feet:5,speed:a.p.speed});
        }
      }
      const patient=[...atFoot].find(t=>!sheet(t).hp&&!sheet(t).dead&&!sheet(t).stable&&rung(t).lands<=frame.now);
      if(!patient)return;
      if(i===1){
        const rank=cast(i,'Cure Wounds',1);
        if(rank){
          own(i,id,'Cure Wounds',ref('Cure Wounds'),()=>{
            const amount=sum('foot-cure',rank*2,8,id)+a.p.prime;
            const restored=heal(patient,amount,frame.now);
            return {id,patient,amount,restored,rank,baseAid:true,well:true};
          });return;
        }
      }
      const kit=i===3&&stock.kit>0&&held("Healer's Kit")===id;
      const test=kit?null:draws('foot-medicine',20,id,patient);
      own(i,id,kit?"Healer's Kit":'Help',ref(kit?"Healer's Kit":'Help'),()=>{
        const bonus=a.p.mod.Medicine;need(Number.isInteger(bonus),'unbound first aid');
        const ok=kit||test+bonus>=10;
        if(kit)stock.kit--;
        if(ok){const s=sheet(patient);s.stable=true;s.successes=0;s.failures=0;}
        return {id,patient,test,bonus,kit,ok,well:true,baseAid:true};
      });
    }
