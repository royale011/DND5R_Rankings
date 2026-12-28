// Topology only. Lookup keys contain both endpoints. A predicate supplied
// by the caller can read a new door state and must still execute in full.
 const journeys=new Map();
 function route(from,to,allow){
    if(allow!==undefined||!graph.has(from)||!graph.has(to))return search(from,to,allow);
    let keys=journeys.get(from);
    if(!keys){keys=new Map();journeys.set(from,keys);}
    if(!keys.has(to)){
       keys.set(to,search(from,to));
       mapStats.newRoute++;
    }else{
       mapStats.reuse++;
       if(process.env.CHECK_MAP==='yes'){
         const expected=search(from,to);
         verify.deepEqual(keys.get(to),expected);
       }
    }
    const answer=keys.get(to);
    return answer?.map(q=>({...q}))??answer;
 }
 function search(from,to,allow=()=>true){
