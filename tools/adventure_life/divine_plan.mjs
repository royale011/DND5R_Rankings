// Decide from the currently visible health, observed incoming blows and available legal actions.
// No seeds, archive conditions, cooldown weights, boss HP, score or future turns enter here.
import assert from "node:assert/strict";
export function choose(view){
 const {allies,offered,main,immediate,groupHarm,incoming,retreat,held}=view;
 const able=allies.filter(a=>!a.dead), wounded=able.filter(a=>a.hp<a.max);
 const down=wounded.filter(a=>!a.hp);
 const low=wounded.filter(a=>a.hp*2<=a.max);
 const deficit=wounded.reduce((n,a)=>n+a.max-a.hp,0);
 const pool=low.reduce((n,a)=>n+Math.max(0,Math.floor(a.max/2)-a.hp),0);
 const reactionRisk=!!view.hostileReactionWitnessed;
 const near=low.filter(a=>a.near);
 const order=(a,b)=>Number(a.hp!==0)-Number(b.hp!==0)||Number(a.stable)-Number(b.stable)||a.hp/a.max-b.hp/b.max||a.position-b.position||a.id-b.id;
 const first=wounded.slice().sort(order)[0];
 const has=(spell,via='slot')=>offered.some(([s,r])=>s===spell&&via===r);
 const cast=(name,via='slot',reason='')=>{assert.ok(has(name,via));return {via,name,reason,target:first?.id??null}};
 const pass={via:'hold',reason:'keep choices open'};
 if(!main)return pass;
 const mass=has('Mass Heal'),preserve=has("Preserve Life","channel");
 if(!immediate&&!down.some(a=>!a.stable))return pass;
 if(down.length>=2&&preserve&&near.filter(a=>!a.hp).length>=2)
   return cast('Preserve Life','channel','restore multiple turns without casting');
 if(reactionRisk&&near.length&&preserve&&pool>=20)
     return cast('Preserve Life','channel','observed countermagic, multiple or severe injuries');
 if(reactionRisk&&has('Divine Spark','channel')){
    const patient=near.filter(a=>a.id!==view.owner).sort(order)[0];
    // If using a slot would be risky, an uncounterable heal can be enough
    // to restore a turn. Do not displace a mass rescue with a single heal.
    if(patient && (down.length===1&&!patient.hp || !down.length&&deficit<240))
       return {...cast('Divine Spark','channel','observed counterspell, an ally needs help'),target:patient.id};
 }
 if(mass&&(deficit>=240||down.length>=2))return cast('Mass Heal','slot','many casualties');
 if(preserve&&near.length&&(pool>=70||down.length&&reactionRisk))
    return cast('Preserve Life','channel','bloodied allies in reach');
 if(down.length&&first){
    if(has('Heal'))return cast('Heal','slot','return a fallen ally with staying power');
    if(has('Healing Word'))return cast('Healing Word','slot','return an ally at range');
    if(first.near&&first.id!==view.owner&&has('Divine Spark','channel'))return cast('Divine Spark','channel','assist one ally');
    if(has('Mass Cure Wounds','intervention'))return cast('Mass Cure Wounds','intervention','no ordinary rescue available');
    if(has('Heal','grand'))return cast('Heal','grand','last timely rescue');
 }
 if(!immediate)return pass;
 if(wounded.length>=3&&deficit>=90){
    if(has('Mass Cure Wounds'))return cast('Mass Cure Wounds','slot','group injury');
    if(!reactionRisk&&has('Mass Cure Wounds','intervention'))return cast('Mass Cure Wounds','intervention','unprepared prayer, several injuries');
 }
 if(low.length&&has('Heal'))return cast('Heal','slot','restore a bloodied ally');
 if(first&&first.id!==view.owner&&first.near&&first.hp*2<=first.max&&has("Divine Spark","channel"))
   return cast("Divine Spark","channel","limited recovery");
 // Only after an actual, costly group attack. Don't replace temporary HP with an equal or smaller pool.
 const exposed=able.filter(a=>a.hp>0&&!a.temp);
 if(!reactionRisk&&!retreat&&groupHarm>=3&&incoming>=80&&exposed.length>=3&&!down.length){
    if(has("Power Word Fortify"))return cast("Power Word Fortify","slot","repeat area danger");
    if(has("Power Word Fortify","grand")&&!held)
       return cast("Power Word Fortify","grand","observed severe area danger, impending final stand");
 }
 if(reactionRisk&&has('Divine Spark','channel')){
    const patient=wounded.filter(a=>a.near&&a.id!==view.owner&&a.max-a.hp>=20).sort(order)[0];
    if(patient)return {...cast('Divine Spark','channel','observed reaction, assist without a spell'),target:patient.id};
 }
 if(!view.blessed&&has("Bless"))return cast("Bless","slot","help the line");
 return pass;
}
