/* Keep SCC's choice, its displaced preparation and the original published card reversible. */
export const SCC = 'Silvery Barbs';
const original={Bard:'Dissonant Whispers',Sorcerer:'Magic Missile',Wizard:'Feather Fall'};
const alternates={Bard:['Comprehend Languages','Detect Magic','Faerie Fire','Healing Word'],
  Sorcerer:['Comprehend Languages','Chromatic Orb','Mage Armor','Shield'],
  Wizard:['Magic Missile','Detect Magic','Mage Armor','Shield']};
const fields=['known','releasable','free','arcanum','mastery','shortBook','longBook','flex','ritual'];
export function barbsMode(w){return w?.sccBarbsMode??process.env.DND5R_BARBS??'on';}
function ledger(v){
  if(v.barbsPayment)return v.barbsPayment;
  const old=original[v.cls],owned=v.known?.includes(SCC),independent=['free','arcanum','mastery'].some(f=>v[f]?.includes(SCC));
  if(!owned||independent||!old)return {policy:independent||owned?'distinct':'absent',payer:''};
  if(v.releasable?.includes(SCC))return {policy:'paid',payer:v.known.includes(old)?'':old};
  if(v.publication&&!v.publication.innateKnown?.includes(SCC)){
    const payer=v.releasable?.includes(old)?old:alternates[v.cls].find(n=>v.releasable?.includes(n))??'';
    return {policy:'inherited',payer};
  }
  return {policy:'distinct',payer:''};
}
export function barbsProfile(input,mode='on'){
  if(!['on','off','legacy'].includes(mode))throw Error('unknown SCC mode '+mode);
  let v=input;
  if(v.barbsSource){
    const {innateKnown,...old}=v.barbsSource;v={...v,...old};delete v.barbsSource;delete v.barbsPayment;
    if(innateKnown)v.publication={...v.publication,innateKnown};
  }
  if(mode==='legacy')return v;
  const card=ledger(v),payer=card.payer,kind=card.policy,patch={},saved={};
  function revise(k,a,b){
    if(!v[k]?.includes(a))return;
    saved[k]=v[k];patch[k]=[...new Set(v[k].filter(n=>n!==a||b).map(n=>n===a?b:n))];
  }
  if(mode==='off'){
    for(const f of fields)revise(f,SCC,kind==='paid'&&(['known','releasable'].includes(f)||
       v.cls==='Wizard'&&['shortBook','longBook','flex'].includes(f))?payer:'');
  }else if(kind==='inherited'){
    if(!payer)revise('known',SCC,'');
    else{
      revise('known',payer,SCC);revise('releasable',payer,SCC);
      if(v.cls==='Wizard')for(const f of ['shortBook','longBook','flex'])revise(f,payer,'');
    }
  }
  const pub=v.publication;
  if(pub?.innateKnown){
    const old=pub.innateKnown;let next=old;
    if(mode==='on'&&kind==='inherited'&&payer&&old.includes(payer))next=[...new Set(old.map(n=>n===payer?SCC:n))];
    if(mode==='off'&&old.includes(SCC))next=[...new Set(old.filter(n=>n!==SCC||kind==='paid'&&payer).map(n=>n===SCC?payer:n))];
    if(next!==old){saved.innateKnown=old;patch.publication={...pub,innateKnown:next};}
  }
  return Object.keys(patch).length?{...v,...patch,barbsSource:saved,barbsPayment:card}:v;
}
