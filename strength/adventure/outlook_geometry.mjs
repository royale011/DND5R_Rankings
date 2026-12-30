// Distinct local coordinate systems, in five-foot squares; +x east, +y north.
// Only the shelf's coordinates are traced on map 9.1. The south row narrows
// to the Sigil door; do not treat squares clipped by the cliff as open floor.
export const room='Sanctum', shelf='Outlook', threshold='Doorway';
export const malaina=Object.freeze([-2,0]);
export const starts=Object.freeze(Object.fromEntries(Object.entries({Wizard:[-1,0],Bard:[-2,1],Sorcerer:[-3,0],Rogue:[-2,-1]}).map(([k,p])=>[k,Object.freeze(p)])));
export const distance=(a,b)=>5*Math.hypot(a[0]-b[0],a[1]-b[1]);
export const same=(a,b)=>!!(a&&b&&a[0]===b[0]&&a[1]===b[1]);
export const gate=p=>same(p,[0,0]);
export const neighbors=p=>[[1,0],[-1,0],[0,1],[0,-1]].map(([x,y])=>[p[0]+x,p[1]+y]);
export const sofa=Object.freeze([Object.freeze([-3,1]),Object.freeze([-3,2])]);
export function bound(zone,p){
  if(!Array.isArray(p)||p.length!==2||!p.every(Number.isSafeInteger))return false;
  const [x,y]=p;
  if(zone===room)return x>=-4&&x<=0&&y>=-2&&y<=2&&![malaina,...sofa].some(n=>same(p,n));
  return zone===shelf&&(gate(p)||y===1&&x>=-3&&x<=1);
}

export function entryCondition(ref){return {
  kind:'conditional snapshot, not executed campaign history',level:18,
  rod:{assembled:true,custodian:'Kas',pcCustody:false,charges:'unknown',sourceRef:ref('46d')},
  cabinets:{permission:'on request, one DMG item of rare or lower rarity per character',priorRequests:'unknown',actualCustody:'unknown',sourceRef:ref('0dc')},
  chime:{owner:'Alustriel',permission:'assents if the characters wish to take it',holder:'unknown',availableUse:'unknown',sourceRef:ref('0f4')},
  wizards:{severelyWounded:true,shockedAfterAttack:true,regainedPoiseForBriefing:true,sippingPotions:true,safeWithSupplies:true,hp:'unbound',refs:[ref('46d'),ref('471'),ref('472')]},
  actors:'One represented 18th-level selection each. One missing first-level slot per caster, Wizard Arcane Recovery already used, one missing Bardic Inspiration. Other represented balances as opened; no grants from another level.',
  map:{id:'52e',sourceRef:ref('52e'),image:'adventure/VEoR/139-9.01-pandesmos-outlook.webp',imageSha256FromRoot:'a5b46ad6028db642b2c8bf90cebd9b40c7431ebe282f5fd015e171e845f68104',
    rasterSize:[1031,1318],gateCellPixelCenter:[730,1127],pixelPitchApprox:68.5,feetPerSquare:5,ledgeElevationFt:150,visibleDoorOnLedge:false,
    scaleBasis:'Attached map legend and Root visual inspection, not grid.scale. Small playable sample only.'},
  conditions:'No fight or hazard has been triggered at the southern door. Rectangular unobstructed local sanctum patch, NPCs and one creature per floor cell; not a published Sigil floor plan.'
};}
