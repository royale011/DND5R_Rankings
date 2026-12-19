// 4D's bounded enemy choices. Distances and occupancy come from workshop_exit,
// not from the monster's stat block or from a scripted result.
export const MAGE='Trobriand', SHELL='ordinary-shell';
export const spells=['Fire Bolt','Blight','Fireball','Chain Lightning','Power Word Stun','Power Word Kill'];
const DEX=1, CON=2;

export function enemyEffects({dice,member,inventory,npc,rules,visible,distance,stopSpeed,prone,able}) {
  const d=(n,s)=>Array.from({length:n},()=>dice.die(s));
  const sum=xs=>xs.reduce((a,b)=>a+b,0);
  const health=a=>({hp:a.hp,temp:a.temp,dead:a.dead,stable:a.stable,failures:a.failures,con:a.con});
  function hurt(id,amount,critical=false){
    const a=member(id).actor,before=health(a);
    // Native Actor.hit owns damage, temp HP, massive damage and concentration.
    // Its battle dispatcher normally handles damage to a downed target separately.
    if(a.hp>0)a.hit(amount,dice);
    else if(amount>0&&!a.dead){
      if(a.stable){a.stable=false;a.successes=0;a.failures=0;}
      a.failures+=critical?2:1;
      if(amount>=a.p.hp||a.failures>=3)a.dead=true;
    }
    return {id,amount,before,after:health(a)};
  }
  function save(id,ability,dc){
    const a=member(id).actor,modifier=a.p.save[ability];
    if(ability===DEX&&!a.hp)return {face:null,modifier,dc,success:false};
    const face=dice.die(20);return {face,modifier,dc,success:face+modifier>=dc};
  }
  function attack({id,bonus,size,count,flat,type,disadvantage=false,feet}){
    const a=member(id).actor,ac=a.p.ac+(inventory.forActor(id).read().usingShield?2:0);
    const advantage=!a.hp||prone(id)&&feet<=5;
    disadvantage ||= (!a.hp||prone(id))&&feet>5;
    const faces=d(advantage!==disadvantage?2:1,20),face=advantage?Math.max(...faces):Math.min(...faces);
    const hit=face===20||face!==1&&face+bonus>=ac;
    const critical=hit&&(face===20||!a.hp&&feet<=5);
    const damageDice=hit?d(count*(critical?2:1),size):[];
    return {id,faces,face,bonus,ac,hit,critical,damageDice,type,damage:hit?hurt(id,sum(damageDice)+flat,critical):null};
  }
  const sword=(id,feet)=>attack({id,bonus:13,size:10,count:3,flat:7,type:'slashing',feet});
  const dagger=(id,disadvantage)=>attack({id,bonus:6,size:4,count:1,flat:2,type:'piercing',feet:5,disadvantage});
  function area(ids,ability,dc,count,size,type,includeMage=false,actionId=null){
    const faces=d(count,size),total=sum(faces);
    const targets=ids.map(id=>{
      const roll=save(id,ability,dc);return {save:roll,...hurt(id,roll.success?Math.floor(total/2):total)};
    });
    if(includeMage){
      // MM archmage: Dex +2, advantage vs spells and resistance to spell damage.
      // Restraint's Dex disadvantage cancels that advantage.
      const faces=d(npc.state().body.control?.kind==='restrained'?1:2,20);
      const modifier=Math.floor((rules.Archmage.row.dex-10)/2),face=Math.max(...faces),success=face+modifier>=dc;
      const amount=Math.floor(total/(success?4:2));npc.hurtBody(amount,actionId);
      targets.push({id:MAGE,save:{faces,face,modifier,dc,success},amount});
    }
    return {faces,total,type,targets};
  }
  function spell({spell,rank,target,targets},actionId){
    const {mage,body}=npc.state(),dc=mage.dc;
    switch(spell){
      case 'Fire Bolt': return attack({id:target,bonus:mage.attack,size:10,count:4,flat:0,type:'fire',feet:distance(MAGE,target),
        disadvantage:body.control?.kind==='restrained'||visible(MAGE).some(id=>able(id)&&distance(MAGE,id)<=5)});
      case 'Blight': return area([target],CON,dc,8+rank-4,8,'necrotic');
      case 'Fireball': return area(targets,DEX,dc,8+rank-3,6,'fire',distance(MAGE,target)<=20,actionId);
      case 'Chain Lightning': return area(targets,DEX,dc,10,8,'lightning');
      case 'Power Word Kill': {
        const a=member(target).actor;
        if(a.hp>100){const faces=d(12,12);return {faces,type:'psychic',damage:hurt(target,sum(faces))};}
        const before=health(a);a.hp=0;a.dead=true;a.stable=false;a.con='';a.rageOn=false;
        return {instantDeath:true,id:target,before,after:health(a)};
      }
      // Only the >150-HP, speed-zero branch is bound in this edition.
      case 'Power Word Stun': stopSpeed(target);return {id:target,hp:member(target).actor.hp,condition:'speed-zero'};
      default: throw Error('unbound spell effect: '+spell);
    }
  }
  return {save,health,sword,dagger,spell,breath:ids=>area(ids,CON,19,10,8,'poison')};
}

// Explicitly a project default, not an attempt to find the monster's best move.
export function chooseEnemy(options){
  return ['Blight','Fire Bolt','Sword','Poison Breath','wait'].map(key=>options.find(o=>o.spell===key||o.move===key)).find(Boolean);
}
