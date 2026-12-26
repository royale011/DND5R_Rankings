// Same cold cohort, only after the fourth portrait has actually been destroyed.
// Never equip a team with information from a future patrol or a different branch.
import { readFileSync, writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'
import { choose } from './lily_panel.mjs'
import { toolsOnBody, repeats } from './lily_dispatch.mjs'
import { CONDITIONAL, journey, native } from './lily_engagement.mjs'

export function status(hand,team){
  assert.equal(hand.length,4)
  return hand.map((a,i)=>{
    const c=team[i]
    assert.equal(a.proof,c.proof)
    if(a.status==='dead'){assert.equal(a.hp,0);return null}
    // The existing recovery trial only pulls when the backlash cannot KO
    // the actor. No one is newly incapacitated in its confirmed-safe phase.
    assert.ok(a.hp>0)
    return [c.skill[0],Number(c.trained.includes("Athletics")),Number(Object.hasOwn(c.access,"Guidance"))]
  }).filter(Boolean).sort((a,b)=>b[0]-a[0]||b[1]-a[1]||b[2]-a[2])
}

export async function report(root,packet,offset,stride){
  const plans=JSON.parse(readFileSync(root+'/engines.json'))
  const by=new Map(packet.rows.filter(x=>!x[1]).map(x=>[x[0],x]))
  const out=[],loaded=new Map()
  for(let i=offset;i<packet.rows.length;i+=stride){
    const hero=packet.rows[i], [program,co]=plans[i]
    const variant=program+'/'+co
    if(!loaded.has(variant))loaded.set(variant,await native(root+'/'+program,root+'/'+variant))
    const engine=loaded.get(variant)
    for(let b=1;b<=2;b++){
      const histogram=new Map(), masks=[0,0,0,0,0]
      let paidSeconds=0,n=0
      for(let rep=0;rep<repeats;rep++){
        for(const [t,trio] of packet.teams.entries()){
          n++
          const seed=53000000+b*100000+1000*rep+t
          const team=[hero,...trio.map(k=>by.get(k))].map((row,j)=>toolsOnBody(choose(row,seed,j),engine))
          let captured
          const v=journey(engine,team,seed,'paired',CONDITIONAL,(bundle)=>{captured=bundle})
          if(!v.started)continue
          masks[v.recovered]++
          if(v.recovered!==4)continue
          const {hand,site,paid}=captured
          assert.equal(paid.day.all,1)
          assert.equal(paid.spent.long,0)
          assert.ok(paid.at>=site.now)
          paidSeconds+=paid.at-site.now
          const group=status(hand,team)
          assert.ok(group.length>0)
          const tag=JSON.stringify(group)
          histogram.set(tag,(histogram.get(tag)??0)+1)
        }
      }
      out.push({i,id:hero.slice(0,3),b,masks,paidSeconds,n,states:[...histogram].map(([k,v])=>[JSON.parse(k),v])})
    }
  }
  return out
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const [root,party,out,a,b]=process.argv.slice(2)
  writeFileSync(out,JSON.stringify(await report(root,JSON.parse(readFileSync(party)),+a,+b)),{flag:'wx'})
}
