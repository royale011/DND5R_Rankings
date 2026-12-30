import {createRequire} from 'node:module';
const native=createRequire(import.meta.url)('./route.node');
const timeNative=process.env.MEASURE_KERNEL==='yes';
let nativeNs=0,nativeCalls=0,roleCalls=0,roleNs=0;
if(timeNative)process.once('exit',()=>console.log('kernel',JSON.stringify({nativeNs,nativeCalls,roleCalls,roleNs})));
function compiled(g,mask,params) {
  const start=timeNative?process.hrtime.bigint():0;
  const data=native.search(mask,params);
  const result=new Int32Array(data.buffer,data.byteOffset,data.length/4);
  const queries=result.subarray(1,1+result[0]);
  const steps=[];
  for(let j=1+result[0];j<result.length;j+=2){
    const i=result[j];steps.push([g.dx[i],g.dy[i],result[j+1]]);
  }
  if(timeNative){nativeCalls++;nativeNs+=Number(process.hrtime.bigint()-start);}
  return {steps:steps.reverse(),queries};
}
