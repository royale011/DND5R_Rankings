// Optional one-seat decision. Null requests no action: listen, await a free
// space, or stop at the local boundary. Not a navigator for later chapters.
export function nextOutlookAction(view,{ask=false}={}){
  const here=view.visible;
  if(view.rest.active)return null;
  if(here.position.zone==='Doorway')return {adapterId:'land'};
  if(here.position.zone!=='Sanctum')return null;
  if(ask&&here.Malaina?.appearance==='particularly solemn'&&view.voice&&
    !view.facts.some(f=>f.subject==='Malaina-secret')&&view.ownLanguage==='Common'&&
    Math.hypot(...here.position.cell.map((v,i)=>v-here.Malaina.cell[i]))<=2){
    return here.Malaina.speaking||here.Malaina.addressed?null:{adapterId:'ask'};
  }
  const dist=p=>Math.abs(p[0]-here.doorFace[0])+Math.abs(p[1]-here.doorFace[1]);
  if(!dist(here.position.cell))return {adapterId:'cross'};
  const to=view.legalSteps.find(p=>dist(p)<dist(here.position.cell));
  return to?{adapterId:'step',to}:null;
}
