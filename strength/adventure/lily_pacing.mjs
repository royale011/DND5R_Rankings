// Hold quiet-stage observations fixed while changing only casting cadence.
import {readFileSync,writeFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {select} from './lily_tricks.mjs'
import {choose} from './lily_panel.mjs'
import {completed} from './lily_window.mjs'
import {repeats,toolsOnBody} from './lily_dispatch.mjs'

export function empower(team,engine,mode){
  return team.map(c=>{
    if(!Object.hasOwn(c.access,'Guidance'))return c
    const save=engine.actors[c.proof].save[2]
    assert.ok(Number.isInteger(save))
    return {...c,guideSave:save,guidanceMode:mode}
  })
}

export async function play(game,room,root,packet,contract,indices){
  const plan=new Map(contract.grants.map(([k,v,p,c])=>[JSON.stringify([k,v,p]),c]))
  const by=new Map(packet.rows.filter(x=>!x[1]).map(x=>[x[0],x]))
  const schedules=JSON.parse(readFileSync(root+'/engines.json')),loaded=new Map(),out=[]
  for(const i of indices){
    const hero=packet.rows[i],[prog,co]=schedules[i]
    const address=prog+'/'+co
    if(!loaded.has(address))loaded.set(address,await game.native(root+'/'+prog,root+'/'+address))
    const engine=loaded.get(address)
    for(let batch=1;batch<=2;batch++){
      const branches=['asRecorded','allThree'].flatMap(name=>['repeat','sustain','cooperate'].map(mode=>({name,mode,hist:[0,0,0,0,0],checks:0,cast:0,retained:0,saves:0,broken:0})))
      let n=0
      for(let rep=0;rep<repeats;rep++)for(const [j,allies]of packet.teams.entries()){
        n++
        const seed=53000000+batch*100000+1000*rep+j
        const group=[hero,...allies.map(a=>by.get(a))].map(([k,v,role,options],z)=>
          [k,v,toolsOnBody(choose([k,v,role,options],seed,z),engine)])
        const teams=Object.fromEntries(['asRecorded','allThree'].map(key=>[key,group.map(e=>select(e,plan,key))]))
        let recorded
        const q=game.journey(engine,teams.asRecorded,seed,'paired',game.CONDITIONAL,t=>{recorded=t})
        if(q.started||!q.departed||!q.local||q.down||q.dead)continue
        const {postAt,hand}=recorded
        for(const b of branches){
          // No change to action costs before the friends reach the portraits.
          const cards=empower(teams[b.name],engine,b.mode==='repeat'?undefined:b.mode)
          const result=room.encounter(cards,hand,{...room.BASE,now:postAt+126},seed,'available',true)
          b.hist[completed(result.trace,postAt,300).equal/3]++
          for(const [when,kind,actor,dc,check] of result.trace){
            if(when>=postAt+300 || kind==='short-rest'||kind==='long-rest')break
            if(kind==='guidance')b.cast++
            if(kind==='already-guided')b.retained++
            if(kind==='backlash'||kind==='destroy')b.checks++
            if(kind==='concentration'){
              b.saves++
              if(check<dc)b.broken++
            }
          }
        }
      }
      out.push({i,id:hero.slice(0,3),batch,n,branches})
    }
  }
  return out
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [base,people,hook,room,plan,to,ids]=process.argv.slice(2)
  const read=a=>JSON.parse(readFileSync(a))
  writeFileSync(to,JSON.stringify(await play(await import(pathToFileURL(hook)),await import(pathToFileURL(room)),base,read(people),read(plan),JSON.parse(ids))),{flag:'wx'})
}
