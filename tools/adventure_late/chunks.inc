    // The signed events are already plain, immutable data. Concatenate
    // complete JSON rows, preserving the historical address and exactly the
    // original separators. No reordering or persistence across parties.
    for(let a=keep*stride;a<values.length;a+=stride){
      const b=Math.min(values.length,a+stride);
      const body=JSON.stringify(values.slice(a,b)).slice(1,-1).replaceAll(replaced,historical);
      state.update(a?','+body:body);
      encoded+=b-a;
      if(b%stride===0)checkpoints[b/stride-1]=state.copy();
    }
