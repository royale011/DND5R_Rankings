"""Opt-in rollout addenda for the two grid scenarios. Keep source-exact predecessors."""

import json

from . import aftermath_edition as parent
from . import aftermath_evidence as old
from .cove_eye_edition import install
from .field_profiles import require

IMPORT = "import {windowOf,scoped} from './draw_scopes.mjs';\n"


def bind(body, day):
    parent.add(body, "draw_scopes.mjs")
    if day == "2A":
        target = "adventure/giants_turns.mjs"
        body[target] = IMPORT.encode() + body[target]
        install(
            body,
            target,
            [
                (
                    "before(boundary,now,positions){frame=",
                    """before(boundary,now,positions){
            windowOf(day,boundary.kind,boundary.round,boundary.index??'-');
            frame=""",
                ),
                (
                    "const before=life(a),face=day.r.die(20)",
                    "const before=life(a),face=scoped(day,day.r,'death',r.id).die(20)",
                ),
                (
                    "const hours=day.r.die(4)",
                    "const hours=scoped(day,day.r,'recovery',r.id).die(4)",
                ),
                (
                    "const raw=day.r.sum(2,6);",
                    "const raw=scoped(day,day.r,'burst',target.id).sum(2,6);",
                ),
                (
                    "const faces=automatic?[]:[day.r.die(20)]",
                    "const saveDice=scoped(day,day.r,'save',r.id,index),faces=automatic?[]:[saveDice.die(20)]",
                ),
                ("faces.push(day.r.die(20))", "faces.push(saveDice.die(20))"),
                (
                    "const t=target.actor,d=day.r,adv=",
                    "const t=target.actor,d=scoped(day,day.r,opportunity?'reaction':'action',r.id,target.id,w.name),adv=",
                ),
                (
                    "const raw=day.r.die(6);",
                    "const raw=scoped(day,day.r,'burn',r.id).die(6);",
                ),
                (
                    "const q=dieAttack(day.r,4,11),before=b.hp,raw=q.hit?day.r.sum(",
                    "const dg=scoped(day,day.r,'building',r.id,b.id),q=dieAttack(dg,4,11),before=b.hp,raw=q.hit?dg.sum(",
                ),
                (
                    "a=pc.actor,d=day.rd[i],w=",
                    "a=pc.actor,d=scoped(day,day.rd[i],'player',i,name,id),w=",
                ),
                (
                    "rolled=day.rd[i].sum(2*rank,4)",
                    "rolled=scoped(day,day.rd[i],'word',i,t.id).sum(2*rank,4)",
                ),
            ],
        )
        target = "adventure/aftermath_aid.mjs"
        body[target] = IMPORT.encode() + body[target]
        install(
            body,
            target,
            [
                (k, "scoped(day,day.rd[i],'" + n + "',i,t.id)." + k.split("].")[1])
                for k, n in (
                    ("day.rd[i].sum(2 * rank, 4)", "word"),
                    ("day.rd[i].sum(2 * rank, 8)", "touch"),
                    ("day.rd[i].die(20)", "medicine"),
                )
            ],
        )
    elif day == "4A":
        target = "adventure/icecrown_npcs.mjs"
        body[target] = IMPORT.encode() + body[target]
        install(
            body,
            target,
            [
                (
                    "owner=order[step%n].id;frame=[];",
                    "owner=order[step%n].id;windowOf(day,'turn',round,owner);frame=[];",
                ),
                (
                    "owner=id;round=ownRound;frame=[];",
                    "owner=id;round=ownRound;windowOf(day,'return',round,owner);frame=[];",
                ),
                (
                    "a.deathSave(day.rd[a.sccIndex])",
                    "a.deathSave(scoped(day,day.rd[a.sccIndex],'death',id))",
                ),
                (
                    "const face=advantage&&disadvantage?barbsFace(dragon,day.r,0,true):ownFace(dragon,day.r,",
                    "const strikeDice=scoped(day,day.r,'dragon',action,e.id),face=advantage&&disadvantage?barbsFace(dragon,strikeDice,0,true):ownFace(dragon,strikeDice,",
                ),
                (
                    "const damage=hits()?day.r.sum(",
                    "const damage=hits()?strikeDice.sum(",
                ),
            ],
        )
        target = "adventure/icecrown_finish_policy.mjs"
        body[target] = IMPORT.encode() + body[target]
        install(
            body,
            target,
            [
                (
                    "ownFace(a,roll(id),adv?1:0)",
                    "ownFace(a,scoped(day,roll(id),'save',by,action,id,ability),adv?1:0)",
                ),
                (
                    "const face=adv&&dis?barbsFace(a,roll(id),0,true):ownFace(a,roll(id),",
                    "const hitDice=scoped(day,roll(id),'action',id,target,action),face=adv&&dis?barbsFace(a,hitDice,0,true):ownFace(a,hitDice,",
                ),
                (
                    "[roll(id).sum(n*(critical?2:1),s)",
                    "[hitDice.sum(n*(critical?2:1),s)",
                ),
                ("amounts[0][0]+=roll(id).sum(", "amounts[0][0]+=hitDice.sum("),
                ("day.r.sum(10,8)", "scoped(day,day.r,'chain',e.id).sum(10,8)"),
                (
                    "a.hit(raw,day.r,false,critical)",
                    "a.hit(raw,scoped(day,day.r,'hurt',by,action,id),false,critical)",
                ),
            ],
        )
    else:
        raise ValueError(day)
    target = "adventure/party_battle.mjs"
    body[target] = (
        b"import {attach as randomize} from './draw_scopes.mjs';\n" + body[target]
    )
    install(
        body,
        target,
        [
            (
                "const day=new Day(world,profiles,level,0,'original','ordinary',seed,ticket);",
                "const day=new Day(world,profiles,level,0,'original','ordinary',seed,ticket);\n  randomize(day,'"
                + day
                + "',process.env.DRAW_RULE==='separate',process.env.DRAW_CHECK==='discard');",
            )
        ],
    )


def build(root, day, mode, plan, control):
    olddir = parent.build(root, day, mode, plan, control)
    previous = next(
        (
            n
            for (m, p, c), n in json.loads(
                (old.PUBLIC / (day + "-input.json")).read_bytes()
            )[0]["programs"]
            if (m, p, c) == (mode, plan, control)
        ),
        None,
    )
    if previous:
        require(olddir.name == previous, "different parent")
    body = parent.files(olddir)
    bind(body, day)
    return parent.seal(olddir.parent, body)
