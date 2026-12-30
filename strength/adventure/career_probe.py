"""Integration probes on the real generated classes and encounter modules."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from . import career_replay as trial
from . import revision
from ..function.cold_context import Cold
from ..function.kernel import materialize
from ..storage import ROOT


def probe(work):
    if work.resolve().is_relative_to(ROOT) or any(work.iterdir()):
        raise ValueError('use an empty directory outside the project')
    job=trial.prepare(work)
    if len(job)!=1100 or len({(l,k)for l,_,k,_ in job})!=len(job):
        raise ValueError('incomplete career comparisons')
    with Cold(work/'compare') as cold:
        cold.ensure_program('standard')
        frozen=materialize(cold,'named',historical_named=True)
        new=revision.materialize(cold,'named',work/'engines')
        if (frozen/'tier-adventure-days/trial/career-turn.mjs').exists():
            raise ValueError('changed historical executable')
        plan=json.loads((work/'plan.json').read_bytes())
        if new.name!=plan['engines']['named']:
            raise ValueError('stale named runtime')
    # Instrument only an extra copy. Exercise calls with fixed attack rolls
    # through the real hit check, dice, HP deduction and resource ledger.
    code=shutil.copytree(new,work/'probe')/'tier-adventure-days/trial'
    with (code/'combat.mjs').open('a')as f:
        f.write('\nexport { physical };\n')
    subprocess.run(['node',str(ROOT/'tests/career_probe.mjs'),str(work)],check=True)


if __name__=='__main__':
    probe(Path(sys.argv[1]))
