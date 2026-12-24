"""Off-turn, interruptible attack windows for a prepared Shield in 2E."""

import sys
from pathlib import Path

from . import controlled_rules, rejoin
from . import horizon_exile as prior
from . import horizon_tail as base
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = base.PARENT
NATIVE = "5fd1aa206042a17ac7743f1ee56fd0580577fe8052ffb587cb2b38b2c416a0a5"


def bridge(root):
    f = opened(root / "vault" / NATIVE)
    p = "adventure/native_payments.mjs"
    path = "runtime/standard/tier-adventure-days/trial/"
    _, f[p] = controlled_rules.transform(
        f[path + "actors.mjs"], f[p], f[path + "healing.mjs"]
    )
    f["adventure/controlled-trigger.mjs"] = controlled_rules.HOOK
    # Only the synchronous guard transaction below can enter this scope.
    # An open exploration window does not turn an enemy attack into your turn.
    change(
        f,
        p,
        [
            ("const offTurn=reacting&&!a.special.onTurn;", "const offTurn=reacting;"),
            (
                "if(!a.special.onTurn)a.slotTurn=priorOwnSlot;",
                "a.slotTurn=priorOwnSlot;",
            ),
        ],
    )
    return seal(root / "vault", f)


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "wrong spell state")
    f = opened(p)
    target = bridge(root)
    for name in ("own-turn-binding.mjs", "doomvault.json", "doomvault-native.mjs"):
        require(NATIVE.encode() in f[name], "missing family " + name)
        f[name] = f[name].replace(NATIVE.encode(), target.name.encode())
    f["shield.json"] = encode(read("spells/spells-xphb.json", "/spell/304"))
    change(
        f,
        "session.mjs",
        [
            (
                "  declareOpportunity(opportunity) {",
                """  canReactNow(id){return !this.#occupiedBy(id,'reaction');}
  declareOpportunity(opportunity) {""",
            )
        ],
    )
    change(
        f,
        "turn_authority.mjs",
        [
            (
                "      if (plan.rest) return !r.active;",
                """      if(plan.afterEnemyHit&&plan.channel==='reaction'&&plan.occupancy===0)
        return id==='wizard'&&r.m.actor.react&&!resting(id);
      if (plan.rest) return !r.active;""",
            )
        ],
    )
    m = "doomvault_approach.mjs"
    f[m] = (
        f"import {{atTrigger}} from '../{target.name}/adventure/controlled-trigger.mjs';\n".encode()
        + f[m]
    )
    raw = f[m].decode()
    i = raw.index("    npcAction('2e-guard-attack',")
    j = raw.index("      const id=ctx.actorId,{target}", i)
    k = raw.index("      // Custody changes", j)
    l = raw.index("      if(limited){", k)
    end = raw.index("    npcAction('follow-white'", l)
    evaluate = (
        raw[j:k]
        .replace(
            "        checks.push(q);",
            """        const hitBeforeShield=shieldOnHit(q,i);
        checks.push(q);""",
        )
        .replace(
            "const amount=q.hit?damageRoll(spec,q.critical,lane('guard',id,now,i)):0;",
            """// Keep later damage faces paired even when this hit is cancelled.
        const original=hitBeforeShield||q.hit?damageRoll(spec,q.critical,lane('guard',id,now,i)):0;
        const amount=q.hit?original:0;""",
        )
    )
    apply = raw[l:end].rsplit("    });", 1)[0]
    code = (
        """    installShield(adapters,mutation,yes);
    npcAction('2e-guard-attack',REF,id=>guardAttack(id),ctx=>{
      if(pendingBlow)throw Error('unresolved attack');
      return yes([],{actorId:ctx.actorId,attempt:ctx.attempt});
    },(ctx,{payload})=>{pendingBlow={...payload};});
    adapters.push(mutation('settle-volley',REF,{
      world(ctx){
        if(!pendingBlow||pendingBlow.actorId!==ctx.attempt.id||!pendingBlow.resolved)throw Error('missing blow');
        const {hits,remaining,u,checks,target,steps,limited}=pendingBlow.resolved;
        const drops=[...remaining].filter(([,hp])=>!hp).flatMap(([g])=>[...held.get(g)]);
        return yes(stageHits(hits,drops),{hits,u,target,steps,limited},[...checks,...(u?[u.check]:[])]);
      },
      apply(_ctx,{payload:{hits,u,target,steps,limited}}){
        const ctx=pendingBlow;
        pendingBlow=null;
"""
        + apply
        + """      }
    }));
"""
    )
    helper = (
        (HERE / "vault_reaction.js.inc").read_text()
        + """
  function completeGuard(idNow){
    if(!pendingBlow||pendingBlow.actorId!==idNow)throw Error('uncommitted strike');
    const ctx=pendingBlow;
"""
        + evaluate
        + """
    pendingBlow.resolved={hits,remaining,u,checks,target,steps,limited};
    const s=session();
    s.schedule({at:clock(),adapterId:'settle-volley',sourceRef:REF,id});
    s.advanceTo(clock());
    if(pendingBlow)throw Error('attack still pending');
  }
"""
    )
    start = "  function install({adapters,ordinary,mutation,yes}){"
    change(
        f,
        m,
        [
            (raw[i:end], code),
            (start, helper + start),
            (
                "if(q){s.start(q);s.advanceTo(clock());}",
                "if(q){s.start(q);s.advanceTo(clock());if(op==='2e-guard-attack')completeGuard(id);}",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = prior.driver().replace("proposal:{exile:", "proposal:{shield:q.shield,exile:")
    return s.replace(
        " return {q,banish,",
        """ const windows=r.history.filter(e=>e.kind==='shield-window');
 const guardHits=audit.filter(e=>e.type==='completion'&&e.adapterId==='2e-guard-attack').map(e=>[e.at,e.actorId]);
 const counters=audit.filter(e=>e.type==='completion'&&e.adapterId==='cast-shield')
    .map(e=>[e.at,e.actorId,e.channel,e.declaration.opportunityId,e.payment.cost.rank,e.declaration.grantId]);
 return {q,windows,guardHits,counters,banish,""",
    )


def cases(
    records, plans=("off", "hidden", "open", "second", "briefed", "reserve", "blocked")
):
    for mode in plans:
        for q in prior.cases(records, ["local"]):
            if mode != "hidden" and q["seed"] % 4:
                continue
            if mode in ("briefed", "reserve", "blocked"):
                yield q | {
                    "arm": mode,
                    "boost": 4 if mode == "briefed" else 0,
                    "omit": "rogue" if mode == "briefed" else "none",
                    "exile": "blocked" if mode == "blocked" else None,
                    "shield": "hidden",
                }
            else:
                yield q | {"shield": mode}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "shields", list(cases(rejoin.frozen()))
    )
