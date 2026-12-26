import {test} from 'node:test'
import assert from 'node:assert/strict'
import {assign} from '../strength/adventure/lily_support.mjs'
import {prepareGuidance} from '../strength/adventure/lily_focus.mjs'

const person=(id,cast,trained)=>({id,card:{access:cast?{Guidance:3}:{},trained:trained?['Athletics']:[],guidanceMode:'cooperate'}})
test("a helper is not consumed twice",()=>{
  const a=person(0,true,true),b=person(1,true,true),c=person(2,true,false)
  const crew=[a,b,c],who=assign(crew,a,{},0)
  assert.equal(who.owner,c)
  assert.equal(who.workers[1],b)
  assert.deepEqual(crew,[a,b,c])
  const room={guidance:{caster:0,target:0,expiry:60}}
  assert.equal(assign(crew,a,room,30).owner,a)
  assert.equal(assign(crew,a,room,54).owner,c)
  assert.equal(assign(crew,b,room,12).owner,c)
})

test("a second athlete can take over Help from the only caster",()=>{
  const a=person(0,false,false),b=person(1,true,true),c=person(2,false,true)
  for(const crew of [[a,b],[a,b,c]]){
    const s={now:0,limit:60,note(){},spend(time){this.now+=time}}
    const q=assign(crew,a,{},0)
    assert.equal(q.owner,b)
    assert.ok(prepareGuidance(s,{},q.owner,a,q.workers))
    assert.equal(s.now,crew.length===2?6:0)
  }
  assert.equal(assign([a,c],a,{},0).owner,undefined)
})
