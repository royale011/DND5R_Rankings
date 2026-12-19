// Project floor plan, in five-foot squares. Session is the sole zone authority.
export const PCs=Object.freeze(['Wizard','Fighter','Bard','Rogue']);
export const doctor='Melecio', mother='Dawn Mother', witness='Yarana', foe='orchard whistler';
export const C6='C6', basket='Basket', home='home-side', danger='danger-side', tepui='Ghost Orchid Tepui';
export const hammock='worlds-cloth', spare='expedition-well', shard='returned-D5-fragment';
export const dusk=32*3600, toBasket=26*3600, toMonastery=5*3600;
export const squareFeet=5, diameter=6;
export const distance=(a,b)=>squareFeet*Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));
export const same=(a,b)=>distance(a,b)===0;
export const edge=(from,to)=>`${from}>${to}`;
export function transfer(id,from,to,mode='movement'){
  return {kind:'transfer',mode,from,to,edgeId:edge(from,to),ids:[id],capacity:1,loads:[{id,units:1}]};
}
export const landing=Object.freeze([0,0]);
export const bays=Object.freeze({Wizard:[0,1],Fighter:[-1,1],Bard:[-1,-1],Rogue:[1,-1]});
export const startZone=id=>id===mother?basket:id===doctor||id===foe?home:C6;
export const startCell=id=>bays[id]??(id===doctor?[-1,0]:id===foe?[-2,1]:landing);
export const inBounds=p=>Array.isArray(p)&&p.length===2&&p.every(n=>Number.isInteger(n)&&Math.abs(n)<=2);
// Separate test Well has its own Far Realm footprint and a DM-selected home arrival.
// A traveller exits on one square and may walk off it; no four-person batch move.
export const face=(item,zone)=>item===hammock?landing:zone===danger?[1,0]:[1,1];
export const visibleMouth=(portal,z,p,item)=>!!portal&&[portal.from,portal.to].includes(z)&&distance(p,face(item,z))<=5;
