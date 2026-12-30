// Independent d20 and conditional class dice. Stop as soon as a roll is not needed.
import assert from 'node:assert/strict';
assert.equal(world.window[17],1);
assert.equal(spec.level,17);
world.sceneRevision=true;
world.routes=true;
world.tryRestraint=true;
world.crewPolicy=0;
world.rite=world.extraFocus=false;
const results=[];
for(const [gear,branch] of spec.families.candidate[1].entries()){
 const ref=selected('reference',1,gear,0,17);
 for(const [choices,mass]of branch){
  const pos=form(choices,17),p=actors[pos];
  // Do not average pips or replace an active resource by a fixed bonus.
  // Diviner here cannot possibly pass even with a pre-recorded 20.
  if(p.short==='Diviner')assert(p.mod.Persuasion+20<20);
  const counts=new Map();
  function attempt(path,denominator){
    const d=new Day(world,[p,ref,ref,ref],17,17,0,'center',183);
    const a=d.party[0];
    for(const m of d.party)setup(m);
    if(a.portent)assert(a.portent.every(n=>n+p.mod.Persuasion<20));
    const take=()=>[a.wind,a.psi,a.genius,a.maneuver,a.inspire,a.schoolUses,Number(!!a.special.tacticalCheck)];
    const prior=take();
    let i=0,next;
    d.rd[0].die=n=>{
      assert([20,12,10,8,6,4].includes(n));
      if(i===path.length){next=n;throw request;}
      const k=path[i++];
      assert(k>=1&&k<=n);
      return k;
    };
    let success;
    try{ success=d.check([0],'Persuasion',20,{help:false,time:true,edge:0,job:'ferry'}); }
    catch(e){
      if(e!==request)throw e;
      assert(path.length<5);
      for(let n=1;n<=next;n++)attempt([...path,n],denominator*next);
      return;
    }
    assert.equal(i,path.length);
    const after=take(),paid=after.map((v,n)=>Number.isInteger(v)?(n>=5?v-prior[n]:prior[n]-v):0);
    const line=JSON.stringify([denominator,Number(success),paid]);
    counts.set(line,1+(counts.get(line)??0));
  }
  const request={};
  attempt([],1);
  results.push({gear,pos,mass,mod:p.mod.Persuasion,floor:p.floor.Persuasion,trained:p.trained.has('Persuasion'),counts:[...counts].map(([text,n])=>[...JSON.parse(text),n])});
 }
}
console.log(JSON.stringify(results));
