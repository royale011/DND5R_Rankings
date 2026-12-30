import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';

const {openGiants,playGiants,ids}=await import(pathToFileURL(process.argv[2]+'/adventure/giants.mjs'));
const events=(t,action)=>t.referee.registry.history.filter(e=>e.action===action);
const local=(t,id)=>t.player.view(id).observation.visible.local;
const turns=(t,row)=>t.session.audit().filter(e=>e.type==='native-step'&&e.boundary?.kind==='turn'&&e.boundary.index===16+t.referee.registry.rows.indexOf(row));
const payments=(t,id)=>t.session.audit().filter(e=>e.adapterId==='giants-source'&&e.actorId===id&&e.payment);
const clean=t=>assert.deepEqual(t.result().coverage.executionFaults,[]);
const square=(a,b)=>Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));

// Declared local boundary: separate the test street from other active bodies,
// leave the southern evacuation group in place, keep every original identity.
function street(seed=1,riderRules='continue'){
 const t=openGiants({seed,riderRules}),g=t.referee.registry,m=g.byId.get('axe-1'),r=g.byId.get('orc-1');
 for(const b of g.rows)if(b!==m&&b!==r&&!(b.job==='civilian'&&b.group==='south')){
  b.xy[0]+=700;if(b.id==='ghelryn')b.xy[1]=0;
 }
 for(const id of ids)t.player.order(id,{main:'wait'});
 return {t,g,m,r};
}
function saddle(r,m,xy){r.xy=[...xy];m.xy=xy.map(n=>n+2.5);}
function paidLoss(who,seed=1,mode='continue'){
 const s=street(seed,mode);saddle(s.r,s.m,[15,-80]);
 s.g.byId.get(who).actor.hp=1; // Existing wound, not a new damage effect.
 s.t.player.order('wizard',{main:'auto',target:who});
 return s;
}
function verifyLanding(p,centre){
 // Independent perimeter check: a Large 2x2 occupies centers ±2.5;
 // the one-cell-wide outer ring of centers has max offset 7.5.
 assert.equal(square(p,centre),7.5);
 for(let k=0;k<2;k++)assert([-7.5,-2.5,2.5,7.5].includes(p[k]-centre[k]));
}

test('same paid mount kill: the old stop prevents real arrivals; continuing orc can still hit a defender',()=>{
 const control=paidLoss('axe-1',1,'baseline'),s=paidLoss('axe-1'),{t,g,r,m}=s;
 const actor=r.actor,io=r.registration.io,slots=[...t.day.party[0].slots];
 playGiants(control.t,{until:12});playGiants(t,{until:12});clean(control.t);clean(t);
 const kill=x=>events(x,'damage').find(e=>e.id==='axe-1'&&e.cause==='wizard'&&e.before.hp===1);
 assert.deepEqual(kill(control.t),kill(t));assert(kill(t).after.dead);
 assert(control.t.result().coverage.material.some(q=>/Mounted rider\/mount loss/.test(q.reason)));
 assert(!t.result().coverage.material.length);
 const cast=events(t,'Magic Missile').find(e=>e.target===m.id),loss=events(t,'mount-loss')[0];
 assert.equal(t.day.party[0].slots[cast.rank-1],slots[cast.rank-1]-1);
 assert.equal(loss.at,kill(t).at);assert.equal(loss.save.modifier,1);assert.equal(loss.save.dc,10);
 assert.equal(loss.save.passed,loss.save.face+1>=10);assert.equal(loss.prone,true);verifyLanding(loss.point,m.xy);
 assert.equal(g.byId.get(r.id).actor,actor);assert.equal(g.byId.get(r.id).registration.io,io);assert.equal(r.z,0);
 const stand=events(t,'npc-stand').find(e=>e.id===r.id),hit=events(t,'damage').find(e=>e.cause===r.id&&e.id==='rogue');
 assert.equal(stand.cost,15);assert(stand.at>loss.at);assert.equal(hit.at,stand.at);assert(hit.after.hp<hit.before.hp);
 assert.equal(payments(t,r.id)[0].boundary.index,turns(t,r)[0].boundary.index);assert(!turns(t,m).length);
 assert.deepEqual(control.t.result().objectives.civilians.arrivedAlive,[]);
 assert.deepEqual(t.result().objectives.civilians.arrivedAlive,['civil-5','civil-6','civil-7','civil-8']);
 assert.equal(t.result().objectives.fragment.preserved,null);assert.equal(t.result().score,null);
});

test('a passed fall save lands upright, while rider death releases the same living mount on the next round',()=>{
 const pass=paidLoss('axe-1',3);playGiants(pass.t,{until:6});clean(pass.t);
 const high=events(pass.t,'mount-loss')[0];assert(high.save.passed);assert.equal(high.prone,false);
 assert(!events(pass.t,'npc-stand').some(e=>e.id===pass.r.id));
 const {t,g,m,r}=paidLoss('orc-1'),body=m.actor,io=m.registration.io;
 m.actor.hp=13;playGiants(t,{until:12});clean(t);
 const fall=events(t,'mount-loss')[0];assert.equal(fall.trigger,r.id);assert(fall.save.automaticFailure);
 assert.deepEqual(fall.save.faces,[]);assert.equal(r.actor.dead,true);
 assert.equal(m.actor,body);assert.equal(m.registration.io,io);assert.equal(body.hp,13);
 assert.equal(g.byId.get(m.id),m);assert.equal(m.e.order,r.e.order);
 assert.deepEqual(turns(t,m).map(e=>e.boundary.round),[2]);
 const dash=payments(t,m.id)[0];assert.equal(dash.payment.claim,'Dash');assert.equal(dash.boundary.round,2);
 assert.equal(dash.payment.timing,'native-own-turn');
 assert(!events(t,'controlled-mount').some(e=>e.id===m.id));assert(!events(t,'Beak').some(e=>e.id===m.id));
 assert.equal(t.session.position(m.id).at,t.result().state.npcs.find(n=>n.id===m.id).zone);
});

