"""Cold conditional workshop edition. No modification of the addressed Party."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import party_edition, turn_rules, workshop_rules
from .live_pilot import ROOT, HERE, encode, sha, tree
from .native_edition import once

PICKS = [f'{c}:17:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]


def shield_inventory(raw):
    """Local edition only: one equipped bit on the actual stock item, not a second hand ledger."""
    if sha(raw) != '0327c35e487d4c0d5285687166b811c6f0eb43aebdbcb9821330632923f46a2f':
        raise ValueError('review physical custody before deriving shield operation')
    raw = once(raw, b'    stock.set(item.id,item);', b'''    if(item.uid==='Shield|XPHB'||item.shield===true||Object.hasOwn(item,'equipped')){
      check(item.uid==='Shield|XPHB'&&item.sourceRef==='5etools-src/data/items-base.json#/baseitem/175'&&
        item.kind==='plain'&&item.quantity===1&&item.hands===1,'unbound shield identity');
      // Legacy held + shield:true represented an in-use shield. A mere UID does not.
      if(!Object.hasOwn(item,'equipped'))item.equipped=item.held&&item.shield===true;
      check(typeof item.equipped==='boolean'&&(!item.equipped||item.held),'invalid shield equipment state');
    }
    stock.set(item.id,item);''')
    raw = once(raw, b'held(id).some(x=>x.shield===true)', b'held(id).some(x=>x.equipped===true)')
    raw = once(raw, b"const kinds=['hold','stow','give','drop','take'];",
               b"const kinds=['hold','stow','give','drop','take','doff-shield'];")
    raw = once(raw, b"      if(kind==='take')return", b"""      if(kind==='doff-shield')return x.equipped===true&&x.held&&x.holder===id;
      if(x.equipped===true)return false;
      if(kind==='take')return""")
    return once(raw, b"        if(kind==='hold'||kind==='stow')x.held", b"""        if(kind==='doff-shield')x.equipped=false;
        else if(kind==='hold'||kind==='stow')x.held""")


def local_party(parent, work):
    # Party's module-local custody WeakMaps must be shared by every importer.
    # Specialize the factory BEFORE opening the one Party, in a fresh address.
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'party'
        shutil.copytree(parent, stage)
        (stage/'manifest.json').unlink()
        inv = stage/'adventure/casting_inventory.mjs'
        inv.write_bytes(shield_inventory(inv.read_bytes()))
        manifest = encode(tree(stage))
        (stage/'manifest.json').write_bytes(manifest)
        out = work/sha(manifest)
        if not out.exists():
            stage.rename(out)
        elif tree(out) != tree(stage):
            raise ValueError('changed local inventory edition')
        return out


def build(work):
    rules = workshop_rules.sources()
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    parent = party_edition.build(work, PICKS)
    before = tree(parent)
    native = local_party(parent, work)
    packet = json.loads((native/'packet.json').read_bytes())
    turns = turn_rules.evidence(native, packet['nativePath'], parent=native.name)
    raw = (HERE/'session.mjs').read_bytes()
    if sha(raw) != '8b3cfe771bf89ea118e7fdbf0fb6cb43f2637f7b73e3e87d46f800416fcc7cc7':
        raise ValueError('review Session before deriving workshop own-turn lane')
    files = {n:(HERE/n).read_bytes() for n in ('workshop.mjs','workshop_actors.mjs','workshop_geometry.mjs','workshop_policy.mjs','turn_authority.mjs')}
    files['session.mjs'] = once(turn_rules.session(raw, standalone=True),
        b"} else if (e.kind === 'transfer') {", b"""} else if (e.kind === 'conditional-entry') {
        requireThat(adapter.id === 'conditional-entry' && next.get(e.id)?.kind === 'actor' &&
          next.get(e.id).zone === 'prior' && ['13','11c'].includes(e.to), 'invalid conditional entry');
        next.set(e.id, {...next.get(e.id), zone:e.to});
      } else if (e.kind === 'transfer') {""")
    files['own-turn-binding.mjs'] = turn_rules.binding('../'+native.name+'/'+packet['nativePath'],
        '../'+native.name+'/'+turns['healing']['path'], turns)
    card_path = ROOT/'docs/work-notes/tier-adventure-days/cards.json'
    card = json.loads(card_path.read_bytes())['cards'][18]
    if sha(card_path.read_bytes()) != 'cfcac7b6303d548721fbf113d8b6cb1acb270cee2ed8413bc35143107b35f565' or sha(encode(card)) != 'c2804e4505f4ede531a83bc628756082863bc8d890635d9e4d1dae1af52cbd3e':
        raise ValueError('changed 4D contract')
    files['workshop.json'] = encode(dict(native=native.name, originalParty=parent.name, picks=PICKS, rules=rules,
        card=dict(ref='docs/work-notes/tier-adventure-days/cards.json#/cards/18',row=card),
        sourcesCommit=workshop_rules.COMMIT, producer=sha(Path(__file__).read_bytes()),
        rulesProducer=sha(Path(workshop_rules.__file__).read_bytes()), sessionParent=sha(raw),
        complete=False,rankEligible=False))
    manifest = encode({n:sha(b) for n,b in sorted(files.items())})
    files['manifest.json'] = manifest
    out = work/sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'edition'
            stage.mkdir()
            for n,b in files.items(): (stage/n).write_bytes(b)
            stage.rename(out)
    if set(out.iterdir()) != {out/n for n in files} or any((out/n).read_bytes()!=b for n,b in files.items()) or tree(parent)!=before:
        raise ValueError('changed workshop or original Party edition')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
