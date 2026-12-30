// Only party-visible information. No roster of unseen enemies, referee
// destination, turn that has not happened, outcome or point weights.
import assert from 'node:assert/strict';
export const styles=['routine','stand','none','press','withdraw','commit','chief','chiefStand','chiefPress','chiefNone','straight','clear','shield','brush','deep','long','brief'];
export function intention({style,ready,wounded,alliesDown,hostiles,threatened,runner,trail,licensed,round}){
  assert.ok(styles.includes(style)&&ready>=0&&wounded>=0&&ready>=wounded);
  const strong=ready>=2&&ready>hostiles&&ready-wounded>=2;
  if(!ready)return 'down';
  if(alliesDown)return threatened?'protect':'care';
  if(!hostiles&&!trail)return 'occupy';
  if(style==='withdraw')return 'leave';
  if(trail||runner){
    if(['none','chiefNone'].includes(style)||ready<2||wounded===ready)return 'hold';
    if(['stand','chiefStand'].includes(style)||ready-wounded<2)return runner?'shoot':'hold';
    return ['press','chiefPress'].includes(style)?'steps':'mouth';
  }
  if(strong)return 'secure';
  if(style==='commit')return 'fight';
  // One organized counterattack, then reassess at each new opportunity.
  if(licensed||(round===2||round===1&&style==='straight')&&ready===3&&wounded<=1)return 'screen';
  return 'leave';
}
export function chooseMark(visible,focus){
  assert.ok(visible.every(t=>Number.isFinite(t.range)&&t.range>=5));
  // The ranking is ordinal. Peer selection among ties is done by the
  // existing event-keyed target picker.
  const scored=visible.map(t=>({id:t.id,rank:[t.running?0:1,t.bloodied?0:1,
      focus&&t.officer?0:1,t.hurtFriend?0:1,t.range]}));
  return scored.filter(t=>!scored.some(u=>{
    for(let i=0;i<t.rank.length;i++)if(u.rank[i]!==t.rank[i])return u.rank[i]<t.rank[i];
    return false;
  })).map(t=>t.id);
}
