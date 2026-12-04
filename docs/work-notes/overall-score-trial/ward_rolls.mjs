// Compare paid policies on common hazard paths. Screening and confirmation use disjoint streams.
import fs from "node:fs";
const {moves,profiles,seed,screen,confirm}=JSON.parse(fs.readFileSync(0,"utf8"));
const NONE={kind:"none",name:"守位",action:"passive",resource:"",targets:0,reach:0};
const HP=[15,28,42,55], DICE=[1,1,2,2], FACES=[4,6,6,8], FLAT=[1,3,3,4];
const positions=[[5,5,10,10],[5,20,40,55]];
const lateKinds=new Set(["heal","prayer","pool","healinglight","dreamheal","preserve"]);
const metrics=22;
const charges={slot:1,intervention:2,arcanum:4,clockcap:8};

function random(sample,round,who,stream,salt) {
  let h=(seed^salt^Math.imul(sample+1,0x9e3779b1)^Math.imul(round+2,0x85ebca6b)^Math.imul(who+2,0xc2b2ae35)^Math.imul(stream+1,0x27d4eb2d))>>>0;
  h=Math.imul(h^(h>>>16),0x7feb352d); h=Math.imul(h^(h>>>15),0x846ca68b);
  return ((h^(h>>>16))>>>0)/4294967296;
}
function roll(n,sides,sample,round,who,stream,salt) {
  let sum=0;
  for(let i=0;i<n;i++)sum+=1+Math.floor(sides*random(sample,round,who,stream+i,salt));
  return sum;
}
const paths=new Map();
function hazard(t,scene,samples,salt) {
  const key=[t,scene,samples,salt].join("/");
  if(paths.has(key))return paths.get(key);
  const shots=new Uint8Array(samples*5*4),points=new Uint8Array(shots.length);
  const arrow=scene<4,focus=scene%2===1,spread=((scene>>1)%2)!==0,focusTarget=spread?3:0;
  for(let s=0;s<samples;s++)for(let r=0;r<5;r++)for(let j=0;j<4;j++){
    const idx=(s*5+r)*4+j;
    if(focus&&j!==focusTarget)continue;
    const hit=arrow?roll(1,20,s,r,j,1,salt):20;
    shots[idx]=hit;
    const source=arrow?j:0; // One radiant damage roll for the entire wave.
    const base=roll(DICE[t],FACES[t],s,r,source,4,salt)+FLAT[t];
    const crit=arrow&&hit===20?roll(DICE[t],FACES[t],s,r,j,8,salt):0;
    points[idx]=focus?Math.floor(1.5*(base+crit)):base+crit;
  }
  const result={shots,points,arrow,focusTarget:focus?focusTarget:-1,dist:positions[(scene>>1)%2]};paths.set(key,result);return result;
}

