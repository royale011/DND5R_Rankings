"""Check three additional assumptions against the same signed endpoints."""

import gzip
from probe import HERE, packed, sha, atomic_bytes
import probe

original = probe.instruments


def extra(path, variant):
    original(path, variant)
    if variant == "cunning":
        f = path / "tier-adventure-days/trial/scenes.mjs"
        text = f.read_text("utf8")
        line = "if(first)d.rest();\n  const otherKey="
        assert text.count(line) == 1
        text = text.replace(
            line,
            """if(first){
    const a=d.party[0],level=a.slots.findIndex((v,i)=>v<a.p.slots[i]);
    if(d.w.audit==='cunning'&&a.p.cls==='Warlock'&&a.hp>0&&level>=0&&!a.used.has('magical-cunning')){
      // One minute at the same safe point instead of taking an hour.
      // The T2 sample has a single rank of pact slots.
      const add=Math.min(a.p.slots[level]-a.slots[level],Math.ceil(a.p.slots[level]/2));
      a.slots[level]+=add;a.used.add('magical-cunning');d.tick();
      d.w.sceneCount?.('cunning');d.w.sceneCount?.('slots',add);
    }else d.rest();
  }
  const otherKey=""",
        )
    elif variant == "expert":
        f = path / "tier-adventure-days/field-trial/jobs.mjs"
        text = f.read_text("utf8")
        part = "p.level>=6&&a.bonus&&dist<=p.speed+30){"
        assert text.count(part) == 1
        text = text.replace(
            part,
            """a.bonus&&dist<=p.speed*2+(p.level>=6?30:5)){
      if(dist>p.speed+(p.level>=6?30:5))d.w.sceneCount?.('dash');""",
        )
    elif variant == "familiar":
        f = path / "tier-adventure-days/field-trial/jobs.mjs"
        text = f.read_text("utf8")
        part = "if(!c&&p.flags.teamhit?.length)edge=true;"
        assert text.count(part) == 1
        text = text.replace(
            part,
            part
            + """
    if(d.w.audit==='familiar'&&!c&&p.cls==='Wizard'&&p.ritual.has('Find Familiar')){
      // This is deliberately conditional on a living, positioned familiar.
      edge=true;d.w.sceneCount?.('help');
    }""",
        )
    else:
        raise ValueError(variant)
    f.write_text(text, "utf8", newline="\n")


if __name__ == "__main__":
    probe.inputs()
    probe.TEMP.mkdir(exist_ok=True, parents=True)
    probe.init()
    probe.instruments = extra
    tasks = [("Warlock", lv, "cunning", [9]) for lv in (5, 7, 9, 10)]
    tasks.extend(("base:Expert Sidekick/TCE", lv, "expert", [(9, 0)]) for lv in (5, 10, 14, 17, 20))
    tasks.extend(("Wizard", lv, "familiar", [(9, 0)]) for lv in (5, 9, 14, 17))
    results = []
    for task in tasks:
        q = probe.measure(task)
        diff = max(abs(r["before"] - r["signed"]) for r in q["rows"])
        print(task, diff, flush=True)
        assert diff < 1e-8
        results.append(q)
    out = dict(
        source=sha(HERE / "follow_up.py"), engine=sha(HERE / "probe.py"), edition=probe.EDITION, results=results
    )
    atomic_bytes(HERE / "follow_up.json.gz", gzip.compress(packed(out).encode(), mtime=0))
