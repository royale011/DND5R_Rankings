// Merchant stock is created in town, not at the junction where gear was lost.
// New copies have unique ledger identities, even if a combat action uses
// the same equipment slot in the actor's declaration.
const emporium=Object.freeze([
  ['cleric-tinderbox','Tinderbox','cleric'],['priest-fire-steel','steel','cleric'],
  ['cleric-torch','Torch','cleric'],['rogue-torch','Torch','rogue'],
  ['warlock-torch','Torch','warlock'],['wizard-torch','Torch','wizard'],
  ['sickle','Sickle','rogue'],['Dagger','Dagger','rogue'],['ref-dagger','Dagger','wizard'],
  ['symbol','Amulet','cleric'],['rogue-tinderbox','Tinderbox','rogue'],
  ['warlock-tinderbox','Tinderbox','warlock'],['wizard-tinderbox','Tinderbox','wizard']
]);
const loadout=[
  [['Shortbow','Shortbow','rogue'],['town-quiver','Quiver','rogue'],['Arrows (20)','Arrows (20)','rogue']],
  [['ref-bow','Shortbow','wizard'],['ref-quiver','Quiver','wizard'],['ref-ammo','Arrows (20)','wizard']]
];
const extras=[["Healer's Kit","Healer's Kit","rogue"],['Shield','Shield','cleric'],['rogue-armor','Leather Armor','rogue'],
   ['warlock-armor','Leather Armor','warlock'],['wizard-armor','Leather Armor','wizard'],
   ['warlock-pouch','Component Pouch','warlock'],['wizard-pouch','Component Pouch','wizard']];

export const vendors=(key)=>['Shortbow','Dagger','Sickle','Shield','Leather Armor'].includes(key)?'linene':'barthen';
export const sku=key=>'replacement/'+key;
const worn=id=>id.endsWith('-armor')||id==='Shield'||id==='ref-clothes';
export function retain(g,scope){
  if(scope==='strip'||!g.holder)return false;
  if(scope!=='loose')throw Error('unregistered scope');
  return worn(g.id)||g.id.endsWith('-torch')||g.id.endsWith('-tinderbox')||g.id==='priest-fire-steel'||
    ['Shortbow','Rapier','Arrows (20)','ref-quiver','ref-spear','ref-ammo','ref-dagger','ref-bow'].includes(g.id);
}
export function catalogue(prices,refSeat){
  const entries=[...emporium,...loadout.flat(),...extras];
  return entries.filter(([id])=>!((!refSeat&&(id.startsWith('ref-')||id==='wizard-armor'))||
    (refSeat&&id==='wizard-pouch'))).map(([id,name,owner])=>{
     const item=name==='steel'?{cp:0,lb:0}:prices[name];
     if(!item||!Number.isSafeInteger(item.cp)||item.cp<0||!Number.isFinite(item.lb))throw Error('unsupported replacement');
     return {id,name,owner,...item,shop:vendors(name),code:sku(id)};
  });
}
export function basket(all,has,limit){
  if(!Number.isSafeInteger(limit)||limit<0)throw Error('not funded');
  const cart=[],own=id=>has(id)||cart.some(a=>a.id===id);
  const get=id=>all.find(x=>x.id===id);
  let cp=0;
  function bundle(parts){
    const available=parts.map(([id])=>get(id)).filter(t=>t&&!own(t.id));
    const buy=available.reduce((n,t)=>n+t.cp,0);
    if(!buy||buy+cp>limit)return;
    if(available.some(t=>t.shop==='barthen'&&t.cp>2500))throw Error('unavailable at shop');
    cart.push(...available);cp+=buy;
  }
  bundle(emporium.slice(0,2));
  for(const t of emporium.slice(2)){
    if(t[0]==='Dagger'&&has('Rapier'))continue;
    bundle([t]);
  }
  for(const kit of loadout){
    if(!get(kit[0][0])||own(kit[0][0])&&own(kit[2][0]))continue;
    bundle(kit);
  }
  for(const t of extras)bundle([t]);
  if(own('priest-fire-steel')!==own('cleric-tinderbox'))throw Error('unpaired tinderbox');
  return {cart,cp,limit,unspent:limit-cp};
}
