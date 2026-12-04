/* Explicit second concentration. A normal caster still has the original single slot. */
import {barbsTest} from '../tier-adventure-days/trial/barbs.mjs';
export function holds(a,n){return !!a&&(a.con===n||a.special?.secondCon?.name===n);}
export function setConcentration(a,n){
  const pub=a.p.publication;if(!pub){a.con=n;return;}
  const state=a.special;
  if(a.con===n||state.secondCon?.name===n)return;
  if(!a.con){a.con=n;return;}
  const ls=pub.moonList||[];
  if(pub.rules.some(r=>r.kind==='concentration'&&r.maximum===2)&&a.channel>0&&
     ls.includes(a.con)&&ls.includes(n)){
    a.channel--;a.spent++;state.secondCon={name:n,kind:'moon'};return;
  }
  if(pub.rules.some(r=>r.task==='externalConcentration')&&a.publicSite?.kit&&!a.used.has('chainedDevice')){
    a.used.add('chainedDevice');state.secondCon={name:n,kind:'device',worn:true};return;
  }
  if(state.secondCon?.kind==='moon')delete state.secondCon;
  a.con=n;
}
export function concentrateAfterDamage(a,amount,d){
  const side=a.special?.secondCon;
  if(!a.con&&!side)return;
  if(a.p.cls==='Spellcaster Sidekick'&&a.p.level===20)return;
  const dc=Math.min(30,Math.max(10,Math.floor(amount/2)));
  if(side?.kind==='moon'){
    if(!barbsTest(a,d,dc,a.p.save[2],-1)){a.con='';delete a.special.secondCon;}return;
  }
  if(a.con&&!barbsTest(a,d,dc,a.p.save[2]))a.con='';
}
export function siteChange(a,context){a.publicSite=context;
  if(a.p.publication?.chassis.ancient&&context?.statue&&a.window>=2&&a.special.petHP>0)a.special.summoned=true;
  if(a.special?.secondCon?.kind==='device'&&context?.deviceLost)delete a.special.secondCon;
}
export function stopShortEffects(a){
  if(a.special?.secondCon)delete a.special.secondCon;
}
