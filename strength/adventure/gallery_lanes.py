"""Keep the project's quiet catch independent of the book's actual jade exchange."""

import sys
from pathlib import Path

from . import gallery_party as parent
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def checks(files):
    change(
        files,
        "museum.mjs",
        [
            (
                "  const checked=(actor,method,dc)=>",
                """  const counters=new Map();
  function draw(actor,method){
    const key=actor+'/'+method, n=1+(counters.get(key)??0);counters.set(key,n);
    for(let j=0;j<64;j++){
      const hash=createHash('sha256').update(JSON.stringify(['1C/check',seed,actor,method,n,j])).digest().readUInt32BE();
      if(hash<2**32-2**32%20)return 1+hash%20;
    }
    throw Error('missing draw');
  }
  const checked=(actor,method,dc)=>""",
            ),
            (
                "roll=dice.sum(1,20),total=roll+basis.modifier",
                "roll=draw(actor,method),total=roll+basis.modifier",
            ),
            (
                "    talents[m.id]={name:m.identity,...s};",
                """    b.arcana={kind:'skill',sourceRef:m.selection,modifier:s.arcana,skill:'Arcana',field:'mod.Arcana',ability:'Intelligence'};
    b.tools={kind:'tool',sourceRef:m.selection,modifier:s.dex+(s.tools?2:0),skill:'Thieves Tools',field:'Dexterity and tool training',ability:'Dexterity'};
    talents[m.id]={name:m.identity,...s};""",
            ),
            (
                "const rolls={investigate:",
                """const rolls={arcana:['Arcana','Intelligence',3,pedestal],tools:['Tools','Dexterity',1,V9],investigate:""",
            ),
        ],
    )


def build(work):
    base = parent.build(work)
    files = opened(base)
    checks(files)
    change(
        files,
        "museum_watch.mjs",
        [
            (
                "  const nearDoors=",
                """  action('release-bay',step,o=>clock()>=close&&barred('bay')&&['gallery','bay'].includes(o.visible.at)&&o.visible.work.tool?[{}]:[],{
    sourceRef:ref('lock'),resolve(ctx){
      if(!barred('bay')||!['gallery','bay'].includes(at(ctx.actorId)))return no('door already open');
      const r=checked(ctx.actorId,'tools',20);
      return {ok:r.success,apply:r.success,information:[r],reason:'still locked'};
    },apply(){forced.add('bay');}});
  const nearDoors=""",
            )
        ],
    )
    files["report_contact.mjs"] = (HERE / "report_contact.mjs").read_bytes()
    files["gallery_cases.mjs"] = (HERE / "gallery_cases.mjs").read_bytes()
    change(
        files,
        "museum.mjs",
        [
            (
                "import {readFileSync}",
                "import {cases} from './gallery_cases.mjs';\nimport {readFileSync}",
            ),
            ("team='learned'}", "team='learned',kit='class'}"),
            (
                "  timed(0,'admission',CARD);",
                """  need(['class','none','provided'].includes(kit),'unknown gear');
  const stock=ids.filter((id,i)=>kit==='class'?talents[id].tools:kit==='provided'&&i===3)
    .map(id=>({kind:'item',id:'kit-'+id,holder:id}));
  let unlocked=false;
  const room=cases({ids,clock,close,reserve,at,pos,available,able,action,checked,yes,no,custody,jade,
    transfer,egg,talents,edges:sceneEdges,stock,opened:()=>unlocked||caseBroken,unlock:()=>{unlocked=true;},
    ref:{glass:book+'057',public:book+'gala',security:book+'031',speech:'XPHB:24'}});
  timed(0,'admission',CARD);""",
            ),
            ("entities:[{kind:'item',id:egg", "entities:[...stock,{kind:'item',id:egg"),
            (
                "...watchRules.sense(z),at:z",
                "...watchRules.sense(z),work:room.view(actorId),at:z",
            ),
            (
                "o.visible.sample&&matched(o)),{sourceRef:V9,\n    resolve:ctx=>at(jade)",
                "o.visible.sample&&(matched(o)||o.visible.work.match)),{sourceRef:V9,\n    resolve:ctx=>at(jade)",
            ),
            (
                "o.visible.jadeCase==='broken'&&o.visible.sample",
                "o.visible.work.openCase&&o.visible.sample",
            ),
            (
                "o.visible.jadeCase==='closed'&&matched(o)",
                "!o.visible.work.openCase&&(matched(o)||o.visible.work.match)",
            ),
            (
                "      checks,information:history",
                "      findings:room.letters,loan:stock.map(k=>pos(k.id)),checks,information:history",
            ),
        ],
    )
    change(
        files,
        "museum.mjs",
        [
            (
                "z==='ore'?(caseBroken?'broken':'closed')",
                "z==='ore'?(caseBroken?'broken':unlocked?'open':'closed')",
            )
        ],
    )
    # The additional public edges are graph support for public-visit only.
    # They do not enter walkOptions (which reads 'links').
    return seal(work, files)


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
