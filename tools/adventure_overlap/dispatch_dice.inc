// The call site is inside the resolution of an already declared, successful
// attack. It cannot see the next hit, another worker's state or its answer.
import {readFileSync as readPacket,writeFileSync as sendPacket,existsSync as present,renameSync as publishPacket} from 'node:fs';
const parent=process.env.DND5R_NUMERIC;
const idle=new Int32Array(new SharedArrayBuffer(4));
const health={count:0,faces:0,hostNS:0,waitNS:0,offered:0,replies:[]};
function actualDamage(spec,crit,dice) {
 const n=spec.n*(crit?2:1), sides=spec.faces, init=dice.x;
 const seq=health.count++;
 health.faces+=n;
 const eligible=parent&&seq<4;
 let received=null;
 if(eligible){
    const tick=process.hrtime.bigint();
    const local=parent+'/'+process.pid+'-'+seq;
    if(!Number.isInteger(init)||init<1||init>4294967295||!Number.isInteger(sides)||sides<1||sides>100||!Number.isInteger(n)||n<1||n>64)
      throw Error('ineligible damage');
    const packet=JSON.stringify([init,n,sides]);
    sendPacket(local+'.tmp',packet,{flag:'wx'});
    publishPacket(local+'.tmp',local+'.request');
    while(!present(local+'.reply')){
        if(process.hrtime.bigint()-tick>2000000000n)throw Error('unavailable response');
        Atomics.wait(idle,0,0,.08);
    }
    received=JSON.parse(readPacket(local+'.reply','utf8'));
    health.waitNS+=Number(process.hrtime.bigint()-tick);
    health.offered++;
 }
 const stamp=process.hrtime.bigint();
 const original=dice.sum(n,sides);
 health.hostNS+=Number(process.hrtime.bigint()-stamp);
 if(!eligible)return original+spec.mod;
 // Explicit shadow check of both damage and the state for the following
 // draw. No branch consumes a speculative response, even in this prototype.
 if(received[0]!==init||received[1]!==n||received[2]!==sides||received[3]!==original||received[4]!==dice.x)
    throw Error('changed damage or stream');
 health.replies.push(received);
 return received[3]+spec.mod;
}
export function numericReport(){return {...health,...globalThis.__vaultTiming};}