// Distinguish an uninterrupted winch from a station that can resume after real healing.
const physical=new Map();
function run(t,scene,ready,locked,conSave,first,second,samples,salt) {
  const id=[t,scene,+ready,+locked,conSave,first,second,samples,salt].join("/");
  if(physical.has(id))return physical.get(id);
  const effects=[moves[first]??NONE,moves[second]??NONE],h=hazard(t,scene,samples,salt);
  const result=new Float64Array(metrics);
  const hp=new Int16Array(4),maximum=new Int16Array(4),temp=new Int16Array(4),ward=new Uint8Array(4);
  const tempSource=new Int8Array(4);
  const atoned=new Int8Array(4),prayerPatient=new Int8Array(2);
  const hasBarrier=effects.some(m=>m.kind==="atonedshield");
  const failures=new Uint8Array(4),successes=new Uint8Array(4);
  const active=new Uint8Array(2),uses=new Int16Array(2),pool=new Int16Array(2),start=new Int8Array(2),covered=new Uint8Array(2),travel=new Uint8Array(2);
  const targetOrder=[0,1,2,3];
  for(let s=0;s<samples;s++){
    hp.fill(HP[t]);maximum.fill(HP[t]);temp.fill(0);tempSource.fill(-1);ward.fill(0);failures.fill(0);successes.fill(0);
    if(hasBarrier)atoned.fill(-8);prayerPatient.fill(-1);
    active.fill(0);start.fill(-8);covered.fill(0);travel.fill(0);let free=5,intercept=0,unbroken=true;
    let operatorHP=effects.find(m=>["wardbond","redirect","bondguard"].includes(m.kind))?.flat??10000,operatorTemp=0,spent=0,outside=true,rageEnd=-10;
    for(let e=0;e<2;e++){const m=effects[e];uses[e]=m.uses??0;pool[e]=m.flat??0;}
    for(let r=ready?-1:0;r<5;r++){
      let main=false,bonus=false,react=false,slotCast=false;
      if((operatorHP<=0||(locked&&!outside))&&r>=0){main=true;free--;}
      targetOrder.sort((a,b)=>hp[a]-hp[b]||Number(b===h.focusTarget)-Number(a===h.focusTarget)||a-b);
      function spend(action){
        if(action==="main"){if(main||(locked&&r>=0))return false;main=true;if(r>=0)free--;}
        if(action==="bonus"){if(bonus)return false;bonus=true;}
        if(action==="reaction"){if(react)return false;react=true;}
        return true;
      }
      function value(m,i,j,shared=false) {
        return m.flat+roll(m.dice,m.sides,s,r,shared?0:j,20+64*i,salt);
      }
      function grant(j,amount,source){
        if(amount>temp[j]||(amount===temp[j]&&effects[source].kind!=="tree")){
          temp[j]=amount;tempSource[j]=source;
        }
      }
      function targets(m,n=m.targets,needs=false){
        const out=[];
        for(const j of targetOrder)if(failures[j]<3&&(hp[j]>0||needs||m.kind==="aid")&&(r<0||h.dist[j]<=m.reach)&&(!needs||hp[j]<maximum[j])){
          out.push(j);if(out.length>=n)break;
        }
        return out;
      }
      function wound(amount,who,stream){
        if(!amount)return;
        const absorbed=Math.min(operatorTemp,amount);operatorTemp-=absorbed;operatorHP-=amount-absorbed;
        const concentrating=effects.some((m,e)=>m.concentration&&active[e]===1);
        if(operatorHP<=0){
          outside=false;
          for(let e=0;e<2;e++)if(effects[e].concentration||effects[e].kind==="twilight")active[e]=2;
          return;
        }
        if(!concentrating&&!(locked&&outside))return;
        let raw=roll(1,20,s,r,who,stream,salt),modifier=conSave;
        for(let e=0;e<2;e++)if(active[e]===1){
          const m=effects[e];if(m.kind==="focusbonus")modifier+=m.flat;
          if(m.kind==="focusfloor")raw=Math.max(raw,m.flat);
        }
        const dc=Math.min(30,Math.max(10,Math.floor(amount/2)));
        if(raw+modifier<dc)for(let e=0;e<2;e++){
          const m=effects[e];if(active[e]!==1||uses[e]===0)continue;
          if(m.kind==="focusonce"&&!react&&raw+modifier+m.flat>=dc){uses[e]--;react=true;raw+=m.flat;break;}
          if(m.kind==="focusreroll"){uses[e]--;raw=roll(1,20,s,r,who,stream+1,salt)+m.flat;break;}
        }
        if(raw+modifier<dc){
          outside=false;
          for(let e=0;e<2;e++)if(effects[e].concentration&&active[e]===1)active[e]=2;
        }
      }
      for(let e=0;e<2;e++){
        const m=effects[e],k=m.kind;
        if(k==="none"||active[e]===2||operatorHP<=0)continue;
        // The ward is a bonus action after a real spell heal. Try it after
        // both candidate actions so action-list ordering cannot erase the combo.
        if(k==="atonedshield")continue;
        if(active[e]===0&&m.name.includes("／")&&effects.some((a,i)=>a.resource==="rage"&&active[i]===1))continue;
        if(lateKinds.has(k)){
          if(r<1||uses[e]<=0)continue;
          const js=targets(m,m.targets,true);if(!js.length)continue;
          // Use the limited heal on observed injury before the next pulse, never after seeing that pulse.
          if(k==="heal" && r<3 && !js.some(j=>hp[j]<=maximum[j]/2))continue;
          if(k==="preserve"&&!js.some(j=>hp[j]<Math.floor(maximum[j]/2)))continue;
          if((m.resource==="slot"&&slotCast)||!spend(m.action))continue;
          slotCast||=m.resource==="slot";spent|=charges[m.resource]??0;uses[e]--;
          const beacon=effects.some((b,i)=>b.kind==="beacon"&&active[i]===1);
          for(const j of js){
            let heal;
            if(k==="pool"||k==="preserve"){
              const cap=k==="preserve"?Math.floor(maximum[j]/2):maximum[j];
              heal=Math.min(pool[e],Math.max(0,cap-hp[j]));pool[e]-=heal;
            }else if(k==="healinglight"||k==="dreamheal"){
              const n=Math.min(m.dice,pool[e]);pool[e]-=n;
              heal=beacon?n*m.sides:roll(n,m.sides,s,r,j,20+64*e,salt);
              if(k==="dreamheal")grant(j,n,e);
            }else {
              heal=beacon?m.flat+m.dice*m.sides:value(m,e,j,m.targets>1);
              if(k==="prayer")heal+=beacon?8:roll(1,8,s,r,j,170,salt);
            }
            if(m.healAura&&h.dist[j]<=m.healAura&&2*hp[j]<=maximum[j])
              heal+=roll(1,6,s,r,j,179+e,salt);
            const gain=Math.min(maximum[j]-hp[j],heal);
            hp[j]+=gain;
            if(hasBarrier&&gain>0&&m.name.includes("／")&&["heal","prayer"].includes(k))atoned[j]=r+1;
            if(k==="pool"||m.name.includes("／"))for(let g=0;g<2;g++)
              if(effects[g].kind==="beaconlight"&&active[g]===1&&!(covered[g]&(1<<j)))
                for(let ally=0;ally<4;ally++)if(covered[g]&(1<<ally)&&failures[ally]<3)
                  hp[ally]=Math.min(maximum[ally],hp[ally]+Math.floor(gain/2));
          }
          continue;
        }
        if(active[e]===0){
          if(m.concentration&&locked)continue;
          if((k==="armor"||m.action==="rest")&&!ready&&m.action!=="passive")continue;
          if((m.resource==="slot"&&slotCast)||!spend(m.action))continue;
          slotCast||=m.resource==="slot";spent|=charges[m.resource]??0;active[e]=1;start[e]=r;
          if(m.resource==="rage")rageEnd=r+1;
          let js=targets(m);
          for(const j of js)covered[e]|=1<<j;
          if(k==="mending"&&js.length)prayerPatient[e]=js[0];
          if(k==="spiritheal")travel[e]=js.length?h.dist[js[0]]:5;
          if(k==="aid")for(const j of js){maximum[j]+=m.flat;hp[j]+=m.flat;}
          if(k==="deathward")for(const j of js)ward[j]=1;
          if(k==="temp"||k==="mantle"){
            const amount=value(m,e,0,true)*(k==="mantle"?2:1);
            for(const j of js)grant(j,amount,e);
          }
        }
        if(active[e]!==1)continue;
        if(m.resource==="rage"&&rageEnd===r&&(r<4||k!=="tundra")&&spend("bonus"))rageEnd=r+1;
        if(k==="holyaura")for(let j=0;j<4;j++)if(failures[j]<3&&h.dist[j]<=m.reach&&hp[j]*2<=maximum[j])
          hp[j]=Math.min(maximum[j],hp[j]+m.flat);
        if(k==="spiritheal"&&uses[e]>0){
          const j=targetOrder.find(j=>failures[j]<3&&hp[j]<maximum[j]&&Math.abs(h.dist[j]-travel[e])<=30);
          if(j!==undefined&&(travel[e]===h.dist[j]||spend("bonus"))){
            travel[e]=h.dist[j];uses[e]--;const old=hp[j];hp[j]=Math.min(maximum[j],hp[j]+value(m,e,j));
            if(hasBarrier&&hp[j]>old)atoned[j]=r+1;
          }
        }
        if(["twilight","heroism","cannon","tundra","tree","vitality"].includes(k)){
          if(k==="tree"&&r<=start[e])continue;
          if(k==="cannon"&&!spend("bonus"))continue;
          if(k==="tundra"&&r!==start[e]&&!spend("bonus"))continue;
          if(k==="cannon"){
            // A cannon starts within 5 feet and moves up to 15 before firing.
            // The second one can cover the other pair, or roll its own THP at the focused station.
            travel[e]++;
            const centers=cannonPositions(scene,travel[e],m.delay===2);
            for(let g=0;g<centers.length;g++){
              const amount=m.flat+roll(m.dice,m.sides,s,r,g,20+64*e,salt);
              if(Math.abs(centers[g])<=10)operatorTemp=Math.max(operatorTemp,amount);
              for(let j=0;j<4;j++)if(hp[j]&&Math.abs(centers[g]-h.dist[j])<=10)grant(j,amount,e);
            }
            continue;
          }
          let js=k==="heroism"?[0,1,2,3].filter(j=>covered[e]&(1<<j)):targets(m);
          if(k==="twilight")operatorTemp=Math.max(operatorTemp,value(m,e,4));
          if(k==="vitality")js=targets(m,1,true);
          for(const j of js){
            const amount=value(m,e,j,k==="cannon");
            if(k==="vitality"){const old=hp[j];hp[j]=Math.min(maximum[j],hp[j]+amount);if(hasBarrier&&hp[j]>old)atoned[j]=r+1;}
            else grant(j,amount,e);
          }
        }
      }
      if(hasBarrier)for(let e=0;e<2;e++)if(effects[e].kind==="atonedshield"&&!active[e]&&operatorHP>0){
        const people=targetOrder.filter(j=>failures[j]<3&&atoned[j]>=r&&temp[j]<=effects[e].flat);
        if(people.length&&spend("bonus")){active[e]=1;for(const j of people)grant(j,effects[e].flat,e);}
      }
      if(rageEnd===r)for(let e=0;e<2;e++)if(effects[e].resource==="rage"){
        active[e]=2;
        if(effects[e].kind==="tree")for(let j=0;j<4;j++)if(tempSource[j]===e)temp[j]=0;
      }
      if(r<0)continue;
      let simultaneousPrayer=false;
      for(let j=0;j<4;j++){
        if(hp[j]===0&&failures[j]<3&&successes[j]<3){
          const save=roll(1,20,s,r,j,184,salt);
          if(save===20)hp[j]=1;
          else if(save>=10)successes[j]++;
          else failures[j]+=save===1?2:1;
        }
        if(hp[j]<=0)continue;
        failures[j]=0;successes[j]=0;
        const idx=(s*5+r)*4+j;let damage=h.points[idx],ac=14,resisted=false,bonded=false;
        for(let e=0;e<2;e++)if(active[e]===1){
          const m=effects[e];
          if((m.kind==="armor"||m.kind==="tortoise")&&(covered[e]&(1<<j)))ac+=m.flat;
          if(m.kind==="atonedshield"&&tempSource[j]===e&&temp[j]>0)resisted=true;
          if(m.kind==="wall"&&h.arrow)damage=0;
          if(m.kind==="hut"&&h.arrow&&h.dist[j]<=10&&(covered[e]&(1<<j)))damage=0;
          if(m.kind==="radiantresist"&&!h.arrow&&h.dist[j]<=m.reach&&operatorHP>0)resisted=true;
          if(m.kind==="wardbond"&&operatorHP>0&&(covered[e]&(1<<j))&&h.dist[j]<=60){ac++;resisted=true;bonded=true;}
          if(m.kind==="cannon"&&m.delay===2&&cannonPositions(scene,travel[e],true).some(x=>Math.abs(x-h.dist[j])<=10))ac+=2;
        }
        if(h.arrow&&h.shots[idx]!==20&&h.shots[idx]+6<ac)damage=0;
        for(let e=0;e<2&&damage>0;e++){
          const m=effects[e];if(active[e]!==1||operatorHP<=0||h.dist[j]>m.reach||uses[e]<=0||(react&&m.kind!=="bastion"))continue;
          if(["wardpool","redirect","bondguard","reduce","spiritguard","bastion"].includes(m.kind)){
            if(m.kind==="bondguard"&&!(covered[e]&(1<<j)))continue;
            if(m.kind==="bastion"&&!(covered[e]&(1<<j)))continue;
            let prevent;
            if(["wardpool","redirect","bondguard"].includes(m.kind)){
              const ratio=m.kind==="bondguard"&&m.delay===2?2:1;
              const safe=m.kind==="wardpool"?pool[e]:Math.max(0,operatorHP+operatorTemp-1)*ratio;
              prevent=Math.min(damage,safe);
              if(m.kind!=="wardpool"&&prevent<damage)continue; // Transfer takes the whole hit.
              if(m.kind==="wardpool")pool[e]-=prevent;else{
                react=true; // the transfer itself already owns this reaction
                wound(Math.floor(prevent/ratio),j,256+e*8);
              }
            }else prevent=Math.min(damage,m.dice?roll(m.dice,m.sides,s,r,j,110+e,salt)+(m.kind==="reduce"?m.flat:0):m.flat);
            if(prevent){damage-=prevent;intercept+=prevent;uses[e]--;if(m.kind!=="bastion")react=true;}
          }
        }
        if(resisted)damage=Math.floor(damage/2);
        if(bonded)wound(damage,j,280);
        const absorbed=Math.min(damage,temp[j]);intercept+=absorbed;temp[j]-=absorbed;hp[j]-=damage-absorbed;
        if(hp[j]<=0&&ward[j]){hp[j]=1;ward[j]=0;}
        hp[j]=Math.max(0,hp[j]);
        if(!hp[j])unbroken=false;
        for(let e=0;e<2;e++)if(damage>0&&(h.arrow||!simultaneousPrayer)&&active[e]===1&&effects[e].kind==="mending"&&prayerPatient[e]===j&&uses[e]>0){
          simultaneousPrayer=true;
          const old=hp[j];hp[j]=Math.min(maximum[j],hp[j]+value(effects[e],e,j));uses[e]--;
          if(hasBarrier&&hp[j]>old)atoned[j]=r+1;
          prayerPatient[e]=targetOrder.find(z=>z!==j&&failures[z]<3&&Math.abs(h.dist[z]-h.dist[j])<=30)??-1;
          if(prayerPatient[e]<0||!uses[e])active[e]=2;
        }
      }
      if(r===1)wound(4,4,300);
    }
    const living=hp.reduce((n,x)=>n+(x>0),0);
    result[0]+=unbroken;result[1]+=living===4;result[2]+=living/4;result[3]+=free/5;result[4]+=intercept;
    if(operatorHP>0)result[6+spent]++;
  }
  for(let i=0;i<metrics;i++)result[i]/=samples;
  result[5]=.375*(result[0]+result[1])+.25*result[3];
  physical.set(id,result);return result;
}

