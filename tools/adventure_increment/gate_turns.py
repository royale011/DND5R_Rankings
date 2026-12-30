"""Narrow additions to the sealed doorway turns. Never borrow old party privileges."""

from pathlib import Path
from strength.adventure.chain_catalog import require

HERE = Path(__file__).resolve().parent


def swap(s, a, b, n=1):
    require(s.count(a) == n, (a, s.count(a)))
    return s.replace(a, b)


def adapt(text, body):
    s = text("mountain_turns")
    s = swap(
        s,
        "  for(const a of day.party)a.prone=!!a.prone;",
        (HERE / "grid.inc").read_text()
        + "\n  for(const a of day.party)a.prone=!!a.prone;",
    )
    s = swap(s, "Math.hypot(pc[i]-90,pcPoint(i)[1])", "distance(pcPoint(i),[90,0,0])")
    # Fractional door geometry uses a continuous prefix of each alternating
    # 5/10 diagonal pair. Charge only what the movement really traversed.
    for x, who, n in (("dest", "i", 1), ("x", "i", 2), ("dest", "r", 1), ("x", "r", 1)):
        name = "lane[i]" if who == "i" else "r.lane"
        before = "from" if who == "i" else "before"
        s = swap(
            s,
            "distance(point(" + x + "," + name + "),p)",
            "leg(" + before + "," + x + ",nx," + name + ")",
            n,
        )
    s = swap(
        s,
        "if(!['Shortbow','Rapier'].includes(name)&&!binding.spells[name])return false;",
        "const style=arms[name];if(!style&&!binding.spells[name])return false;",
    )
    s = swap(s, "weapon=['Shortbow','Rapier'].includes(name);", "weapon=!!style;")
    s = swap(
        s,
        "const max=name==='Shortbow'?320:name==='Rapier'?5:binding.spells[name]?.range;",
        "const max=style?.[2]??binding.spells[name]?.range;",
    )
    s = swap(
        s,
        "const bonus=weapon?p.stat[1]+p.pb:p.prime+p.pb;",
        """const stat=weapon?(style[3]==='dex'?p.stat[1]:style[3]==='finesse'?Math.max(p.stat[0],p.stat[1]):p.stat[0]):0;
    const archery=weapon&&style[2]>5&&p.cls==='Fighter'?2:0;
    const bonus=weapon?stat+p.pb+archery:p.prime+p.pb;""",
    )
    s = swap(s, "name==='Shortbow'&&!gear.arrow", "style[2]>5&&!gear.arrow")
    s = swap(
        s,
        "name!=='Rapier'&&nearEnemy||name==='Shortbow'&&range>80",
        "(!weapon||style[2]>5)&&nearEnemy||weapon&&range>style[1]",
    )
    s = swap(
        s,
        "const sneak=weapon&&q.hit",
        """if(weapon&&p.short==='Champion'&&q.face===19){q.hit=true;q.critical=true;}
      const sneak=weapon&&p.cls==='Rogue'&&q.hit""",
    )
    s = swap(
        s,
        "name==='Shortbow'?6:8)+(weapon?p.stat[1]:0)",
        "weapon?style[0]:8)+(weapon?stat:0)",
    )
    s = swap(
        s,
        "attackHit=q.hit&&name!=='Sacred Flame';",
        """attackHit=q.hit&&name!=='Sacred Flame';
      if(q.critical&&p.short==='Champion')frame.athlete=true;""",
    )
    s = swap(
        s,
        "return {target,range,rank,cover,grid:",
        "return {target,range,rank,archery,cover,grid:",
    )
    s = swap(
        s,
        "    let budget=rescue.speed(i);",
        """    if(a.p.cls==='Fighter'&&a.bonus&&a.wind>0&&2*a.hp<=a.p.hp){
        const prior=a.wind; a.wind--;a.bonus=false;
        heal(i,day.rd[i].die(10)+3,'Second Wind');
        record({action:'second-wind',id:ids[i],bonus:1,before:prior,after:a.wind,sourceRef:gear.kits[i].wind});
    }
    let budget=rescue.speed(i);""",
    )
    s = swap(
        s,
        "heal(j,day.rd[i].sum(2*rank,4)+a.p.prime)",
        "heal(j,day.rd[i].sum(2*rank,4)+a.p.prime+(a.p.short==='Life'?rank+2:0))",
    )
    s = swap(
        s,
        "modifier=a.p.stat[0],passed=face===null||face+modifier>=20;",
        """modifier=a.p.stat[0];
      let passed=face===null||face+modifier>=20,mind=null;
      if(!passed&&a.p.cls==='Fighter'&&a.wind>0){
        const before=a.wind,extra=day.rd[i].die(10);
        passed=face+modifier+extra>=20;
        if(passed)a.wind--;
        mind={extra,before,after:a.wind,ref:gear.kits[i].mind};
      }""",
    )
    s = swap(
        s,
        "return {face,modifier,dc:face===null?null:20,passed,ability:",
        "return {face,modifier,mind,dc:face===null?null:20,passed,ability:",
    )
    s = swap(
        s,
        "    if(gaps.size)return true;\n    if(able(a)){\n      const old=pc[i];",
        """    if(gaps.size)return true;
    if(able(a)){
      const old=pc[i];
      if(frame.athlete&&pc[i]!==choice.goal){
        const here=pc[i];movePC(i,choice.goal,rescue.speed(i)/2,true);
        record({action:'athlete',id:ids[i],from:here,to:pc[i],sourceRef:gear.kits[i].athlete});
      }
      if(!able(a)||gaps.size)return true;
      // Only a fresh capability with a currently visible use may be spent.
      // Action Surge cannot be used for a spell. Never award a second turn.
      if(a.p.cls==='Fighter'&&a.surge>0&&frame.main&&
        (choice.main==='Dash'||choice.main==='Dodge'||choice.target)&&
        Math.abs(choice.goal-pc[i])>budget&&(!v.door.blocked||(pc[i]>=90)===(choice.goal>=90))){
        const old=a.surge--;budget+=rescue.speed(i);
        record({action:'surge-dash',id:ids[i],before:old,after:a.surge,extraMain:1,sourceRef:gear.kits[i].surge});
      }""",
    )
    s = swap(
        s,
        "  function spellReady(i,name){",
        """  function entitled(i,name){
    const kit=gear.kits[i],spell=binding.spells[name];
    return kit.cantrip.includes(name)&&spell.level===0&&spell.components.s&&spell.components.v&&!spell.components.m&&
        gear.free(ids[i])>0&&able(day.party[i]);
  }
  function spellReady(i,name){if(entitled(i,name))return true;""",
    )
    s = swap(
        s,
        "function cast(i,name){const a=",
        "function cast(i,name){if(entitled(i,name))return 0;const a=",
    )
    s = swap(
        s,
        "const raw=q.hit?d.sum(q.critical?2:1,name===",
        "let raw=q.hit?d.sum(q.critical?2:1,name===",
    )
    s = swap(
        s,
        "attackHit=q.hit&&name!=='Sacred Flame';",
        """if(!q.hit&&p.short==='Evoker'&&name==='Ray of Frost'){
         raw=Math.floor(d.die(8)/2);if(raw)damage(r,raw);q.potent=true;
       }
       attackHit=q.hit&&name!=='Sacred Flame';""",
    )
    s = swap(
        s,
        "    if(choice.bonus?.name==='Healing Word'){",
        (HERE / "life.inc").read_text()
        + "\n    if(!preserved&&choice.bonus?.name==='Healing Word'){",
    )
    s = swap(
        s,
        "    const support=rescue.support(i,choice);",
        "    const support=preserved||rescue.support(i,choice);",
    )
    body("mountain_turns", s)
    s = text("mountain_policy")
    s = swap(
        s,
        "else if(target.distance<=5&&v.weapons.includes('Rapier'))result.main='Rapier';",
        """else if(target.distance<=5&&v.weapons.some(n=>!n.endsWith('bow')))
      result.main=v.weapons.find(n=>!n.endsWith('bow'));
    else if(target.distance<=600&&v.weapons.includes('Longbow'))result.main='Longbow';""",
    )
    body("mountain_policy", s)
    body(
        "mountain_return",
        swap(
            text("mountain_return"),
            "sum(2*rank,8)+a.p.prime",
            "sum(2*rank,8)+a.p.prime+(a.p.short==='Life'?rank+2:0)",
        ),
    )
