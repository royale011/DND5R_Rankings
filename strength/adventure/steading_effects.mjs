// Source effect lifecycle is owned by the same scene clock and real Actor.
export function makeEffects({clock,note}){
 const effects=[];let serial=0;
 function add(spell,caster,until,fields={}){const e={id:++serial,spell,caster,until,...fields};effects.push(e);return e;}
 function live(e){return clock()<e.until&&(e.spell!=='Mage Hand'||Math.hypot(...e.point.map((n,i)=>n-e.caster.xy[i]))<=30+1e-8)&&(!e.concentration||e.caster.actor.con===e.spell&&e.caster.actor.hp>0&&!e.caster.actor.dead&&!e.caster.actor.incapacitated&&!e.caster.actor.special?.incapacitated);}
 function expire(){for(let i=effects.length-1;i>=0;i--)if(!live(effects[i])){const e=effects.splice(i,1)[0];if(e.concentration&&e.caster.actor.con===e.spell)e.caster.actor.con='';note({action:'effect-ended',spell:e.spell,effectId:e.id,caster:e.caster.id,at:clock()});}}
 function current(spell){return effects.filter(e=>e.spell===spell&&live(e));}
 function end(e,reason){const i=effects.indexOf(e);if(i>=0){effects.splice(i,1);if(e.concentration&&e.caster.actor.con===e.spell)e.caster.actor.con='';note({action:'effect-ended',spell:e.spell,effectId:e.id,caster:e.caster.id,reason});}}
 return {add,current,expire,end,live,all:()=>effects.slice()};
}
