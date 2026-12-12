"""Materialize the opt-in solo field edition beside an intact party edition."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from . import field_rules, field_supply, party_edition
from .live_pilot import ROOT, HERE, sha, tree, encode, write, refresh_runtime_manifests
from .native_edition import once

JOBS = 'runtime/standard/tier-adventure-days/field-trial/jobs.mjs'
DRIVER = 'runtime/standard/function_vector_driver.mjs'
ROLL = 'runtime/standard/tier-adventure-days/field-trial/roll.mjs'
COLD = {JOBS:'a1a82c38858975b65fd50400cb6b9222bcefdf72cbaecbbaafe7ed2607d39dce',
        DRIVER:'a2c9eda032eb3503d5947ae55f53c5c09b4bb6d686267e784ac99ed69c4f27dd',
        ROLL:'d2214d6ac8d6d41c577c7b8c46b8adc3bb189b5dcb20935e23693dfd751932c0'}
DEFAULT = ('Cleric:5:0:0:0:0',)


def verify(path):
    manifest = (path/'manifest.json').read_bytes()
    if sha(manifest) != path.name or tree(path) != {**json.loads(manifest), 'manifest.json': path.name}:
        raise ValueError('damaged addressed field build or parent')


def install(stage):
    if any(sha((stage/p).read_bytes()) != h for p,h in COLD.items()):
        raise ValueError('review changed materialized field program before delegating')
    # Do not leave the oracle profile chooser or scalar result API reachable
    # through a field import. No fieldPlan/windowFor/prefs fallback.
    (stage/JOBS).write_bytes(b"export {dispatchField as result} from '../../../../adventure/field_bridge.mjs';\n")
    (stage/ROLL).write_bytes(b"throw Error('Use frozen party field dispatch, not standalone roll');\n")
    driver = stage/DRIVER
    b = once(driver.read_bytes(), b"import {result,windowFor} from './tier-adventure-days/field-trial/jobs.mjs';", b'')
    i, j = b.index(b'function fieldRoll('), b.index(b'function dayRoll(')
    driver.write_bytes(b[:i] + b"function fieldRoll(){throw Error('Field replay needs a frozen party member');}\n" + b[j:])
    # Register actual parties, not objects claiming the same selection/hash.
    # Track genuine completion even for classes without a changeable spell.
    p = stage/'adventure/party_source.mjs'
    b = once(p.read_bytes(), b'  return Object.freeze({edition:E.address,sourceSnapshot,actors:',
             b'  const party=Object.freeze({edition:E.address,sourceSnapshot,actors:')
    b = once(b, b'r.finished=null;}', b'r.finished=null;r.fieldRest=null;}')
    b = once(b, b'r.window=r.sel.martial?null:e;return result;',
             b'r.fieldRest=r.finished===handle?e:null;r.window=r.sel.martial?null:e;return result;')
    marker = b"not task effect or acquisition coverage'})});"
    p.write_bytes(once(b, marker, marker + b'''
  fieldParties.set(party, Object.freeze({seal:closeWindows, window:id=>rows.get(id).fieldRest,
    inventory:id=>rows.get(id).member.inventory}));
  return party;''') + b'''
const fieldParties=new WeakMap();
// Referee only, never part of a role view.
export function fieldPartyBinding(party){const b=fieldParties.get(party);check(b,'not an enrolled child party');return b;}
''')
    # Opt in to actual gold stacks in the existing quantity transaction lane.
    # Do not maintain a field-only purse, infer GP from item tags, or change
    # ordinary stock (potions etc.) in the party ancestor.
    p = stage/'adventure/casting_inventory.mjs'
    b = once(p.read_bytes(), b"const recognized=x=>x?.kind==='plain'&&def.uids.includes(x.uid);", b'''const coin=def.kind==='gold';
       check(!coin||def.unit==='gp'&&def.uids.length===1&&def.uids[0]==='GP','exact GP definition required');
       const recognized=x=>coin?x?.kind==='gold'&&x.valueCp===100:x?.kind==='plain'&&def.uids.includes(x.uid);
       const unit=x=>coin?'gp':x.quantityUnit;''')
    b = once(b, b'x.quantityUnit!==def.unit)return', b'unit(x)!==def.unit)return')
    b = once(b, b'quantityUnit:x.quantityUnit??null,held:x.held', b'quantityUnit:unit(x)??null,held:x.held')
    b = once(b, b'own.some(x=>x.quantityUnit!==def.unit', b'own.some(x=>unit(x)!==def.unit')
    p.write_bytes(once(b, b'itemId:x.id,uid:x.uid,unit:def.unit,', b"itemId:x.id,uid:coin?'GP':x.uid,unit:def.unit,"))


def build(work, picks=DEFAULT, **initial_choices):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    if any(p.split(':')[2] != '0' for p in picks):
        raise ValueError('select the pre-briefing baseline, not a duty window')
    data = field_rules.evidence()
    civil = field_supply.evidence()
    parent = party_edition.build(work, picks, **initial_choices)
    verify(parent)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'field'
        shutil.copytree(parent, stage)
        (stage/'manifest.json').unlink()
        install(stage)
        for name in ('field_bridge.mjs', 'field_policy.mjs', 'field_supply.mjs'):
            write(stage/'adventure'/name, (HERE/name).read_bytes())
        write(stage/'adventure/field.json', encode(dict(**data, edition='solo-field-v2', parent=parent.name,
              cold=COLD, rankEligible=False, producer=sha(Path(__file__).read_bytes()),
              evidenceProducer=sha(Path(field_rules.__file__).read_bytes()),
              civilRules=civil, civilEvidenceProducer=sha(Path(field_supply.__file__).read_bytes()))))
        refresh_runtime_manifests(stage)
        manifest = encode(tree(stage))
        out = work/sha(manifest)
        write(stage/'manifest.json', manifest)
        if not out.exists():
            stage.rename(out)
        verify(out)
        verify(parent)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    parser.add_argument('--pick', action='append')
    args = parser.parse_args()
    print(build(args.work, args.pick or DEFAULT))
