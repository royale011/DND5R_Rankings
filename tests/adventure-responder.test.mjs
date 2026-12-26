import test from 'node:test';
import assert from 'node:assert/strict';
import {dispatch,posts,home,clock,pathTo,cost,link,sight} from '../strength/adventure/responder_paths.mjs';

const all=Object.keys(posts).filter(k=>home(k)!=='patrol');
const roster=(policy,heard=all,grid='square',wanted=4)=>
  dispatch({policy,wanted,heard,grid,available:all});

test('Signal limits the actual candidates, no automatic substitute',()=>{
  assert.deepEqual(roster('call').map(x=>x.id),['pool-b','guard-a','den-goblin-1','pool-a']);
  assert.deepEqual(roster('listen',[]),[]);
  assert.deepEqual(roster('listen',['pool-b','guard-b']).map(x=>x.id),['pool-b']);
  assert.deepEqual(roster('avoid').map(x=>x.id),['pool-b','pool-a','courier','guard-a']);
  assert.throws(()=>roster('call',all,'square',5));
});

test('A policy can choose only paid routes from unique original posts',()=>{
  for(const policy of ['call','barracks','listen','pools','avoid','delay']){
    for(const grid of ['square','alternating']){
      for(let wanted=1;wanted<=4;wanted++){
        const team=roster(policy,all,grid,wanted);
        assert.equal(team.length,wanted);
        assert.equal(new Set(team.map(t=>String(t.path.at(-1)))).size,wanted);
        for(const {id,path} of team){
          assert.deepEqual(path[0],posts[id]);
          assert.notEqual(home(id),'patrol');
          let spent=0,phase=0,turn=1;
          for(let j=1;j<path.length;j++){
            let fee=cost(grid,path[j-1],path[j],phase);
            if(spent+fee.feet>60){
              turn++;spent=0;fee=cost(grid,path[j-1],path[j],0);
            }
            assert.ok(fee.feet>0);
            spent+=fee.feet;phase=fee.phase;
          }
          assert.ok(turn<=2&&spent<=60);
        }
      }
    }
  }
});

test('The chimney is a full climb even when map symbols are two squares apart',()=>{
  for(const grid of ['square','alternating']){
    const lane=pathTo('guard-a',-1);
    assert.equal(cost(grid,...lane.slice(-2),0).feet,60);
    assert.equal(cost(grid,[8,6],[7,5],1).feet,grid==='square'?10:15);
    assert.equal(cost(grid,[8,6],[7,5],0).feet,10);
    assert.throws(()=>cost(grid,[21,6],[11,8],0));
  }
});

test('Stream bend separates a possible approach from line of sight',()=>{
  assert.ok(link([11,10],[11,11]));
  assert.ok(!link([11,10],[12,12]));
  assert.ok(!sight([11,8],[9,13],true));
  assert.ok(sight([11,8],[11,11],true));
  assert.ok(!sight([11,8],[11,11],false));
});

test('Inserting the entire roster never pushes old seats back',()=>{
  for(let offset=0;offset<=9;offset++){
    const time=clock(),old=Array.from({length:9},(_,i)=>i);
    const order=old.slice();order.splice(offset,0,...Array.from({length:14},(_,i)=>i+19));
    for(const round of [1,2]){
      const ticks=order.map(index=>time({index,count:23,round}));
      assert.deepEqual(ticks.filter((t,i)=>order[i]<19),old);
    }
  }
});