test('all twelve landing cells occupied: a paid loss is unresolved, not a free landing or a group success',()=>{
 const {t,g,m,r}=paidLoss('axe-1');
 const blockers=g.rows.filter(b=>['Orog','Magmin','Commoner'].includes(b.kind));
 let n=0;for(const x of [-7.5,-2.5,2.5,7.5])for(const y of [-7.5,-2.5,2.5,7.5])if(Math.max(Math.abs(x),Math.abs(y))===7.5){
  const b=blockers[n++];b.xy=[m.xy[0]+x,m.xy[1]+y];b.actor.incapacitated=true;
 }
 playGiants(t,{until:12});clean(t);
 assert(events(t,'Magic Missile').some(e=>e.target===m.id));assert(m.actor.dead);
 assert(events(t,'mount-loss-blocked').some(e=>e.id===r.id));assert(!events(t,'mount-loss').length);
 assert.deepEqual(r.xy,[15,-80]);assert.equal(t.result().objectives.fragment.preserved,null);
 assert.equal(t.result().coverage.localResolved,false);
});

function approach(mode='continue'){
 const s=street(1,mode);saddle(s.r,s.m,[100,55]);s.g.pcs[3].xy=[35,55];s.r.stock.javelins=0;
 return s;
}
test('one controlled move then paid dismount buys a real first-round axe attack baseline cannot make',()=>{
 const {t,g,m,r}=approach(),old=approach('baseline');
 const v=local(t,'rogue'),foe=v.foes.find(e=>e.id===r.id);
 assert.equal(foe.mountedOn,m.id);assert.equal(foe.elevation,5);
 assert(!Object.hasOwn(foe,'hp'));r.actor.hp--;assert.deepEqual(local(t,'rogue'),v);
 playGiants(t,{until:12});playGiants(old.t,{until:6});clean(t);clean(old.t);
 const landing=events(t,'dismount').find(e=>e.id===r.id);assert(landing);
 const move=events(t,'movement-budget').find(e=>e.id===m.id),walk=events(t,'movement-budget').find(e=>e.id===r.id);
 assert.equal(move.feet,50);assert.equal(move.cost,50);assert.equal(landing.at,move.at);
 const saddleAt=move.to.map(n=>n-2.5),target=g.pcs[3].xy;
 assert(square(saddleAt,target)>5,'no axe attack from the moved saddle');verifyLanding(landing.point,move.to);
 assert.equal(landing.cost,Math.floor(30/2));assert.equal(landing.remaining,15);assert.equal(walk.budget,15);
 assert.deepEqual(walk.from,landing.point);assert(walk.cost<=15);assert.equal(square(walk.to,target),5);
 const strike=events(t,'Greataxe').find(e=>e.id===r.id);assert.equal(strike.range,5);assert.equal(strike.at,landing.at);
 assert.equal(payments(t,r.id)[0].payment.claim,'printed-attack');
 assert.deepEqual(payments(t,m.id).map(e=>[e.payment.claim,e.boundary.round]),[['Disengage',1],['Dash',2]]);
 assert(!events(old.t,'Greataxe').some(e=>e.id===r.id));assert(old.r.mount===old.m.id);
 assert.equal(local(t,'rogue').foes.find(e=>e.id===r.id).mountedOn,null);
});

test('visible allied and enemy bodies at the landing side cannot become the rider’s floor',()=>{
 const {t,g,m,r}=approach(),ally=g.byId.get('orog-5'),enemy=g.pcs[1];
 ally.xy=[45,45];ally.actor.incapacitated=true;enemy.xy=[45,50];
 playGiants(t,{until:6});clean(t);
 const landing=events(t,'dismount').find(e=>e.id===r.id);assert(landing);verifyLanding(landing.point,m.xy);
 assert(square(landing.point,ally.xy)>=5);assert(square(landing.point,enemy.xy)>=5);
 assert(!events(t,'Beak').some(e=>e.id===m.id));
 assert.equal(payments(t,m.id).length,1);
});

test('far side of the saddle is not the mount’s melee distance, and its body can grant cover',()=>{
 const {t,g,r,m}=street();saddle(r,m,[0,50]);g.pcs[0].xy=[10,55];
 t.day.party[0].slots.fill(0);t.player.order('wizard',{main:'auto',target:r.id});
 const view=local(t,'wizard');assert.equal(view.foes.find(e=>e.id===m.id).distance,5);
 assert.equal(view.foes.find(e=>e.id===r.id).distance,10);
 playGiants(t,{until:1});clean(t);
 const attack=events(t,'Ray of Frost').find(e=>e.target===r.id);assert(attack);
 assert.equal(attack.range,10);assert.equal(attack.hits[0].cover.bonus,2);
 assert.deepEqual(attack.hits[0].cover.blockers,[m.id]);
 assert.equal(attack.hits[0].ac,15);assert.equal(payments(t,'wizard')[0].payment.claim,'Ray of Frost');
});
