// Area 3 on the registered NPCs and their native turn frame. Dimensions and
// choices not specified by the book are local to this western-hall fixture.
const WEST=110, EAST=140, RIVER_Z=-195, STEP=0.5, EPS=1e-8;
const sum=faces=>faces.reduce((a,b)=>a+b,0);
const onDeck=x=>x>WEST&&x<EAST;
const deckStep=(a,b)=>onDeck(a)||onDeck(b);

export function bindBridge({rows,ropes,ref,record,missing,damage,place,overlaps,npcMain,die,round}){
  const locations=new Map(); // Non-floor locations; the ordinary route owns the floor.
  const firedOn=new Map();
  const state=r=>locations.get(r)??null;
  const dice=(n,s)=>Array.from({length:n},()=>die(s));
  const strength=r=>r.e.m.save[0], dexterity=r=>r.e.m.save[1]; // no relevant proficiencies on these orcs
  const supports=()=>ropes.filter(hp=>hp>0).length;
  const sourceRef=ref('rift');

  function unboundControl(r){
    // The inherited fields don't tell us which condition or exceptions apply.
    if(!r.e.stopped&&!r.e.sealed)return false;
    missing(`Bridge occupant ${r.id} has an unbound control effect`,sourceRef);
    return true;
  }

  function strengthSave(r,dc,cause){
    const face=die(20),modifier=strength(r),passed=face+modifier>=dc;
    record({action:'bridge-save',id:r.id,cause,ability:'Strength',face,modifier,dc,passed,
      point:[...r.point],sourceRef,ruleRef:ref('Saving Throw')});
    return passed;
  }

  function fall(r,cause){
    const from=[...r.point],feet=from[2]-RIVER_Z,landing=[from[0],from[1],RIVER_Z];
    // XPHB Falling: an eligible creature in this fixture elects the water reaction.
    let water=null;
    if(r.e.hp>0&&r.react){
      r.react=false;
      const face=die(20),modifier=strength(r),dc=15;
      water={face,modifier,dc,passed:face+modifier>=dc};
      record({action:'bridge-water-reaction',id:r.id,cause,ability:'Strength (Athletics)',...water,
        reaction:1,reactionRemaining:false,sourceRef:ref('Falling'),reactionRef:ref('Reaction')});
    }
    const faces=r.e.hp>0?dice(Math.min(20,Math.floor(feet/10)),6):[];
    const amount=water?.passed?Math.floor(sum(faces)/2):sum(faces);
    locations.set(r,'river');
    place(r,'river',landing,{action:'bridge-fall',id:r.id,cause,from,point:landing,feet,faces,amount,water,
      sourceRef:ref('Falling'),areaRef:sourceRef},'forced-movement');
    if(amount>0){damage(r,amount,'bridge-fall',ref('Falling'));r.prone=r.e.hp>0;}
    // Area 3 gives sweep-away, but not a mapped landing, downstream route,
    // or rescue clock. Do not import another area's current or declare death.
    if(r.e.hp>0){
      record({action:'bridge-swept-away',id:r.id,hp:r.e.hp,prone:!!r.prone,sourceRef});
      missing('Living bridge faller swept into the river: downstream geography, survival and rescue are unbound',sourceRef);
    }
  }

  function cut(cutter,index,before){
    if(before<=0||ropes[index]>0)return;
    const remaining=supports(),occupants=rows.filter(r=>r.e.hp>0&&r.zone==='bridge'&&!state(r));
    record({action:'bridge-support-severed',id:cutter.id,rope:index,remaining,crossingDC:remaining?12:null,sourceRef});
    const faces=!remaining&&occupants.length?dice(2,6):[],amount=sum(faces);
    for(const r of occupants){
      if(remaining){
        if(!unboundControl(r)&&!strengthSave(r,10,'first-support'))fall(r,'first-support');
        continue;
      }
      // Swing about the west lip, retaining the distance along the deck.
      const from=[...r.point],point=[WEST,0,-(from[0]-WEST)];
      locations.set(r,'hanging');
      place(r,'bridge',point,{action:'bridge-wall-impact',id:r.id,from,point,faces,amount,sourceRef},'forced-movement');
      damage(r,amount,'bridge-wall-impact',sourceRef);
      if(r.e.hp===0){fall(r,'second-support');continue;}
      if(unboundControl(r))continue;
      if(!strengthSave(r,12,'second-support'))fall(r,'second-support');
      else record({action:'bridge-grip',id:r.id,point:[...r.point],sourceRef});
    }
  }

  function attacked(r,{hit=false}={}){
    if(r.zone!=='bridge')return;
    if(state(r)==='hanging'){
      if(r.e.hp===0)fall(r,'death-while-hanging');
      return;
    }
    if(r.e.hp===0)return; // Deck still supports bodies; no save or water reaction for the dead.
    firedOn.set(r,round());
    if(hit&&!unboundControl(r)&&!strengthSave(r,10,'attack-hit'))fall(r,'attack-hit');
  }

  // Check once, on the first attempted deck step, for an occupant actually
  // targeted on the deck this or the previous initiative round.
  function crossing(r){
    if(r.zone!=='bridge'||(firedOn.get(r)??-Infinity)<round()-1)return {cost:1};
    const dc=supports()===1?12:10,face=die(20),modifier=dexterity(r),total=face+modifier;
    record({action:'bridge-crossing-check',id:r.id,face,modifier,dc,passed:total>=dc,sourceRef});
    if(total>=dc)return {cost:2};
    if(total<=dc-5&&!strengthSave(r,10,'crossing'))fall(r,'crossing');
    return {cost:1,blocked:true};
  }

  function onTurn(r,speed){
    if(state(r)!=='hanging')return state(r)==='river';
    if(speed<=0)return true;
    // Stay on actual coordinates and spend movement. Never end inside an
    // occupied landing or climb through another hanger in this one lane.
    const from=[...r.point],climb=budget=>{
      let z=from[2],spent=0;
      while(z<0){
        const step=Math.min(STEP,-z),next=z+step;
        if(spent+2*step>budget+EPS||overlaps(r,[WEST,0,next]))break;
        z=next;spent+=2*step;
      }
      return {z,spent};
    };
    const walk=climb(speed),dash=climb(2*speed),useDash=dash.z>walk.z+EPS;
    if(useDash)npcMain(r,'Dash','Dash',()=>({movement:speed,purpose:'climb hanging bridge'}));
    const {z,spent}=useDash?dash:walk,point=[WEST,0,z];
    if(z===0)locations.delete(r);
    place(r,z===0?'fort':'bridge',point,{action:'bridge-climb',id:r.id,from,point,feet:z-from[2],cost:spent,
      budget:speed*(useDash?2:1),escaped:z===0,sourceRef:ref('Climbing')});
    // The fixture's NPC chooses self-extraction this turn, not an extra
    // attack or a second movement budget after reaching the lip.
    return true;
  }

  return {state,cut,attacked,crossing,onTurn,deckStep,closed:()=>supports()===0};
}
