    }else if(key==='secure'){
      const drop=rr.path[progress-1], v=rr.recovery;
      need(v && drop[1]==='lose' && t===drop[0]+6 && from==='vanished' &&
           v.who===to && v.feet<=30 && at(egg)===at(to) && pos(egg).holder===null &&
           (at(to)==='gallery'?to==='wing-partner':at(to)==='east-aisle'&&sentries.includes(to)),
           'no visible loose item within reach');
      effects.push(custody(egg,at(to),null,to));
