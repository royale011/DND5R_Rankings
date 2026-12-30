import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {choose,encounter} from './lily_panel.mjs'
import {toolsOnBody,repeats} from './lily_dispatch.mjs'
import {completed} from './lily_window.mjs'
import {select} from './lily_tricks.mjs'
import {empower} from './lily_pacing.mjs'

const arms=['initial','seek','advise','disclose','quiet','seekTools','adviseTools','discloseTools','privateTools']
export async function simulate(game,room,root,packet,contract,indices){
  const by=new Map(packet.rows.filter(x=>!x[1]).map(x=>[x[0],x]))
  const plan=new Map(contract.grants.map(([k,v,p,c])=>[JSON.stringify([k,v,p]),c]))
  const schedules=JSON.parse(readFileSync(root+'/engines.json')),loaded=new Map(),out=[]
  for(const i of indices){
    const hero=packet.rows[i], [prog,co]=schedules[i]
    const address=prog+'/'+co
    if(!loaded.has(address))loaded.set(address,await game.native(root+'/'+prog,root+'/'+address))
    const engine=loaded.get(address)
    for(let batch=1;batch<=2;batch++){
      const result=Object.fromEntries(arms.map(tag=>[tag,{n:0,met:0,lead:0,contact:0,retry:0,agreement:0,limited:0,solo:0,soloSafe4:0,soloOpen4:0,tools:0,entered:0,spent:0,
             safe:[0,0,0,0,0],open:[0,0,0,0,0],waiting:0}]))
      for(let rep=0;rep<repeats;rep++)for(const [t,trio]of packet.teams.entries()){
        const seed=53000000+batch*100000+1000*rep+t
        const group=[hero,...trio.map(a=>by.get(a))].map(([k,v,role,options],z)=>
          [k,v,toolsOnBody(choose([k,v,role,options],seed,z),engine)])
        const base=group.map(e=>e[2])
        const assigned=group.map(e=>select(e,plan,'allThree'))
        const cards=empower(assigned,engine,'cooperate')
        function run(tag){
          let caught
          const condition={...game.CONDITIONAL,revisit:tag,search:true,privacy:true,consent:true,bargain:true,independent:true}
          const result=game.journey(engine,base,seed,'paired',condition,s=>{caught=s})
          const q=result.intro
          assert.equal(q.cost,38)
          const record={q,stage:'waiting',count:0}
          if(result.started){
            const y=encounter(assigned,caught.hand,caught.site,seed,'later')
            record.stage='safe'
            record.count=y.day.rescued
          }else if(result.departed && result.local && !result.down && !result.dead){
            const {postAt,hand}=caught
            const y=room.encounter(cards,hand,{...room.BASE,now:postAt+126},seed,'available',true)
            record.stage='open'
            record.count=completed(y.trace,postAt,300).equal/3
          }
          // In either approach without Ilmar's full account no fourth corroborating witness has been
          // established. Only read the prefix concerning the first three.
          record.fourth=!!(q.solo||q.helperOnly)&&record.count===4
          if(q.solo||q.helperOnly)record.count=Math.min(record.count,3)
          return record
        }
        const prior=run('initial')
        for(const tag of arms){
          const {q,stage,count,fourth}=tag==='initial'||prior.q.first?prior:run(tag)
          const z=result[tag]
          z.n++
          z.met+=q.first
          z.lead+=q.found
          z.contact+=q.clue
          z.retry+=q.retried
          z.agreement+=q.ilmar
          z.limited+=q.helperOnly
          z.solo+=Number(q.solo&&q.entered)
          if(fourth)z[stage==="safe"?"soloSafe4":"soloOpen4"]++
          z.tools+=Number(q.usingTools??0)
          z.entered+=q.entered
          z.spent+=q.at-prior.q.at
          if(stage==='waiting')z.waiting++
          else z[stage][count]++
          if(q.solo && q.entered)assert.ok(q.usingTools && !q.ilmar)
        }
      }
      out.push({i,id:hero.slice(0,3),batch,n:4576,result})
    }
  }
  return out
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [base,people,hook,room,plan,to,ids]=process.argv.slice(2)
  const read=f=>JSON.parse(readFileSync(f))
  writeFileSync(to,JSON.stringify(await simulate(await import(pathToFileURL(hook)),await import(pathToFileURL(room)),base,read(people),read(plan),JSON.parse(ids))),{flag:'wx'})
}
