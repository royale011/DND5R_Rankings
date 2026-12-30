// One synchronous session at a time in the bounded Node worker. Counters
// are observed from outside the policy. No wall clock feeds a decision.
let start=null;
let times=null;
export function startCost(){
  start=process.cpuUsage();
  times={};
}
function elapsed(){
  const {user,system}=process.cpuUsage(start);
  return user+system;
}
export function point(site){
  times[site]??=elapsed();
}
export function stopCost(){
  return {...times,total:elapsed()};
}