function cannonPositions(scene,steps,double){
  const spread=((scene>>1)%2)!==0,focus=(scene%2)!==0;
  const front=spread&&steps?(focus?Math.min(5+15*steps,47.5):10):5;
  return double?[front,Math.min(5+15*steps,spread?47.5:front)]:[front];
}

function allowed(a,b,locked,ready) {
  if(a&&b&&(a.resource===b.resource||a.name.split("／")[0]===b.name.split("／")[0]||a.concentration&&b.concentration))return false;
  if([a,b].some(m=>m?.resource==="rage")&&(locked||[a,b].some(m=>m?.concentration)))return false;
  return [a,b].every(m=>!m||!locked||!m.concentration&&(m.action!=="main"||ready&&!lateKinds.has(m.kind)));
}
function payable(gate,pair,dispel){
  const [slots,limit,missing,known]=gate;
  const names=new Set();
  for(const i of pair){
    const label=moves[i]?.name??"";
    if(label.endsWith("／用位"))names.add(label.split("／")[0]);
    if(label.endsWith("／祈愿复制"))names.add("Wish");
  }
  if(dispel)names.add("Dispel Magic");
  let swaps=0,keep=0;
  for(const name of names){swaps+=missing.includes(name);keep+=known.includes(name);}
  return swaps<=limit&&swaps+keep<=slots;
}
function evaluate(row,gate){
  let relay=0,saved=0;
  for(let mask=0;mask<16;mask++){
    relay+=row[6+mask]*gate[mask];
    if(!(mask&1))saved+=row[6+mask];
  }
  return [relay,saved,.8*row[5]+.2*relay];
}
const output=[];
for(const p of profiles){
  const results=[];
  for(let scene=0;scene<8;scene++)for(const locked of [false,true]){
    const options=[-1,...p.options];let winner=[-1,-1],best=-1,finalGate=p.gate[4],frontWinner=winner,frontBest=-1;
    for(let i=0;i<options.length;i++)for(let j=i;j<options.length;j++){
      const a=options[i],b=options[j];if(a===b&&a!==-1||!allowed(moves[a],moves[b],locked,p.ready))continue;
      const orders=(a>=0&&b>=0&&moves[a].action===moves[b].action&&["main","bonus"].includes(moves[a].action))?[[a,b],[b,a]]:[[a,b]];
      for(const pair of orders){
        if(!payable(p.gate,pair,false))continue;
        const gate=payable(p.gate,pair,true)?p.gate[5]:p.gate[4];
        const con=locked||pair.some(z=>moves[z]?.concentration)?p.con:0;
        const row=run(p.t,scene,p.ready,locked,con,...pair,screen,314159);
        if(row[5]>frontBest+1e-12){frontBest=row[5];frontWinner=pair;}
        const value=evaluate(row,gate)[2];
        if(value>best+1e-12){best=value;winner=pair;finalGate=gate;}
      }
    }
    const con=locked||winner.some(z=>moves[z]?.concentration)?p.con:0;
    const val=run(p.t,scene,p.ready,locked,con,...winner,confirm,271828);
    const frontCon=locked||frontWinner.some(z=>moves[z]?.concentration)?p.con:0;
    const frontVal=run(p.t,scene,p.ready,locked,frontCon,...frontWinner,confirm,271828);
    results.push({policy:winner,values:[...val.slice(0,5),...evaluate(val,finalGate)],screen:best,
                  defensePolicy:frontWinner,defense:[frontVal[5],frontVal[0],frontVal[1],frontVal[3]],defenseScreen:frontBest});
  }
  output.push(results);
}
process.stdout.write(JSON.stringify(output));
