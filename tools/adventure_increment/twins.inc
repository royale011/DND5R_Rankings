const jobs=JSON.parse(readFileSync(raw));
const items=[];
const share=process.argv[5]==='share', failFast=process.argv[6]==='strict';
for(const [first,second,can] of jobs){
  let outputs,reason=null;
  if(can&&share){
    try{outputs=await play(first,second);}
    catch(e){
      if(failFast)throw e;
      reason=e.message.split('\n')[0].slice(0,110);
    }
  }
  if(!outputs){
    outputs=[...(await play(first)),...(await play(second))];
  }
  items.push({outputs,reason});
}
writeFileSync(process.argv[4],JSON.stringify({items,emitTiming}),{flag:"wx"});
