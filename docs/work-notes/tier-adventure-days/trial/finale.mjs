/* The 20th-level inner chamber is a 120-foot line of legal floor squares after
   entry. Sight through crystal is tracked separately from entering the chamber. */
const attuned=new Set(['cloak','ring','wings','web','sccEnspelledStaff','cube','helm','bangle','crystal','refund','pearl']);
export function attuneRod(actor){
  const p=actor.p,limit=3+(p.cls==='Artificer'?[10,14,18].filter(n=>p.level>=n).length:0);
  if(p.gear.has('sccEnspelledStaff'))actor.sccStaffStowed=true;
  const worn=[...p.gear].filter(x=>attuned.has(x));
  if(worn.length<limit)return;
  const drop=['bangle','crystal','helm','web','sccEnspelledStaff','pearl','refund','wings','ring','cloak','cube'].find(x=>worn.includes(x));
  const gear=new Set(p.gear);gear.delete(drop);
  const ac=p.ac-Number(drop==='ring'||drop==='cloak');
  actor.p={...p,gear,ac,save:p.save.map(v=>v-Number(drop==='ring'||drop==='cloak'))};
  actor.droppedForRod=drop;
}
export function layout(holder,chimer,known){
  const places=[20,25,15,20];places[holder]=35;places[chimer]=known?35:15;
  return {x:60,pos:places,walk:[0,0,0,0],inRoom:places.map((_,i)=>i!==chimer||known),holder,chimer,
          swings:0,chases:0,farSwings:0,heals:0};
}
export function steps(board,i){return Math.abs(board.pos[i]-board.x);}
export function walkTo(board,i,target,range){
  const need=Math.max(0,Math.abs(target-board.pos[i])-range);
  const used=Math.min(need,board.walk[i]);
  board.pos[i]+=Math.sign(target-board.pos[i])*used;board.walk[i]-=used;
  return Math.abs(target-board.pos[i])<=range;
}
export function staffReach(day,e,i,allowBonus=true){
  const b=e.board,a=day.party[i];
  if(!b)return true;
  if(!b.inRoom[i])return false;
  if(walkTo(b,i,b.x,5))return true;
  if(allowBonus&&a.bonus){
    if(['Rogue','Monk'].includes(a.p.cls)&&a.p.level>=2){
      a.bonus=false;b.walk[i]+=a.p.speed*(a.storyHaste?2:1);
    }else{
      const pay=a.can('Misty Step');
      if(pay){a.pay('Misty Step',pay);a.bonus=false;b.walk[i]+=30;}
    }
    return walkTo(b,i,b.x,5);
  }
  return false;
}
export function rebuke(e,i){
  const b=e.board;if(!b)return;
  let next=b.x;
  for(let x=Math.max(0,b.x-30);x<=Math.min(120,b.x+30);x+=5){
    if(!b.pos.includes(x)&&Math.abs(x-b.pos[i])>Math.abs(next-b.pos[i]))next=x;
  }
  b.x=next;
  b.chases++;
}
export function vileTeleport(day,e,ids){
  const b=e.board;if(!b)return false;
  let best=b.x,bestN=0,bestGap=-1;
  for(let x=Math.max(0,b.x-30);x<=Math.min(120,b.x+30);x+=5){
    if(x===b.x||ids.some(i=>day.party[i].hp>0&&b.inRoom[i]&&b.pos[i]===x))continue;
    const n=ids.filter(i=>day.party[i].hp>0&&b.inRoom[i]&&Math.abs(b.pos[i]-x)<=15).length;
    const gap=Math.abs(x-b.pos[b.holder]);
    if(n>bestN||n===bestN&&gap>bestGap){best=x;bestN=n;bestGap=gap;}
  }
  if(!bestN)return true;
  b.x=best;const amount=day.r.sum(3,6);
  for(const i of ids)if(day.party[i].hp>0&&b.inRoom[i]&&Math.abs(b.pos[i]-best)<=15)day.party[i].hit(amount,day.rd[i]);
  e.hp=Math.min(e.m.hp,e.hp+80);b.heals++;return true;
}
export function newTurn(day,e,i){
  const a=day.party[i],b=e.board;
  b.walk[i]=a.p.speed*(a.storyHaste?2:1);
}
