"""A paid standby on the last available turn. The rule only releases on arrival."""

from . import grasp_edition as native
from .aid_edition import seal
from .cove_eye_edition import install
from .live_pilot import HERE
from .validation import verify_bundle

NEW = ("grasp_wait.mjs",)
EDITS = (
    "contest_rounds.mjs",
    "grasp_action.mjs",
    "turn_authority.mjs",
    "vigil_relay.mjs",
    "vigil_sequence.mjs",
)


def build(src, out, uid, member):
    engine = native.build(src, out, uid, member)
    files = {k: (engine / k).read_bytes() for k in verify_bundle(engine, engine.name)}
    files["grasp_wait.mjs"] = (HERE / "grasp_wait.mjs").read_bytes()
    install(
        files,
        "grasp_action.mjs",
        [
            (
                "    adapters: [inspire, rage, close, wrench],",
                """    adapters:[inspire,rage,close,wrench],
    opportunity,wrench,give(v){assert.ok(!given);given=v;},""",
            )
        ],
    )
    install(
        files,
        "turn_authority.mjs",
        [
            (
                "      if (plan.rest) return !r.active;",
                """      if (plan.rest) return !r.active;
      if(plan.channel==='reaction'&&plan.release==='grasp:visible-on-arrival'&&['wizard','cleric'].includes(id))
        return !r.active&&r.m.actor.react&&!r.m.actor.dead&&r.m.actor.hp>0;""",
            )
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "import assert",
                "import {window} from './grasp_wait.mjs';\nimport assert",
            ),
            (
                "  const single=",
                "  const responseWindow=window(h,access,W,events,option);\n  const single=",
            ),
            (
                "      if (back || collision) return null;",
                """      if (back || collision) return null;
      if(!departed&&id===B){const give=find(v,responseWindow.inspire.id);if(give)return give;}""",
            ),
            (
                "        if (!departed) return 'unavailable';",
                """        if (!departed) return 'unavailable';
        if (u.id===B)responseWindow.resolve(s);""",
            ),
            (
                "adapters:[...option.adapters,",
                "prime:responseWindow.prime,adapters:[...responseWindow.adapters,...option.adapters,",
            ),
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            ("  b.addWizard(member(rider),rider);", ""),
            (
                "  d.advance('before-pilot');",
                """  b.addWizard(member(rider),rider);
  v.prime(s,d,start,turn);
  d.advance('before-pilot');""",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "import assert",
                "import {tieRole,pairing} from './grasp_wait.mjs';\nimport assert",
            ),
            (
                "  const roll = (key, n) => die(round + '/' + owner + '/' + key, n);",
                """  let tie=null;
  const roll = (key,n)=>{const address=round+'/'+owner+'/'+key;return die(tie?pairing(address):address,n);};""",
            ),
            (
                "|| a.id.localeCompare(b.id)",
                "|| (tie?tieRole(a,b,tie):a.id.localeCompare(b.id))",
            ),
            ("addWizard(actor,id){", "addWizard(actor,id,policy){tie=policy;"),
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "b.addWizard(member(rider),rider);",
                "b.addWizard(member(rider),rider,s.league.vigil.tie);",
            )
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "prime:responseWindow.prime,",
                "tie:h.situation.grasp.tie,prime:responseWindow.prime,",
            )
        ],
    )
    return engine.name, seal(out, files)
