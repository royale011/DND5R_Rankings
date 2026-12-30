
import {fileURLToPath} from "node:url";
import {resolve} from "node:path";
import {gzipSync} from "node:zlib";
const base=fileURLToPath(new URL('.',import.meta.url));
const read=n=>JSON.parse(readFileSync(resolve(base,n)));
const hands=read("hands.json");
const cards=Object.fromEntries(Object.entries(hands).map(([s,rows])=>[s,rows.map(z=>load(z.profile))]));
const legal=read("permissions.json");
const names=['square','alternating'];
const boards=Object.fromEntries(names.map(k=>[k,board(k)]));
const {choices}=legal;
const [label,offset,until]=process.argv.slice(2);
const packageName=resolve(base,label);
const ids=legal.cards.map(v=>v.id);
const old=[...cards.Cleric,cards.Ref[0]];
let written=0;
for(let i=Number(offset);i<Number(until);i++){
 const seed=(i<286?58222001:60077001)+i%286;
 const team=party({cards},seed);
 const result=[];
 for(const mode of names){
    const dist=boards[mode];
    const previous=old.map(h=>prior(team,h,seed,dist,4,"repeat"));
    const three=old.map(h=>prior(team,h,seed,dist,3,"repeat"));
    const runs=[];
    for(const [idx,k]of legal.cards.entries()){
        const policies=[];
        for(const policy of k.name==="Ref"?["control"]:["ready","cooling","ordinary"]){
           const current=k[policy==="cooling"?"cooling":"ready"];
           const end=field(team,current,seed,dist,Number(policy==="cooling"),policy==="ready","repeat",3,i===0);
           policies.push([policy,end]);
        }
        runs.push([k.id,policies]);
    }
    result.push([mode,previous,three,runs]);
 }
 writeFileSync(resolve(packageName,i+'.gz'),gzipSync(JSON.stringify({i,seed,boards,result}),{level:2}),{flag:'wx'});
 if(++written%100===0)console.log(i,written);
}
