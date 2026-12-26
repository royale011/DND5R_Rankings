import assert from 'node:assert/strict'
import {test} from 'node:test'
import {select} from '../strength/adventure/lily_tricks.mjs'
import {status} from '../strength/adventure/lily_shrine.mjs'

test("a matched selection is needed on the actual branch; a marker cannot supply a spell",()=>{
  const card={access:{},proof:"a",levels:{Cleric:5},stat:[-1,2,2,1,4,0],taskPermissions:{guidance:true}}
  const plan=new Map([[JSON.stringify(["Cleric","","a"]),"Cleric"]])
  for(const k of ["Druid","Artificer","asRecorded"])assert.equal(select(["Cleric","",card],plan,k),card)
  assert.equal(select(["Cleric","other",card],plan,"allThree"),card)
  assert.equal(select(["Cleric","",card],plan,"allThree").access.Guidance,4)
  assert.deepEqual(card.access,{})
})

test("the artificer still must have the tool",()=>{
  const card={access:{},proof:"b",levels:{Artificer:5},stat:[-1,2,3,4,0,0],lock:{held:true,trained:true}}
  const plan=new Map([[JSON.stringify(["Artificer","","b"]),"Artificer"]])
  assert.equal(select(["Artificer","",card],plan,"allThree").access.Guidance,4)
  for(const key of ["held","trained"]){
    const p={...card,lock:{...card.lock,[key]:false}}
    assert.equal(select(["Artificer","",p],plan,"Artificer"),p)
  }
})

test("dead members cannot assist at the shrine",()=>{
  const hand=Array.from({length:4},(_,i)=>({proof:i,hp:i?1:0,status:i?"active":"dead"}))
  const cards=hand.map(x=>({proof:x.proof,access:{},skill:[x.proof],trained:["Athletics"]}))
  assert.deepEqual(status(hand,cards),[[3,1,0],[2,1,0],[1,1,0]])
  assert.throws(()=>status(hand,cards.reverse()))
})
