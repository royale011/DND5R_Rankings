  const orderAtGate=h.situation.threshold;
  let stopAt=null;
  const brace=h.action('threshold-dodge','5etools-src/data/actions.json#/action/11',
    o=>o.actorId===W&&form.active()&&!!lease()&&direction===-1&&i===3&&orderAtGate==='dodge'&&
      !!picture&&!haul.started()&&!stopAt?.token&&h.channelFree(W,'main')?[{}]:[],
    ()=>({ok:true,apply:true}),
    ctx=>{stopAt.token=ctx.actionId;});
  function stepAside(v,k) {
    if(stopAt?.at===clock())return true;
    if(stopAt || i!==3 || haul.started() || !picture || direction!==-1)return false;
    const t=lease();
    const seen=recognizable(rule,pointAt(i,true),gate);
    const view={landmark:seen,step:step().feet,remaining:t.movement-t.moved,
      spent:t.moved,canAct:h.channelFree(W,'main'),used:false,inward:direction===-1};
    const choice=approachGate(orderAtGate,view);
    if(choice==='continue')return false;
    stopAt={at:clock(),k,i,point:pointAt(i,true),turn:t.token,view,choice,
      hp:a.hp,temp:a.temp,wild:a.wild,token:null,resumed:null};
    if(choice==='wait')return true;
    const action=v.attempts.find(x=>x.adapterId===brace.id);
    assert.ok(action);
    return action;
  }
