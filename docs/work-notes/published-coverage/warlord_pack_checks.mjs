/* Source-316 checks using the same 20 paid participant sets as the encounter jobs. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import {pathToFileURL} from 'node:url';

const root=path.resolve(process.argv[2]??'tmp/published-coverage/warlord-pack-316-current');
const rules=await import(pathToFileURL(path.join(root,'engine/published-coverage/warlord_pack_actions.mjs')));
const source=await import(pathToFileURL(path.join(root,'engine/published-coverage/warlord_runtime.mjs')));
const sheets=new Map();
function options(level,presence){
  if(!sheets.has(level))sheets.set(level,JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,`level-${level}.json.gz`)))));
  const data=sheets.get(level),key=Object.keys(data.families).find(k=>k.startsWith('Warlord/'+presence+"'s Presence/")&&!k.includes(' ['));
  return data.families[key][0][0].map(([[id],weight])=>[data.profiles[id],weight]);
}
function actor(p){return {p,hp:p.hp||30,special:{ownerTurns:0},spent:0,react:true,used:new Set(),w:{spells:{Frighten:{conc:true}}}};}
let checked=0;
function same(a,b){assert.deepEqual(a,b);checked++;}
for(let l=1;l<=20;l++){
  for(const presence of ['Chieftain','Commander','Dancer','Dreadlord','Noble','Packleader','Paragon','Tactician']){
    const rows=options(l,presence);
    const martial=['Chieftain','Commander','Noble','Packleader','Paragon'].includes(presence)&&l>=3;
    same(rows.every(([p])=>p.publication.weapon[1].name===(martial?'Rapier':'Dagger')),true);
    same(rows.reduce((total,[p,w])=>total+(p.publication.warlordPack.feat==='Tactical Combatant'?w:0),0),l>=4?3/32:0);
    same(rows.some(([p])=>p.publication.warlordPack.kit==='shield'),l>=3&&['Chieftain','Commander','Paragon'].includes(presence));
  }
}
const pick=feat=>actor(options(7,'Commander').find(([p])=>p.publication.warlordPack.feat===feat)[0]);
const member=()=>actor({cls:'Guard',stat:[3,2,1,0,0,0],pb:2});
const giver=pick('Tactical Combatant'),left=member(),right=member(),enemy={hp:30,m:{ac:22}};
const party=[giver,left,right],ctx={members:[0,1,2],preview:p=>p===giver.p?2.0:2.475};
const day={party,combatReach:15};
same(rules.attackHelp(day,0,enemy,false,ctx),false);
same(rules.attackHelp(day,0,enemy,true,{...ctx,preview:()=>8}),false);
same(rules.attackHelp(day,0,enemy,true,ctx),true);
same(rules.attackHelp(day,0,enemy,true,ctx),false);
same(rules.firstRoll(left,enemy),1);same(rules.firstRoll(left,enemy),0);
giver.special.ownerTurns++;same(rules.firstRoll(right,enemy),0);
const hand=pick('Helping Hand'),companion=member();
same(rules.leavingReach(hand,companion,{distance:10,needs:35,walk:30}),0);
same(rules.arrival(hand,[{speed:30,distance:0,willing:true},{speed:30,distance:10,willing:true}],[],35),.5);
same(hand.react,false);same(hand.spent,1);
hand.react=true;same(rules.getDown(hand,companion,{ability:'dex',distance:5}),null);
same(rules.getDown(hand,companion,{ability:'dex',distance:5,edgeDistance:5}),'outside');
hand.react=true;same(rules.getDown(hand,companion,{ability:'dex',distance:5,targeted:true}),'interpose');
const sync=pick('Synchronized Combatant');
same(rules.synchronized(sync,{moveLeft:30,exitClear:true}),false);
same(rules.synchronized(sync,{moveLeft:5,attackFromGiverSquare:true,exitClear:true}),false);
same(rules.synchronized(sync,{moveLeft:10,attackFromGiverSquare:true,exitClear:true}),true);
same(source.offerCast(actor(options(6,'Dreadlord')[0][0]),'Frighten'),null);
const dread=actor(options(7,'Dreadlord')[0][0]),cost=source.offerCast(dread,'Frighten',2);
same(cost.slice(0,3),['ktWarlordLeadershipSpell',2,2]);same(source.payCast(dread,'Frighten',cost),true);
same(dread.con,'Frighten');same(source.offerCast(dread,'Frighten',1),null);
console.log(checked+' paid-card and action regressions passed');
