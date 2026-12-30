// A single charge has already been spent at this instant. Re-use only the
// observed payment and saving throw, never assume what the party did later.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [rules]=process.argv.slice(2);
const {resolve}=await import(pathToFileURL(rules));
const all=JSON.parse(readFileSync(0,'utf8'));
const rows=all.map(x=>{
  const {id,hp,before,bonus,dc,face,legendaryRemaining,kind,at,...other}=x;
  const call=policy=>resolve({id,hp,remaining:before,usesLeft:0,policy,save:()=>face,bonus,dc});
  const normal=call('chapter');
  assert.deepEqual({...normal,legendaryRemaining:before-Number(normal.spend),kind,at},x);
  const strict=call('strict');
  assert.equal(strict.face,normal.face);
  return strict;
});
process.stdout.write(JSON.stringify(rows));
