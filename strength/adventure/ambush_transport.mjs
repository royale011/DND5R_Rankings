// 1A 的项目担架与印本负重分开。没有角色的确切力量和随身荷重，就不报价由角色抬人。
export const bearerIds=Object.freeze(['bearer1','bearer2']);
export const litterLb=15, porterKitLb=5, wageCp=20, litterCp=100;
export const bearerCount=option=>option===false?0:bearerIds.length;

export function checkLitter(helpers,guideLb,{able,at,held,zone}){
  if(helpers.length!==bearerIds.length)return {reason:'No actual bearer pair is enrolled'};
  if(helpers.some(a=>!able(a)))return {reason:'A litter bearer is incapacitated'};
  if(helpers.some(a=>!['S','M'].includes(a.m.size)||!Number.isSafeInteger(a.m.strength)))return {reason:'Bearer capacity lacks exact size or Strength'};
  const share=(guideLb+litterLb)/helpers.length;
  const loads=helpers.map(a=>({id:a.id,strength:a.m.strength,lb:share+porterKitLb,capacity:a.m.strength*15}));
  if(loads.some(a=>a.lb>a.capacity))return {reason:'Litter exceeds actual bearer carrying capacity'};
  if(held('litter')!==bearerIds[0]||helpers.some(a=>at(a.id)!==zone))return {reason:'Bearers and their litter are not together at the loading or departure site'};
  return {loads,capacity:loads.reduce((n,a)=>n+a.capacity-porterKitLb,0)};
}
