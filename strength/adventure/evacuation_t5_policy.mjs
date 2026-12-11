// Example policy, not a scorer. No world imports or privileged parameters.
// Before an actual reply a tempting promise is worth attempting; a negative
// reply does not mean the column accepted a sacrifice. At a closed seam or
// after an intake refusal this policy waits rather than sending another file.
export function choose(view,handles){
  const pick=(kind,where=()=>true)=>handles.find(h=>h.kind===kind&&where(h))??null;
  const heard=(subject,predicate)=>view.facts.findLast(f=>f.subject===subject&&f.predicate===predicate)?.value;
  if(heard('camp','response')==='refused')return null;
  if(heard('Gzemnid','promise')==='refused'&&pick('decline'))return pick('decline');
  return pick('hail')??pick('promise-dragon')??(heard('Gzemnid','safe-edge')===true?pick('descend'):null)??
    (view.visible.open&&view.visible.suppressed?pick('cross'):null)??pick('walk-to-line')??pick('request-entry');
}
