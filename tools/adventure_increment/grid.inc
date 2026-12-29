  const arms={Longbow:[8,150,600,'dex'],Shortbow:[6,80,320,'dex'],Dagger:[4,5,5,'finesse'],
    Shortsword:[6,5,5,'finesse'],Longsword:[8,5,5,'str'],Quarterstaff:[6,5,5,'str'],
    Mace:[6,5,5,'str'],Greataxe:[12,5,5,'str'],Spear:[6,5,5,'str']};
  need(gear.ruler==='square'||gear.ruler==='alternating','unknown measure');
  const extra=n=>5*Math.floor(n/10)+Math.max(0,n%10-5);
  const distance=(u,v)=>{
    const x=Math.abs(u[0]-v[0]),y=Math.abs(u[1]-v[1]),z=Math.abs((u[2]??0)-(v[2]??0));
    const a=Math.max(x,y,z),b=Math.max(Math.min(x,y),Math.min(x,z),Math.min(y,z));
    return gear.ruler==='square'?a:a+extra(b);
  };
  function leg(origin,x,nx,track){
    const u=point(x,track),v=point(nx,track);
    const dx=Math.abs(nx-x),dy=Math.abs(u[1]-v[1]);
    if(gear.ruler==='square'||!dy)return Math.max(dx,dy);
    // y motion is monotone on each segment. Continue across turns of
    // the corridor; don't reset the alternating ruler every half foot.
    let last=origin,diagonal=0;
    const cuts=[80,87.5,92.5,100,105,110,140,145];
    if(x<origin)cuts.reverse();
    for(const j of cuts.concat(x)){
      if(j!==x&&(j<=Math.min(origin,x)||j>=Math.max(origin,x)))continue;
      diagonal+=Math.min(Math.abs(last-j),Math.abs(point(last,track)[1]-point(j,track)[1]));
      last=j;if(j===x)break;
    }
    return Math.max(dx,dy)+extra(diagonal+Math.min(dx,dy))-extra(diagonal);
  }
