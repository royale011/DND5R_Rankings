/* Manual workshop turns use the same reaction refresh as ordinary individual initiative. */
export function workshopTick(day,tick){
  if(day.w.sccStrict===false){tick(day);return;}
  if(!day.sccWorkshop){
    day.sccWorkshop=day.party.map(a=>{
      const st={value:a.react,shadow:a.react};Object.defineProperty(a,'react',{configurable:true,
        get(){if(day.sccObserveReact&&st.value!==st.shadow)day.w.sccStrictAudit?.('turn');return st.value;},
        set(v){st.value=v;st.shadow=v;}});
      return st;
    });
  }
  day.sccObserveReact=false;const prior=day.sccWorkshop.map(st=>st.value);
  tick(day);day.sccWorkshop.forEach((st,i)=>{st.value=prior[i];st.shadow=true;});day.sccObserveReact=true;
}
export function workshopTurn(day,i){
  if(day.w.sccStrict!==false&&day.sccWorkshop)day.sccWorkshop[i].value=true;
}
