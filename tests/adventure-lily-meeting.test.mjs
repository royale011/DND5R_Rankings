import {test} from 'node:test'
import assert from 'node:assert/strict'
import {fresh} from '../strength/adventure/lily_witness.mjs'

function scene(patch={},checks=[18,5,6],out={ilmar:0,heard:1}){
  const h={revisit:'privateTools',search:true,privacy:true,consent:true,bargain:true,
    daylight:true,distraction:true,split:true,independent:true,...patch}
  const keys=[]
  const agent={id:'0',hp:9,card:{skill:Array(13).fill(0),trained:[],silver:false}}
  const c={actors:[agent],spent:0,spend(n){this.spent+=n;return true},note(){},
    roll(key){keys.push(key);return checks.shift()}}
  const use=fresh(c,out,h,()=>{throw Error('unexpected normal attempt')})
  return {use,...out,spent:c.spent,keys}
}
test('neither a private identity nor a new check is available from meeting the keeper alone',()=>{
  const fail=scene({search:false})
  assert.equal(fail.keys.length,0)
  assert.equal(fail.helperOnly,0)
  assert.equal(fail.solo,1)
  for(const patch of [{privacy:false},{consent:false}]){
    const q=scene(patch)
    assert.equal(q.found,1)
    assert.equal(q.clue,0)
    assert.equal(q.ilmar,0)
    assert.equal(q.keys.length,1)
  }
  const absent=scene({independent:false},[],{ilmar:0,heard:0})
  assert.equal(absent.use,false)
  assert.equal(absent.keys.length,0)
})

test('a limited offer does not answer the identity check',()=>{
  const cautious=scene()
  assert.ok(cautious.use && cautious.helperOnly && !cautious.ilmar && !cautious.solo)
  assert.equal(cautious.keys.length,3)
  assert.equal(cautious.spent,246)
  const full=scene({},[16,9,17])
  assert.ok(full.ilmar&&!full.helperOnly&&full.use)
  const regular=scene({revisit:'adviseTools'})
  assert.ok(regular.solo && !regular.helperOnly && !regular.ilmar)
  const pass=scene({revisit:'discloseTools'})
  assert.ok(pass.ilmar&&pass.use&&pass.clue)
  assert.equal(pass.spent,cautious.spent)
  assert.equal(pass.keys.length,1)
})

test('a commitment, a safe window and the opportunity for tools must be real',()=>{
  for(const fields of [{daylight:false},{split:false},{bargain:false},{distraction:false}]){
    const q=scene({...fields,independent:false})
    assert.ok(!q.use && !q.helperOnly)
  }
  const before=scene({},[],{ilmar:1,heard:1})
  assert.equal(before.keys.length,0)
  assert.ok(before.use)
})
