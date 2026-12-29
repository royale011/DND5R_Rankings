"""A strict guard-attack slice in the *live* public 2E run, plus all drawn faces."""

from strength.adventure.chain_catalog import require
from compact import apply, piece
import hashlib


def prepare(files, engine):
    path = "runtime/standard/tier-adventure-days/trial/actors.mjs"
    require(
        hashlib.sha256(engine[path]).hexdigest()
        == "b6e79d74daae674ab6ecad6deea60b9ff8d76ed6fab73b3955b8412d9a13376a",
        "dice engine",
    )
    s = engine[path].decode()
    s = apply(
        s,
        "export class Dice {",
        """const diagnostic=globalThis.__vaultTiming={rolls:0,uniform:0,ns:0};
export class Dice {""",
    )
    s = apply(
        s, "uniform() {let x=this.x;", "uniform() {diagnostic.uniform++;let x=this.x;"
    )
    s = apply(
        s,
        "die(s) {return 1+Math.floor(this.uniform()*s);}",
        """die(s) {
      const tick=process.hrtime.bigint();
      const value=1+Math.floor(this.uniform()*s);
      diagnostic.ns+=Number(process.hrtime.bigint()-tick);diagnostic.rolls++;
      return value;
    }""",
    )
    engine[path] = s.encode()
    path = "doomvault_approach.mjs"
    require(
        hashlib.sha256(files[path]).hexdigest()
        == "455838e35629ffaa4afd816cc0b8e48ed2ff5e83599595122e522152820310d9",
        "different attack decisions",
    )
    s = apply(
        files[path].decode(),
        "const damageRoll=(spec,crit,dice)=>dice.sum(spec.n*(crit?2:1),spec.faces)+spec.mod;",
        "const damageRoll=actualDamage;",
    )
    s=apply(s,"damageRoll(spec,q.critical,lane('guard',id,now,i))","damageRoll(spec,q.critical,lane('guard',id,now,i),clock(),id)")
    js=apply(piece("dispatch_dice"),"function actualDamage(spec,crit,dice)", "function actualDamage(spec,crit,dice,when,who)")
    js=js[:js.index("    const packet=")]+piece("suspend")+js[js.index("    health.waitNS"):]
    files[path]=(js+s).encode()
