import {test} from 'node:test'
import assert from 'node:assert/strict'
import {assignment} from '../strength/adventure/lily_swap.mjs'

test("a locked Druid choice does not change after the last level",()=>{
  const trio=['Druid','Rogue','Barbarian']
  assert.deepEqual(assignment(trio,'with'),[false,false,false])
  assert.deepEqual(assignment(trio,'late'),[false,false,false])
  assert.deepEqual(assignment(trio,'early'),[true,false,false])
})
test("the artificer can still react at the witnessed long rest",()=>{
  const trio=['Druid','Artificer','Rogue']
  assert.deepEqual(assignment(trio,'late'),[false,true,false])
  assert.deepEqual(assignment(trio,'early'),[true,false,false])
  assert.deepEqual(assignment(['Cleric','Artificer','Druid'],'late'),[true,false,false])
  assert.throws(()=>assignment(['Druid','Druid','Artificer'],'early'))
})
