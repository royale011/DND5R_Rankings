// Keep the investigation and approach fixed. Class choices are already
// locked before the first encounter. Only the rescue-phase effect is tested.
import {readFileSync,writeFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {choose,encounter,BASE} from './lily_panel.mjs'
import {completed} from './lily_window.mjs'
import {repeats,toolsOnBody} from './lily_dispatch.mjs'

export const controls=['asRecorded','Cleric','Druid','Artificer','allThree']
const tuple=(k,v,p)=>JSON.stringify([k,v,p])

export function select(raw,plan,rule){
  assert.ok(controls.includes(rule))
  const [name,v,c]=raw
  const key=plan.get(tuple(name,v,c.proof))
  if(!key || (rule!=='allThree'&&key!==rule))return c
  assert.equal(c.levels[key],5)
  assert.ok(!Object.hasOwn(c.access,'Guidance'))
  // Tools Required. Only the independently verified held thieves' tools
  // witness is admitted in this comparison.
  if(key==='Artificer' && !(c.lock?.held && c.lock?.trained))return c
  return {...c,access:{...c.access,Guidance:c.stat[key==='Artificer'?3:4]}}
}
export async function run(game,root,packet,manifest,first,stride){
  const plan=new Map(manifest.grants.map(([k,v,p,c])=>[tuple(k,v,p),c]))
  assert.equal(plan.size,manifest.grants.length)
  const by=new Map(packet.rows.filter(x=>!x[1]).map(x=>[x[0],x]))
  const schedules=JSON.parse(readFileSync(root+'/engines.json')),loaded=new Map(),out=[]
  for(let i=first;i<packet.rows.length;i+=stride){
    const hero=packet.rows[i],[prog,co]=schedules[i]
    const address=prog+'/'+co
    if(!loaded.has(address))loaded.set(address,await game.native(root+'/'+prog,root+'/'+address))
    const engine=loaded.get(address)
    for(let batch=1;batch<=2;batch++){
      const result=controls.map(()=>({safe:[0,0,0,0,0],open:[0,0,0,0,0],withGuide:0,onCheck:0,usedDice:0,short:0}))
      let n=0
      for(let rep=0;rep<repeats;rep++)for(const [j,allies]of packet.teams.entries()){
        n++
        const seed=53000000+batch*100000+1000*rep+j
        const group=[hero,...allies.map(a=>by.get(a))].map(([k,v,role,options],z)=>
          [k,v,toolsOnBody(choose([k,v,role,options],seed,z),engine)])
        const choices=controls.map(arm=>group.map(x=>select(x,plan,arm)))
        let captured
        const q=game.journey(engine,choices[0],seed,'paired',game.CONDITIONAL,c=>{captured=c})
        if(!q.started&&(!q.departed || !q.local || q.down || q.dead))continue
        const {hand,site,postAt,paid}=captured
        if(!q.started)assert.equal(site.now,postAt+726)
        const memo=new Map()
        for(const [index,cards]of choices.entries()){
          const r=result[index]
          const mask=cards.reduce((m,c,j)=>m|((Object.hasOwn(c.access,'Guidance')&&hand[j].hp>0&&!hand[j].cursed?1:0)<<j),0)
          r.withGuide+=Number(mask!==0)
          // On this older action-by-action comparison each casting is
          // released. Keep the exact set of available casters as the key.
          if(!memo.has(mask)){
            if(q.started){
              const y=index===0?paid:encounter(cards,hand,site,seed,'later')
              if(!index)assert.equal(y.day.rescued,q.recovered)
              memo.set(mask,[y.day.rescued,y.beforeLong?.used??y.spent])
            }else{
              const y=encounter(cards,hand,{...BASE,now:postAt+126},seed,'available',true)
              memo.set(mask,[completed(y.trace,postAt,300).equal/3,null])
            }
          }
          const [a,p]=memo.get(mask)
          assert.ok(Number.isInteger(a)&&a>=0&&a<=4)
          r[q.started?'safe':'open'][a]++
          if(p){
            r.short+=p.short
            r.usedDice+=p.hd
            r.onCheck+=p.tried
          }
        }
      }
      out.push({i,id:hero.slice(0,3),batch,n,result})
    }
  }
  return out
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [base,people,hook,plan,to,first,stride]=process.argv.slice(2)
  const read=a=>JSON.parse(readFileSync(a))
  writeFileSync(to,JSON.stringify(await run(await import(pathToFileURL(hook)),base,read(people),read(plan),+first,+stride)),{flag:'wx'})
}
