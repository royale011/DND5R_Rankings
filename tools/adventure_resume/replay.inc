// Recreate controller-local variables using prior actor-specific observations.
// The world is already at the recorded boundary. No advance, payment,
// expiration, attack or save from the prefix is executed a second time.
const recovery=await load('entry-rewind');
const delta=await load('choice');
let meter;
let host;
function front(make){
 if(!meter){recovery.reset();return make();}
 if(meter.reading){
   assert(host);
   return host;
 }
 recovery.reset();
 const day=make();
 const api={};
 function take(type) {
   assert(meter.pos<meter.cut,'read past the paid prefix');
   const entry=meter.script[meter.pos++];
   assert.equal(entry.type,type);
   return entry;
 }
 for(const [name,fn] of Object.entries(day.player)){
   assert.equal(typeof fn,'function');
   api[name]=(...a)=>{
     if(meter.live)return fn(...a);
     const id=a[0];
     if(name!=='turn'&&name!=='fogTurn'){
       assert(a.every(z=>typeof z!=='function'),'controller callback not enrolled');
       if(meter.reading) {
         const entry=take(name);
         assert.deepEqual(a,entry.a);
         return entry.value;
       }
       const value=fn(...a);
       meter.script.push({type:name,a,value});
       return value;
     }
     const policy=a[1];
     if(meter.reading){
       assert.equal(take(name).id,id);
       while(meter.pos<meter.cut){
         const entry=take('reply');
         if(entry.end)return entry.value;
         const choice=policy(entry.view);
         assert.deepEqual(choice,take('choice').choice,'decision changed before the checkpoint');
       }
       assert.equal(name,'turn');
       assert.equal(id,meter.id);
       assert.equal(meter.pos,meter.cut);
       meter.live=true;
       delta.prefix(meter.prior,meter.offset);
       let first=true;
       const answer=day.continueTurn(id,v=>{
         if(first){
           assert.deepEqual(v,meter.view,'changed declaration menu or visibility');
           first=false;
         }
         return policy(v);
       },meter.steps);
       assert(!first);
       return answer;
     }
     meter.script.push({type:name,id});
     let steps=0;
     const value=fn(id,v=>{
       if(meter.live)return policy(v);
       const at=meter.script.length,offset=delta.count();
       meter.script.push({type:'reply',view:v});
       const choice=policy(v);
       if(name==='turn'&&id==='cleric'&&choice?.route==='slot'&&
         ['cast-healing-word','cast-cure-wounds'].includes(choice.adapterId)){
           // A proposal has been selected, but nothing in it has been paid.
           // Replay the proposal itself in the other controller.
           const ready=performance.now(),snapshot=recovery.save();
           meter.edge={cut:at,id,offset,steps,view:v,at:v.now,snapshot,
             before:day.session.totals().events,readied:ready-meter.begin,cost:performance.now()-ready};
           meter.live=true;
       }else{
           meter.script.push({type:'choice',choice});
           steps++;
       }
       return choice;
     });
     if(!meter.live)meter.script.push({type:'reply',end:true,value});
     return value;
   };
 }
 host={...day,player:Object.freeze(api)};
 return host;
}

function recordStage(stage,next){
 if(!meter||meter.live)return next();
 if(meter.reading){
   const row=meter.script[meter.pos++];
   assert(row.type==='stage'&&stage===row.stage);
   return row.value;
 }
 const value=next();
 meter.script.push({type:'stage',stage,value});
 return value;
}
function runCase(q,mode,mark){
 meter=mark;
 delta.begin(mode,q.seed);
 let changed=null, record=trial(q);
 if(mark)assert(mark.live&&(!mark.reading||mark.pos===mark.cut),'no intervention reached');
 if(record.unbound){
   assert(q.returnGroup.kind==='link'&&q.detail.kind==='Wight'&&q.seed===12&&q.level===9);
   const old=delta.close(),denied=record;
   // A different reserve roster is a new world. Never graft its actors
   // onto the other prefix.
   const saved=recovery.detach();
   try{
     meter=null;
     delta.begin(mode,q.seed);
     record=trial({...q,returnGroup:q.detail});
   }finally{recovery.attach(saved);}
   const encounter=record.boundary.find(v=>v.kind==='return-check');
   assert(encounter&&encounter.level<2&&encounter.at===denied.trigger);
   const before=rows=>rows.filter(z=>z.at<encounter.at);
   assert.deepEqual(before(record.branch),before(denied.before));
   changed={at:encounter.at,level:encounter.level,from:'link',to:'Wight',tests:old.tests};
 }
 const journal=delta.close();
 return {q,record,journal,changed};
}

for (const test of JSON.parse(raw)){
 const {q,modes,folder,resume}=test;
 const clock=performance.now();
 let source=null;
 const rates=[];
 for (const mode of modes){
   const start=performance.now();
   let trace=null;
   if(resume){
     if(!source)trace={begin:start,live:false,reading:false,script:[]};
     else{
       source.edge.snapshot.rewind();
       trace={...source.edge,script:source.script,live:false,reading:true,pos:0,prior:source.prior};
     }
   }
   const drawing=performance.now();
   const result=runCase(q,mode,trace);
   if(resume&&!source){
     source=trace;
     source.prior=result.journal;
     assert.equal(source.edge.at,result.journal.tests[0][1]);
   }
   const end=performance.now();
   send(folder+'/'+mode+'.gz',result);
   rates.push([mode,drawing-start,end-drawing]);
 }
 const s=source?.edge;
 console.log(JSON.stringify({rates,ms:performance.now()-clock,cut:s&&{at:s.at,offset:s.offset,steps:s.steps,before:s.before,
 calls:s.cut,nodes:s.snapshot.nodes,prepare:s.readied,save:s.cost}}));
 host=null;meter=null;recovery.reset();
}
