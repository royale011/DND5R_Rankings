import { registry, readPart, writePart } from './parcel.mjs';

for(const {q,folder,meta,source,mode,verify} of JSON.parse(raw)){
 const begin=performance.now();
 const params={q,program:actual,version:meta};
 const trace={begin,live:false,reading:false,script:[],params,source,mode,verify};
 const result=runCase(q,mode,trace);
 const ms=performance.now()-begin;
 send(folder+'/result.gz',result);
 const {at,cut,offset,before,steps}=trace.edge;
 console.log(JSON.stringify({mode,at,cut,offset,before,steps,ms,packet:trace.parcel,io:trace.duration}));
 host=null;meter=null;recovery.reset();
}
