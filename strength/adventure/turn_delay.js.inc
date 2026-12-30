// Decline a single otherwise payable bonus action. Only the actual visible
// patient selected by the existing actor can reach this hook. This is a
// comparison, not a player policy and not a delayed action or altered initiative.
export function waitOne(day,index,site){
  const book=books.get(day),room=book.areas.at(-1);
  if(book.exception||index<0||index>3)return false;
  const at=room.name;
  if((site==='snake'||site==='rubble')?at!=='h4':site!==at)return false;
  for(let j=room.turns.length-1;j>=0;j--){
    const v=room.turns[j];
    const hit=v.changes.find(([i,a,b])=>i===index&&a[0]>0&&!b[0]&&!b[1]);
    if(hit){
      if(at==='h4'&&!v.events.some(([kind,i,hp,amount,left])=>i===index&&kind===site&&hp>0&&left===0))return false;
      book.exception={where:at,visit:book.areas.length-1,patient:index,when:book.frame.at,
        step:room.turns.length,drop:j,rd:book.frame.rd,ord:book.frame.ord};
      return true;
    }
    if(v.seat===index&&v.start)return false;
  }
  return false;
}
export const exception=day=>books.get(day).exception??null;
