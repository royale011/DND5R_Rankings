// Real first Magic Missile / Magmin burst witness; controlled initial patient state.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const [dir,mode]=process.argv.slice(2),load=p=>import(pathToFileURL(path.join(dir,p))),adv=n=>load(`adventure/${n}.mjs`);
const read=p=>JSON.parse(fs.readFileSync(path.join(dir,p))),hash=p=>createHash('sha256').update(fs.readFileSync(path.join(dir,p))).digest('hex');
const report={mode,address:path.basename(dir)},life=a=>({hp:a.hp,temp:a.temp,stable:a.stable,successes:a.successes,failures:a.failures,dead:a.dead});
const stable=(a,temp=0)=>Object.assign(a,{hp:0,temp,stable:true,successes:0,failures:0,dead:false,prone:true});
const packet=read('packet.json'),trial=path.dirname(packet.nativePath);
const {Actor}=await adv('native-battle');
function identity(h){for(const [i,m] of h.party.actors.entries()){assert(m.actor instanceof Actor);assert.equal(h.day.party[i],m.actor);assert(h.session.ownsActorIO(m.id,m.io));}}
function files(paths){return Object.fromEntries(paths.map(p=>[p,hash(p)]));}
assert.equal(mode,'2A');

 const {openGiants}=await adv('giants');const t=openGiants({seed:1});identity(t);const g=t.referee.registry,pc=g.pcs[1],a=pc.actor,w=t.party.actors[0].actor;assert.equal(t.day.party[1],a);
 const b=[...w.slots];report.initial={patient:life(a),xy:[...pc.xy],wizard:[...g.pcs[0].xy]};stable(a,100);pc.xy=[-40,35];g.pcs[0].xy=[-10,10];t.player.order('wizard',{target:'magmin-1'});t.player.enter();while(t.player.inCombat()&&t.player.now()<6&&!g.history.some(e=>e.action==='Death Burst'&&e.id==='magmin-1'))t.player.wait(t.player.now()+1);
 const event=(action,ok)=>g.history.find(q=>q.action===action&&ok(q));const cast=event('Magic Missile',q=>q.target==='magmin-1'),burst=event('Death Burst',q=>q.id==='magmin-1'),save=event('Death Burst save',q=>q.id==='cleric'&&q.origin==='magmin-1'),hit=event('damage',q=>q.id==='cleric'&&q.cause==='magmin-1');assert(cast&&burst&&save&&hit);assert.deepEqual(save.faces,[]);assert(save.automaticFailure&&!save.passed&&burst.raw===hit.amount&&hit.amount>0);assert(!hit.after.stable&&!hit.after.dead&&hit.after.failures===1&&hit.after.temp===100-hit.amount);assert.equal(w.slots[cast.rank-1],b[cast.rank-1]-1);assert.deepEqual(t.result().coverage.executionFaults,[]);
 Object.assign(report,{cast,burst,save,hit,before:b,after:[...w.slots],artifacts:files(['adventure/giants.mjs','adventure/giants_turns.mjs'])});

console.log(JSON.stringify(report));
