// Example controller. It never sees unpublished enemies, GM coordinates, or dice.
// Passing a junction is an operator choice, not a successful trail check.
export function nextRidgeAction(view,{to,method,pace='normal'}={}){
  if(method!==undefined)return view.visible.trailSearch?.includes(method)?{adapterId:'seek-trail',method}:null;
  const route=view.visible.trails?.find(x=>x.to===to);
  return route?{adapterId:'travel',to,...(route.mode==='climb'?{}:{pace})}:null;
}
