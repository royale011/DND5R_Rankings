// The clock stays with the referee. No tick time or reason is sent to a seat.
// The only predicate checked here is whether someone can see Kas. In the
// fixed warded room, that can change on arrival, movement or a scheduled
// status change. Advance processes all world events, including simultaneous
// deadlines and stops enqueued for the same second.
const segments=[];
function observeRest(end) {
  need(Number.isSafeInteger(end)&&end>=clock()&&end<=horizon,'invalid lookout');
  const start=clock();
  let decisions=0;
  const seen=()=>ids.some(id=>seats.get(id).view().visible.target);
  for(;;){
    decisions++;
    if(seen()||clock()>=end)break;
    flush();
    const next=Math.min(end,...ticks);
    need(next>clock(),'unprocessed watch event');
    advance(next);
  }
  segments.push([start,clock(),end,decisions]);
}
