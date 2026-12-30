"""Install audited combat rules in a newly materialized program, never a sealed observation."""
from pathlib import Path

TRIAL = 'tier-adventure-days/trial/'
MODULE = TRIAL + 'career-turn.mjs'


def install(files, *, named):
    actors, combat, actions = (TRIAL + name + '.mjs' for name in ('actors', 'combat', 'actions'))
    if MODULE in files:
        raise ValueError("duplicate career rules")
    files[MODULE] = Path(__file__).with_name("career_turn.mjs").read_text("utf8")
    for key in (actors, combat, actions):
        files[key] = "import * as career from './career-turn.mjs';\n" + files[key]

    def edit(file, old, new, count=1):
        if files[file].count(old) != count:
            raise ValueError(('unreviewed career rule', file, old[:80]))
        files[file] = files[file].replace(old, new)

    # One spell using a slot per actor per actual turn, including a reaction.
    edit(combat, "for(const [index] of order){",
         "for(const [index] of order){career.initiative(day.party);")
    edit(combat, "day.battleIds=null;", "career.initiative(day.party,false);day.battleIds=null;")
    edit(actors, "  can(n,min=0,options={}) {",
         """  can(n,min=0,options={}) {
    if(this.battleTurn && options.offTurn)options={...options,offTurn:false};""")
    edit(actors, "this.react=true;this.slotTurn=false;}",
         "this.react=true;if(!this.battleTurn)this.slotTurn=false;}")
    edit(actors, "  pay(n,payment) {",
         """  pay(n,payment) {
    if(this.battleTurn && this.slotTurn && ['slot','wish','namedPact','namedDragon'].includes(payment?.[0]))
      throw Error('second slot on the same turn');""")
    edit(TRIAL+"barbs.mjs", "if(!own)a.slotTurn=prior;", "if(!own&&!a.battleTurn)a.slotTurn=prior;")
    if named:
        edit(actors,"return nv.choice(this,name,minimum,ordinaryCan.call(this,name,minimum,opt),opt);",
             """if(this.battleTurn&&opt.offTurn)opt={...opt,offTurn:false};
  return nv.choice(this,name,minimum,ordinaryCan.call(this,name,minimum,opt),opt);""")
    # Attack actions can be repeated within a turn. Free maneuvers, Colossus
    # Slayer and Sneak Attack share the turn boundary, not the action boundary.
    edit(actors, 'round() {beginTurn(this);', 'round() {career.begin(this);beginTurn(this);')
    edit(actors, "this.con='';this.temp=0;this.bonus=true;",
         "career.begin(this);this.con='';this.temp=0;this.bonus=true;")
    edit(combat, "if(first&&s==='Hunter'&&m.type!=='object'&&e.hp<m.hp)raw+=d.sum(h,8);",
         "if(!rod&&career.slayer(a,e,printed))raw+=d.sum(h,8);")
    edit(combat, "if(first&&s==='Battle Master'&&a.maneuver>0){a.maneuver--;raw+=d.sum(h,l>=18?12:l>=10?10:8);}",
         """if(first&&!rod&&m.type!=='object'){
      const size=career.maneuver(a);
      if(size)raw+=d.sum(h,size);
    }""")
    edit(actions, "if(total<dc&&a.maneuver&&p.skillTraits.some(v=>v[0]==='skilldie'&&v[2].includes(s))){a.maneuver--;total+=d.die(p.level>=18?12:p.level>=10?10:8);}",
         """if(total<dc&&p.skillTraits.some(v=>v[0]==='skilldie'&&v[2].includes(s))){
      const size=career.maneuver(a);if(size)total+=d.die(size);
    }""")
    edit(combat, "if(rogue&&l>=3&&a.bonus&&!near){edge++;a.bonus=false;}",
         """const aiming=rogue&&career.level(p,'Rogue')>=3&&a.bonus&&!near&&!a.special.movedThisTurn;
  if(aiming){a.bonus=false;a.careerTurn.aiming=true;}""")
    edit(combat, "const attackEdge=edge+aidEdge+", "const attackEdge=edge+Number(aiming&&j===0)+aidEdge+")
    edit(combat, "if(first&&rogue&&m.type!=='object'&&((ally||edge>0)&&edge>=0||p.publication&&allowSneak(a,e,{edge,usualOtherCondition:ally||edge>0,movedFeet:near&&round===1?Math.min(p.speed,day.combatReach??0):0}))){",
         """const sneak=rogue&&!rod?career.sneak(a,e,printed,ally,attackEdge):0;
    if(sneak||rogue&&!rod&&!a.careerTurn.sneak&&m.type!=='object'&&p.publication&&!p.named&&
        allowSneak(a,e,{edge:attackEdge,usualOtherCondition:ally||attackEdge>0,movedFeet:near&&round===1?Math.min(p.speed,day.combatReach??0):0})){""")
    edit(combat, "raw+=d.sum(h*Math.ceil(l/2),6);if(s==='Assassin'&&round===1)raw+=l;",
         "a.careerTurn.sneak=true;raw+=d.sum(h*(sneak||Math.ceil(l/2)),6);if(s==='Assassin'&&round===1)raw+=l;")
    ranger = "nv.has(p,'Ranger')" if named else "p.cls==='Ranger'"
    edit(combat, f"if({ranger}&&a.con==='Hunter\\'s Mark'&&a.mark===e)rider+=d.sum(h,l===20?10:6);",
         "const markDie=career.markedDie(a,e);if(markDie)rider+=d.sum(h,markDie);")
    edit(combat, """a.bonus&&a.con==="Hunter's Mark"&&a.mark!==e""",
         """a.bonus&&e.m.type!=='object'&&a.con==="Hunter's Mark"&&a.mark!==e""")
    fighter = "nv.has(p,'Fighter')" if named else "p.cls==='Fighter'"
    edit(combat, "let first=true,missed=false;", "let first=true;")
    edit(combat, fighter+"&&l>=13&&missed?1:0", "career.studied(a,e)?1:0")
    edit(combat, "missed=!h;if(!h){", "if(!h){career.miss(a,e);")
    if not named:
        return files

    # The named card includes its paid Fighting Style in weapon.hit. The
    # single-class fallback below is only for the legacy generic weapon.
    edit(combat, "if(!near&&(nv.has(p,'Fighter')||nv.has(p,'Ranger')&&l>=2))acc+=2;",
         "if(!p.named&&!near&&(nv.has(p,'Fighter')||nv.has(p,'Ranger')&&l>=2))acc+=2;")
    edit(combat, "if(p.named&&!extra&&!rod&&p.named.features.includes('Great Weapon Master')&&['Greatsword','Longbow'].includes(printed?.name))flat+=p.pb;",
         "if(!rod)flat+=career.heavy(p,printed,m,extra);")
    edit(combat, "day.rd[i].die(10)+p.level);", "day.rd[i].die(10)+career.level(p,'Fighter'));")
    edit(actions, "this.rd[i].die(10)+p.level);", "this.rd[i].die(10)+career.level(p,'Fighter'));")
    edit(actions, "if(a.wind)chance+=.16;", "if(career.canUseMind(a))chance+=.16;")
    edit(actions, "else if(total<dc&&a.wind){", "else if(total<dc&&career.canUseMind(a)){")
    edit(actions, "nv.has(a.p,'Fighter')&&a.p.level>=2&&!a.surge", "career.level(a.p,'Fighter')>=2&&!a.surge")
    edit(actions, "nv.has(a.p,'Monk')&&a.focus<a.p.level*.6", "a.focus<career.level(a.p,'Monk')*.6")
    edit(actions, "nv.any(p,['Monk','Rogue'])&&p.level>=2", "career.canDash(p)")
    edit(actions, "(nv.has(p,'Monk')||nv.has(p,'Rogue'))&&p.level>=2", "career.canDash(p)")
    edit(actors, "nv.init(this);", "nv.init(this);this.marks=p.named?.resources.free_hunters_mark?.long;")
    edit(combat, "monk&&l>=6", "monk&&career.level(p,'Monk')>=6", 2)
    edit(combat, "const n=flurry?(l>=10?3:2):1;", "const n=flurry?(career.level(p,'Monk')>=10?3:2):1;")
    edit(combat, "mod,l>=6?'force':'mundane'", "mod,career.level(p,'Monk')>=6?'force':'mundane'")
    edit(actors, "let value=Math.ceil(this.p.level/2),recovered=0;", "let value=Math.ceil(career.level(this.p,'Wizard')/2),recovered=0;")
    edit(actors, "nv.init(this);", "nv.init(this);this.arrows=p.named?.arrows;")
    edit(actors, "Object.assign(this,recovered);", "recovered.arrows=this.arrows;Object.assign(this,recovered);")
    edit(actors, "    if(n===SCC&&barbsMode(this.w)==='off')return null;",
         """    if(this.p.named?.reserveSpell===n && this.p.free.has(n) && this.used.has(n))return null;
    if(n===SCC&&barbsMode(this.w)==='off')return null;""")
    edit(actors, "const [type,r]=payment;",
         """const [type,r]=payment;
    if(this.p.named&&['Healing Word','Entangle'].includes(n))this.w.sceneCount?.('career/'+n+'/'+type);""")
    edit(combat, "const declaration=rawAttack(p,near),printed=",
         "const declaration=extra==='nick'?p.named.offhand:rawAttack(p,near),printed=")
    edit(combat, "extra==='single'||extra==='trueStrike'?1:", "extra==='single'||extra==='nick'||extra==='trueStrike'?1:")
    edit(combat, "  let first=true;", "  let first=true,swung=false;")
    edit(combat, "    const inspired=a.storyInspiration",
         """    if(!rod&&!career.arrow(a,printed))break;
    swung=true;
    const inspired=a.storyInspiration""")
    edit(combat, "  if(extraCantrip)doAttackCantrip(",
         """  if(swung&&near&&!rod&&e.hp>0&&career.nick(a,printed,extra))
    physical(day,i,e,true,{ally,round,extra:'nick'});
  if(extraCantrip)doAttackCantrip(""")
    edit(combat, "if(!rod&&printed?.mastery==='Vex'){a.special.weaponVex=e;a.special.weaponVexUntil=(a.special.ownerTurns??0)+1;}", "")
    edit(combat, "if(hpBefore>e.hp){a.hits++;",
         """if(hpBefore>e.hp){
      if(!rod&&m.type!=='object'&&printed?.mastery==='Vex'){
        a.special.weaponVex=e;a.special.weaponVexUntil=(a.special.ownerTurns??0)+1;
      }
      a.hits++;""")
    edit(combat, "if(!rod&&printed?.mastery==='Slow')", "if(!rod&&m.type!=='object'&&printed?.mastery==='Slow')")
    edit(combat, "if(!far&&p.publication?.weapon.length){",
         """if(!far&&p.named?.style)near=career.closeIfPossible(a,near);
      else if(!far&&p.publication?.weapon.length){""")
    edit(combat, "if(choice&&nv.expected(p,choice,e)>nv.ordinary(p,near,e)){",
         "if(choice&&(!near&&a.arrows===0||nv.expected(p,choice,e)>nv.ordinary(p,near,e))){")
    edit(combat, "day.battleIds=o.ids;day.combatReach=o.reach;",
         """const startArrows=o.ids.map(i=>[i,day.party[i].arrows]);
  day.battleIds=o.ids;day.combatReach=o.reach;""")
    edit(combat, "day.battleIds=null;day.combatReach=null;",
         """career.retrieve(day,startArrows,foes.length>0&&foes.every(e=>e.hp<=0),o.pursuit);
  day.battleIds=null;day.combatReach=null;""")
    edit(combat, "if(o.position)near=o.position(day,index,r,alive,near);",
         """const beforeMove=alive[0].board?.pos[index];
      if(o.position)near=o.position(day,index,r,alive,near);""")
    edit(combat, "if(day.sccDistances&&near)day.sccDistances.set(index,",
         """a.special.movedThisTurn=beforeMove!==alive[0].board?.pos[index];
      if(day.sccDistances&&near)day.sccDistances.set(index,""")
    edit(combat, "if(pal&&near&&l>=11)", "if(near&&career.level(p,'Paladin')>=11&&m.type!=='object')")
    edit(combat, "if(ix>=0&&l>=1&&p.level>=2)", "if(ix>=0&&career.level(p,'Paladin')>=2)")
    return files
