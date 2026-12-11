"""Build a standalone content-addressed, unranked AUD transit episode."""
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import custody_events, party_edition, turn_rules
from .live_pilot import HERE, ROOT, encode, sha, tree, write
from .native_edition import once
from .module_loot_review import Sources, at

SOURCE = '59e39dfbedd660ddaa044eed05972fe52c1b1f0c'
PICKS = [c + ':15:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]
SHARED = {
    'party_edition.py': '2dedee1ec96012e311fdbcc336b519b755f34fae3edeeb1baa47d23b49d73a8f',
    'party_source.mjs': '7eafdfbcc510104d2832a8ab0c1695e5f3081352bee2d0adca3a1a3d9312d152',
    'casting_inventory.mjs': '0327c35e487d4c0d5285687166b811c6f0eb43aebdbcb9821330632923f46a2f',
    'native_payments.mjs': '69cfa3d9c3b5db7fe57bae8cc7e3f34b4808f094e98a14813219ff92a6d29fc0',
    'session.mjs': '8b3cfe771bf89ea118e7fdbf0fb6cb43f2637f7b73e3e87d46f800416fcc7cc7',
    'turn_rules.py': '99dd5d8673265102e7e6774f1565b02abae7c8fa7ec4c12015b9d163f43247d6',
    'turn_authority.mjs': '5571ea9fd6e9617dbbaaa4cd7d66dcc55556dc1debd811e6eeb9b7fc401b1504',
    'information.mjs': '383395025ccea53f690aa3e084c1fffc63c3df2a26881898a042ed9a7aa8abcd',
    'custody_events.mjs': '58937e1a4d429a8e2685ebaf89d91e9d604336b525f4a617d6f37c35254f2d46',
}
AUD = 'adventure/adventure-aud.json'
TOWER = '/adventureData/0/data/5/entries/8/entries/'
TRAVEL = '/adventureData/0/data/6/entries/9/entries/'
PINS = {
    'mages': (AUD, TOWER+'1', 'dba4523208f1e106b6f705530dd2c0fe1ca810cf0b8b814c8137c62b45df4dd4'),
    'tower': (AUD, TOWER+'3', '5c6402ccc7964c93332b0313da3c75cb10fd1cb132c553d80129abbd0be30733'),
    'calendar': (AUD, TOWER+'4/entries/5/entries/4', 'c803018af3353993ad56dfeea9824df52f5cfe55e97107763e8eaae3b9d3d7b0'),
    'bed': (AUD, TOWER+'4/entries/6/entries/6', 'fde02a357694f3bb383f6c10dd1978cb7166c20c79e6eb987a079a01565effdc'),
    'proposal': (AUD, TRAVEL+'2', '0496f4ebb95f63b6185fae03c545312dad3a4468182edfb0ef20d4e5e7fc4c47'),
    'ritual': (AUD, TRAVEL+'2/entries/5', '2fcbf92af9e77fd9f40e536a3a9154cf5817d5121bfd0af8ebaa0a7b9234276d'),
    'unfinished': (AUD, TRAVEL+'3/entries/1', 'f61b21ea8fb26d6e4e61640705bad39e9a516e3e33a8fdf4579539d49843581b'),
    'archmage': ('bestiary/bestiary-xmm.json', '/monster/38', '46be7bd63d32292612a3b308137a9cb9bdd4acf3c79f66f6fd5148d0074063a8'),
    'study': ('actions.json', '/action/41', 'f69ae7f360444c6f383aa9bc2e8994eb9ffe01c205eb22bd654e9d70b761bb1a'),
    'concentration': ('conditionsdiseases.json', '/status/2', 'be5b2601e1c4b4464bdf2ffcf825626788e928f80252afdb6fb35e704df02bef'),
}


def sources():
    source = Sources(ROOT, SOURCE)
    rows = {}
    party_edition.document.cache_clear()
    for name, (file, ptr, expected) in (PINS | custody_events.PINS).items():
        path = '5etools-src/data/'+file
        ref = party_edition.source_ref(path, ptr, {'source': 'AUD' if file == AUD else 'XMM' if name == 'archmage' else 'XPHB', 'name': name})
        obj = at(source.read(path), ptr)
        if ref['sha256'] != source.document_hashes[path]:
            raise ValueError('source changed during collection: '+path)
        if sha(encode(obj)) != expected:
            raise ValueError('unreviewed public object: '+name)
        ref['name'] = obj.get('name', name)
        rows[name] = dict(ref=ref, objectSha256=expected, row=obj)
    return rows


def install_v2(dest, packet):
    # Fail closed on the whole *installed* parent files as well as each anchor.
    # Keep all original function-engine members byte-identical; Party and turn
    # registration both import the one explicitly selected sibling Actor module.
    derived = {}

    def patch(src, target, expected, edits):
        raw = (dest/src).read_bytes()
        if sha(raw) != expected:
            raise ValueError('unreviewed installed input: '+src)
        for old, new in edits:
            raw = once(raw, old, new)
        if target == src:  # replace only the verified private staging copy
            (dest/target).unlink()
        write(dest/target, raw)
        derived[target] = dict(source=src, before=expected, after=sha(raw))

    orig = packet['nativePath']
    target = Path(orig).with_name('actors-allies-v2.mjs').as_posix()
    test = b'barbsTest(this,dice,Math.min(30,Math.max(10,Math.floor(amount/2))),this.p.save[2])'
    patch(orig, target, 'b6e79d74daae674ab6ecad6deea60b9ff8d76ed6fab73b3955b8412d9a13376a',
          [(test, test[:-1]+b'-2*this.exhaust)')])
    if sha((dest/Path(orig).with_name('barbs.mjs')).read_bytes()) != 'b74b78e031e2655554a49b740ef173f32bdf1bdc5614025b95f51d11807ef399':
        raise ValueError('unreviewed damage save dispatcher')
    patch('adventure/native.mjs', 'adventure/native.mjs', 'de29563d5dd78a3930d2f12f3340406ea9f7eda23b7787d5070308c104b50061',
          [(orig.encode(), target.encode())])
    packet['nativePath'] = target
    # Caster IO (unlike martial IO) omitted this actor-local condition.
    path = 'adventure/native_payments.mjs'
    patch(path, path, SHARED['native_payments.mjs'], [(b'dead:a.dead,incapacitated:unable()', b'dead:a.dead,exhaust:a.exhaust,incapacitated:unable()')])
    # Ordinary hold/stow/give/drop/take only change the physical ledgers of
    # the operator and (on give) recipient. Keep the internal global revision
    # for atomic reservations/automatic drops. Unbound event kinds retain the
    # conservative invalidation. spend() must compare the same stamp as read().
    path = 'adventure/casting_inventory.mjs'
    patch(path, path, SHARED['casting_inventory.mjs'], [
        (b'  function notify(kind,detail){', b'''  const personalRevision=new Map();
  const localRevision=id=>personalRevision.get(id)??0;
  function notify(kind,detail){
    const touched=['hold','stow','give','drop','take'].includes(kind)?[detail.actorId,detail.holder]:people.keys();
    for(const id of new Set(touched))if(people.has(id))personalRevision.set(id,localRevision(id)+1);'''),
        (b'return {revision,canSpeak:', b'return {revision:localRevision(id),canSpeak:'),
        (b'req.expectedRevision!==revision)return false;', b'req.expectedRevision!==localRevision(id))return false;'),
    ])
    return derived


def build(work):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT) or any(sha((HERE/f).read_bytes()) != h for f, h in SHARED.items()):
        raise ValueError('need external workspace and reviewed shared modules')
    rules = sources()
    base = party_edition.build(work, PICKS)
    before = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        packet = json.loads((dest/'packet.json').read_bytes())
        derived = install_v2(dest, packet)
        turns = turn_rules.evidence(dest, packet['nativePath'], parent=base.name)
        refs = {r['sourceId']: r for r in packet['sources']}
        for r in rules.values():
            ref = r['ref']; prev = refs.setdefault(ref['sourceId'], ref)
            if not party_edition.same(prev, ref):
                raise ValueError('source alias conflict')
        packet['sources'] = list(refs.values())
        (dest/'packet.json').write_bytes(encode(packet))
        session = turn_rules.session((HERE/'session.mjs').read_bytes(), standalone=True)
        write(adv/'session.mjs', session)
        write(adv/'own-turn-binding.mjs', turn_rules.binding(os.path.relpath(dest/packet['nativePath'], adv),
              os.path.relpath(dest/turns['healing']['path'], adv), turns))
        for f in ('turn_authority.mjs', 'custody_events.mjs', 'allies_transit.mjs', 'allies.mjs'):
            shutil.copyfile(HERE/f, adv/f)
        write(adv/'custody-event-rules.json', encode({'rules': {k: rules[k] for k in custody_events.PINS}}))
        write(adv/'allies.json', encode(dict(base=base.name, picks=PICKS, rules=rules, sourceCommit=SOURCE,
              turns=turns, shared=SHARED, derived=derived, derivedSession=sha(session), producer=sha(Path(__file__).read_bytes()), rankEligible=False)))
        manifest = encode(tree(dest)); out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if out.exists():
            if tree(dest) != tree(out):
                raise ValueError('changed addressed episode')
        else:
            dest.rename(out)
    if tree(base) != before:
        raise ValueError('parent edition changed')
    return out
