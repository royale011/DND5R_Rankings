/* The source 316 general feat has an Attack-action replacement; the identically
   named Drops feat is a different purchase. The aid expires on its giver's next turn. */
const awards=new WeakMap();
const alive=a=>!!a&&a.hp>0&&!a.dead&&!a.away;
export const has=(a,name)=>a?.p?.level>=4&&a.p.publication?.warlordPack?.feat===name;

export function attackHelp(day,i,e,near,{members,preview,ctx={}}){
  const a=day.party[i];
  if(!has(a,'Tactical Combatant')||!alive(a)||!e||e.hp<=0||ctx.extra||ctx.rod)return false;
  if((near?5:day.combatReach??Infinity)>10)return false;
  const own=a.special.ownerTurns??0;
  if(a.special.packHelpAt===own)return false;
  const options=[];
  for(const j of members){
    const ally=day.party[j];
    if(j===i||!alive(ally)||!['Guard','Guide','Fighter','Barbarian','Monk','Rogue','Ranger','Paladin'].includes(ally.p.cls))continue;
    if(ally.special?.foresightUntil>(day.hours??0)||ally.special.ktCall||e.prone&&near)continue;
    const p=ally.p,mod=p.stat[p.cls==='Guard'||p.cls==='Barbarian'||p.cls==='Paladin'?0:1];
    const chance=Math.min(.95,Math.max(.05,(21+p.pb+mod-e.m.ac)/20));
    const meanDie=['Guard','Fighter','Ranger','Paladin'].includes(p.cls)?4.5:3.5;
    const extra=chance*(1-chance)*(mod+meanDie)+(.0975-.05)*meanDie;
    options.push({j,delta:Math.max(0,extra)});
  }
  options.sort((a,b)=>b.delta-a.delta);
  const chosen=options.slice(0,2);
  // A granted full attack and the giver's own strike are both legal competing
  // uses of the attack. Count only gains above attacks allies already possess.
  const displaced=Math.max(preview(a.p,near,e),...members.filter(j=>j!==i&&alive(day.party[j])).map(j=>preview(day.party[j].p,near,e)));
  if(!chosen.length||chosen.reduce((sum,x)=>sum+x.delta,0)<=displaced)return false;
  const benefit=awards.get(e)??new Map();
  for(const {j} of chosen)benefit.set(day.party[j],{owner:a,turn:own});
  awards.set(e,benefit);a.special.packHelpAt=own;a.special.packReplace=(a.p.atts??1)>1;
  return true;
}

export function firstRoll(a,enemy){
  const map=awards.get(enemy),grant=map?.get(a);
  if(!grant)return 0;
  map.delete(a);
  return alive(grant.owner)&&(grant.owner.special.ownerTurns??0)===grant.turn?1:0;
}

export function leavingReach(a,traveller,{distance,needs,walk,willing=true,departing=true}){
  if(!has(a,'Helping Hand')||!alive(a)||!a.react||a===traveller||!willing||!departing||distance>5||
     walk>=needs||walk+5<needs)return 0;
  a.react=false;a.spent++;return 5;
}

export function getDown(a,traveller,{distance,ability,targeted=false,edgeDistance=Infinity,alreadySafe=false}){
  if(!has(a,'Helping Hand')||!alive(a)||!a.react||traveller===a||distance>5||ability!=='dex'||alreadySafe)return null;
  if(edgeDistance<=5){a.react=false;a.spent++;return 'outside';}
  if(targeted){a.react=false;a.spent++;return 'interpose';}
  return null;
}

export function synchronized(a,{attackFromGiverSquare=false,entryFeet=5,exitFeet=5,moveLeft=0,exitClear=false}){
  // Under the 2024 movement rule an ally's square already costs ordinary
  // movement. The feat explicitly permits attacking there, then moving out.
  return has(a,'Synchronized Combatant')&&attackFromGiverSquare&&exitClear&&
         exitFeet>0&&moveLeft>=entryFeet+exitFeet;
}

// Apply the shove once, and only to a traveller for whom it changes arrival.
// Per-recipient granted movement is retained if a command already paid for it.
export function arrival(a,travellers,orders,required){
  const feet=new Map(orders.map(row=>[row.target,row.feet]));
  for(const t of travellers){
    const walk=t.speed+(feet.get(t)??0);
    if(leavingReach(a,t,{distance:t.distance,needs:required,walk,willing:t.willing})){
      feet.set(t,(feet.get(t)??0)+5);
      break;
    }
  }
  return travellers.filter(t=>t.speed+(feet.get(t)??0)>=required).length/travellers.length;
}
