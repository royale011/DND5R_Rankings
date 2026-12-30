// A blocked synchronous resolution retains its entire JS stack and world.
// No CPU work is done in this isolate until the matching FIFO reply arrives.
if(process.env.DND5R_TICKET){
 const token=process.env.DND5R_TICKET+'-'+seq;
 const input={token,request:[init,n,sides],roomTick:when,hitBy:who};
 const prefix=parent+'/'+token;
 sendPacket(prefix+'.tmp',JSON.stringify(input),{flag:'wx'});
 publishPacket(prefix+'.tmp',prefix+'.request');
 const message=JSON.parse(readPacket(prefix+'.pipe','utf8'));
 if(message.token!==token||message.roomTick!==when||message.hitBy!==who||dice.x!==init)
   throw Error('crossed request or altered continuation');
 received=message.result;
}else{
 const packet=JSON.stringify([init,n,sides]);
 sendPacket(local+'.tmp',packet,{flag:'wx'});
 publishPacket(local+'.tmp',local+'.request');
 while(!present(local+'.reply')){
    if(process.hrtime.bigint()-tick>2000000000n)throw Error('unavailable response');
    Atomics.wait(idle,0,0,.08);
 }
 received=JSON.parse(readPacket(local+'.reply','utf8'));
}
