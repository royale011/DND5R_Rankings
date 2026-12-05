"""Install the audited position, resource and saving-throw rules after the signed scenario bundle."""

from pathlib import Path

VERSION = "function-routes-20261205"
RECEIPT = "function-routes.json"
RANGED = "build:战士 ／ 游侠：远程武器专家"


def install(files):
    driver = "function_vector_driver.mjs"
    trial = "tier-adventure-days/trial/"
    field = "tier-adventure-days/field-trial/jobs.mjs"
    high = trial + "high.mjs"
    scenes = trial + "scenes.mjs"
    files[trial + "routes.mjs"] = Path(__file__).with_name("route_runtime.mjs").read_text("utf8")
    for file in (field, high, scenes):
        files[file] = "import * as routes from '../trial/routes.mjs';\n" + files[file]

    def edit(key, old, new):
        if files[key].count(old) != 1:
            raise ValueError(("unmatched assignment", key, old[:96]))
        files[key] = files[key].replace(old, new)

    edit(
        driver,
        "world.sceneRevision=spec.sceneRevision!==false;",
        """world.sceneRevision=spec.sceneRevision!==false;
  world.routes=spec.routes!==false;""",
    )
    # The two independent confirmation seeds never enter policy selection.
    edit(
        driver,
        "let v=0;\n      for(let i=0;i<spec.screen;i++){",
        """let v=0;
      for(let i=0;i<spec.screen;i++){""",
    )
    edit(
        driver,
        "const scores=[];",
        """const scores=[];
    world.crewPolicy=0;world.rite=false;world.extraFocus=false;
    if(world.routes){
      const crew=spec.kind==='field'&&spec.task===11;
      const rite=spec.kind==='day'&&spec.task===9;
      const focus=spec.kind==='day'&&[15,18].includes(spec.task)&&
        rows.some(p=>p.cls==='Monk'||p.named?.class_levels?.Monk>=14);
      if(crew||rite||focus){
        const alternatives=crew?[0,1,2]:[false,true];
        let best=-1,choice=alternatives[0];
        for(const option of alternatives){
          if(crew)world.crewPolicy=option;else if(rite)world.rite=option;else world.extraFocus=option;
          for(const strategy of spec.policies){
            let sum=0;
            for(let ix=0;ix<spec.screen;ix++)sum+=run(strategy,seat,ix,spec.train)[0];
            if(sum>best){best=sum;choice=option;}
          }
        }
        if(crew)world.crewPolicy=choice;else if(rite)world.rite=choice;else world.extraFocus=choice;
      }
    }""",
    )
    edit(
        driver,
        "traces:paths,costs};",
        """traces:paths,costs,routePolicy:[world.crewPolicy,world.rite,world.extraFocus]};""",
    )
    edit(
        field,
        "const group=c?3:1;",
        """const group=c?3:1;
    if(!c&&d.w.routes)return routes.arrive(d,a,dist);""",
    )
    edit(
        field,
        "if(r===0&&a.hp<p.hp/3){const before=a.bonus",
        """if(r===0&&d.w.routes)routes.wind(d,a);
      if(r===0&&a.hp<p.hp/3){const before=a.bonus""",
    )
    edit(
        field,
        "if(!c&&p.flags.teamhit?.length)edge=true;",
        """if(!c&&p.flags.teamhit?.length)edge=true;
    if(!c&&d.w.routes){
      const help=routes.assist(d,a,dist);edge||=help.edge;plus+=help.add;
    }""",
    )
    edit(
        field,
        "const rank=scales(t,[1,3,5,8]);",
        """const rank=scales(t,[1,3,5,8]);
    if(t===3&&d.w.routes&&routes.dispel(d,a,rank))return 1;""",
    )
    edit(
        field,
        "const swim=()=>p.flags.terrain?.includes('swim')",
        """const swim=()=>(d.w.routes&&(id===12||id===14)&&routes.roving(p))||p.flags.terrain?.includes('swim')""",
    )
    edit(
        field,
        "const starting=missing,maximum=2*missing;",
        """const starting=missing,maximum=2*missing;
  if(d.w.routes)return routes.crew(d,a,c,missing,dc,{
    fresh, endTurn, medicine:dc=>check(d,'Medicine',dc,{time:false}),
    healing:(v,dist)=>healing(a,d,v.target.hp,v.target.p.hp,dist,true,true,true),
    area:(group,pos)=>betterArea(massPlan(a,group,pos,true,true,['Holy Nova','Mass Healing Word','Mass Cure Wounds','Mass Heal']),summerPlan(a,group,pos,true)),
    castGroup:best=>groupCast(a,best,d.r)
  });""",
    )
    for actor, day in [("a", "day"), ("target", "d")]:
        old = f"barbsTest({actor},{day}.r,20,{actor}.p.save[1])?Math.floor(dam/2):dam"
        edit(
            high,
            old,
            f"{day}.w.routes?routes.dexHalf({day},{actor},dam,(mod,edge)=>barbsTest({actor},{day}.r,20,mod,edge)):({old})",
        )
    edit(scenes, "if(first)d.rest();", """if(first&&!(d.w.routes&&d.w.rite&&routes.rite(d)))d.rest();""")
    return files
