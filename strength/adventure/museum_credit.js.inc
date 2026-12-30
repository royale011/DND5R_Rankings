// A delivery which actually occurred before the deadline is permanent.
// Never infer the detention status of the whole party from an interim view.
function credited(session,contract,closed,interiorPending=false){
  const proof=observeApproachObjectives(session,contract);
  const [delivery,escape]=proof.parts;
  if(contract.id!=='1C'||delivery.id!=='handoff'||escape.id!=='escape'||
      JSON.stringify(delivery.weight)!=='[75,1]'||JSON.stringify(escape.weight)!=='[25,1]')
    throw Error('changed contract');
  const final=closed.scorable&&!interiorPending;
  const delivered=delivery.value===true&&delivery.witness!=null;
  const handoff=delivered?75:final&&closed.parts[0].value===false?0:null;
  const free=final?Number(closed.parts[1].value)*25:null;
  return {handoff,free,total:handoff===null||free===null?null:handoff+free,
    event:delivered?delivery.witness:null,rankEligible:false};
}
