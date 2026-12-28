const delta=await load('choice');
const {reset,roots}=await load('entry-rewind');
const {startRoute,endRoute}=await load('route');
function play(q,style) {
   reset();
   delta.begin('parent',q.seed);
   startRoute(style,q,delta.state);
   const {actual,other,proof}=trial(q);
   const journal=delta.close();
   return {main:{record:actual,journal},shared:other?{record:other,journal}:null,proof};
}
for(const {q,mode,file} of JSON.parse(raw)){
   const reverse=mode==='reverse'||mode==='other';
   const direct=mode==='direct'||mode==='other';
   const one=play(q,direct?(reverse?'early':'plain'):mode);
   const two=one.shared??play(q,reverse?'plain':'early').main;
   send(file,{normal:reverse?two:one.main,earlier:reverse?one.main:two,proof:one.proof});
}
