/* A legacy sheet can lack a cantrip list. New sheets carry the fixed choices
   also used by the independent task tests. Prepared selections still win. */
const originalGuides=new Set(['Cleric','Druid','Artificer','Warlock']);
export function taskCantrip(p,name,window){
  if(p.known.has(name))return true;
  const flag=name==='Guidance'?'guidance':name==='Mending'?'mending':'';
  if(!flag)return false;
  if(p.taskPermissions)return !!p.taskPermissions[flag];
  if(p.publication?.cantrip?.length)return p.publication.cantrip.includes(name)||
    (name==='Guidance'&&p.cls==='Warlock'&&p.mastery.has('Find Familiar'));
  if(name==='Guidance')return originalGuides.has(p.cls);
  return p.cls==='Artificer'||(['Cleric','Wizard'].includes(p.cls)&&p.level>=10)||
    (p.cls==='Wizard'&&window===3);
}

export function hasScout(actor){
  return actor.prepared.has('Find Familiar')||actor.p.ritual.has('Find Familiar')||
    actor.con==='Flock of Familiars'||!!actor.special.wildScout;
}

export function callWildScout(actor){
  if(actor.p.cls!=='Druid'||actor.p.level<2||actor.hp<=0||actor.rageOn)return false;
  if(actor.wild>0)actor.wild--;
  else{
    const slot=actor.slots.findIndex(n=>n>0);
    if(actor.slotTurn||slot<0)return false;
    actor.slots[slot]--;actor.slotTurn=true;
  }
  actor.spent++;actor.special.wildScout=true;return true;
}
