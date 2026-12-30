// Only the PC lane. 20 belongs to outside, 90 belongs to fort.
// The gate scoring boundary at 92.5 is independent of these partitions.
export function doorwaySteps(from,to){
  if(![from,to].every(x=>Number.isFinite(x)&&x>=0&&x<=110))throw Error('beyond the measured PC lane');
  const rows=[];
  if(from<=20&&to>20)rows.push([20,'outside','ramp']);
  if(from<90&&to>=90)rows.push([90,'ramp','fort']);
  if(from>=90&&to<90)rows.push([90,'fort','ramp']);
  if(from>20&&to<=20)rows.push([20,'ramp','outside']);
  return rows;
}
