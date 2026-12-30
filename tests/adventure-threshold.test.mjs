import assert from 'node:assert/strict';
import test from 'node:test';
import { approach, defence } from '../strength/adventure/threshold_choice.mjs';

const v = { landmark:true, step:10, remaining:25, canAct:true, spent:35, used:false, inward:true };
test('keep normal initiative and make the pause at most once', () => {
  assert.equal(approach('through',v), 'continue');
  assert.equal(approach('wait',v), 'wait');
  assert.equal(approach('dodge',v), 'dodge');
  assert.equal(approach('dodge',{...v,canAct:false}), 'wait');
  for (const change of [{landmark:false},{remaining:5},{spent:0},{step:0},{used:true},{inward:false}])
    assert.equal(approach('wait',{...v,...change}), 'continue');
  assert.throws(()=>approach('defer-initiative',v));
});

test('an unobserved threat and the score are not movement information', () => {
  for (const hp of [0,1,195])
    assert.equal(approach('wait',{...v,dragon:hp,heroFirst:true,recharge:6,score:1,futureDamage:99}), 'wait');
});

test('Dodge expires at own turn start, including when two actors tie', () => {
  const active={turn:'one'};
  const view={speed:60,ownTurn:'one',save:'dex',attack:true,visible:true,incapacitated:false};
  assert.deepEqual(defence(active,view), {dexterity:true,disadvantage:true});
  assert.equal(defence(active,{...view,visible:false}).disadvantage,false);
  assert.equal(defence(active,{...view,save:'con'}).dexterity,false);
  for(const change of [{ownTurn:'two'},{speed:0},{incapacitated:true}])
    assert.deepEqual(defence(active,{...view,...change}),{dexterity:false,disadvantage:false});
  assert.deepEqual(defence(null,view),{dexterity:false,disadvantage:false});
});

test('a fungal attack after failed recharge has distinct hits and stops on a knockout', async () => {
  const { multiattack } = await import('../strength/adventure/threshold_slam.mjs');
  function run(hp, d) {
    const actor = {
      hp, temp: 0, p: {stat: [0,0,0,0,5]},
      hit(loss) { this.hp=Math.max(0,this.hp-loss); },
    };
    return multiattack({
      actor, form: {active:()=>true,wizard:false,moon:false,save:()=>-1},
      random: tag => tag.endsWith('attack') ? d : 1,
      world: fn=>fn(),tag:'t',point:[250,110,10],origin:[240,100,0],canSee:true,
    }).attacks;
  }
  assert.deepEqual(run(99,1).map(x=>x.loss),[0,0]);
  assert.deepEqual(run(99,4).map(x=>x.loss),[7,7]);
  assert.deepEqual(run(5,20).map(x=>x.loss),[10]);
});
