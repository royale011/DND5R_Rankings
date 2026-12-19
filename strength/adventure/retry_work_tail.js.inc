for (const q of JSON.parse(jobs)) {
  const result={};
  for(const style of ['usual','short']){
    const {observation:b,decisions}=run(q,style);
    result[style]={decisions,at:b.now,stop:b.stop,clock:b.withdrawal.workshopDisabledAt,
      roster:b.begin.team.map(x=>x[1]),end:b.end.map(x=>[x[0],x[2],x[3],x[4],x[7]]),
      paid:b.paid,route:b.loc,orders:b.orders.filter(x=>['dispel-pillar','dagger-body'].includes(x[3])),
      reactions:b.reactions,tape:b.tape,withdrawal:b.withdrawal,goal:b.objective};
  }
  console.log(JSON.stringify({q,result,rankEligible:false}));
}
