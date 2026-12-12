"""Remove simulator-horizon priors only from derived party-battle modules.

The loop limit remains an observation bound. Explicit source-declared urgency,
actual round numbers, elapsed-time effects, resource debits and recovery remain.
This is a policy-input correction, not a new D&D effect or an observation model;
enemy HP/defense-aware selection is still an explicitly unresolved limitation.
"""
from __future__ import annotations

from pathlib import Path

from .live_pilot import ROOT, sha

EDITION = 'adventure-native-combat-horizon-v1'
EVIDENCE = 'adventure/combat-horizon.json'
POLICY = '.codex/skills/official-dnd-ranking-review/references/adventure-strategies.md'
POLICY_SHA256 = 'a5a70d88d98572b05186ca188fda111efde0c4f5d66a5c5dd63672a8d0263e4f'
MODULES = {
    'combat.mjs': 'f4db3bf7f350b0bddd4b1c06188a29129f46231884a25dd4352399679c8d7964',
    'parity_actions.mjs': '83c5444aa9e6166f35de57c65f70529c160346e24b059e3bf011772db66b8817',
    'parity_other_actions.mjs': '6ca82e3c496c39e628787c05a76128517182e3b2af14786a3465d4e839f34e95',
    'parity_pugilist.mjs': '778b6c97c235f07061186e7bfbd6f9ee609b94a1b1a79701c32b12ffaa42c2aa',
    'parity_shapes.mjs': '6e46ef195a85063ce3b4f7bb4e066f9df085ec80c872922613e9547807809ebd',
}
# Complete old function spans, not only the replaced line. Full module pins
# additionally prevent new consumers outside these reviewed spans going unseen.
BODIES = {
    'combat.mjs': {
        'battle': (b'export function battle(', b'\nimport {rawAttack,beforeStrikes,',
                   'fd910a9566d2f320f4caac238196b5c529d5d61cbd058f290b82be0e6425f899'),
    },
    'parity_actions.mjs': {
        'bind': (b'export function bind(', b'export function beginTurn(',
                 '190ff55bcdfd6ae4bed89d7510c8230a7a94ddf728822d0d7a0d8911e0c13da2'),
        'beforeAction': (b'export function beforeAction(', b'export function damageFactor(',
                         '1f57710d603ed24bcc675ac305ee9006348f98206437baf3a18096abe1bf848c'),
    },
    'parity_other_actions.mjs': {
        'releaseMark': (b'export function releaseMark(', b'export function prepare(',
                        '4bd80eb719a0ddb74fcb3c5c526e6d84c69cc8c5b09b869a64e12d6aa3bf867a'),
    },
    'parity_pugilist.mjs': {
        'prepare': (b'export function prepare(', b'export function incoming(',
                    'a16b2e344bf15ff645ee06e5560d78eb0591ad358c878bbbaf8e0a6dccccf3aa'),
        'subclassAction': (b'export function subclassAction(', b'export function counter(',
                           '91775e96ecf4a74298fec05da870e890032bbc8bdab75641bcc6435adde21123'),
    },
    'parity_shapes.mjs': {
        'action': (b'export function action(', b'export function resistance(',
                   'a9ba89c63464d4befddef448d7397ce5eef6e371f0e5f2ece5b5da327f87a323'),
    },
}


def _span(source: bytes, start: bytes, end: bytes) -> bytes:
    if source.count(start) != 1 or source.count(end) != 1 or source.index(start) >= source.index(end):
        raise ValueError('unreviewed combat horizon function boundaries')
    return source[source.index(start):source.index(end)]


def _replace(source: bytes, old: bytes, new: bytes, count: int = 1) -> bytes:
    if source.count(old) != count:
        raise ValueError('unreviewed combat horizon seam: ' + repr(old))
    return source.replace(old, new)


def transform(sources: dict[str, bytes]) -> tuple[dict[str, bytes], dict]:
    """Pure, source-pinned overlay; write returned bytes only in a new sibling."""
    if set(sources) != set(MODULES):
        raise ValueError('complete reviewed horizon module set required')
    policy = (ROOT / POLICY).read_bytes()
    if sha(policy) != POLICY_SHA256:
        raise ValueError('unreviewed adventure information policy')
    normalized = {name: raw.replace(b'\r\n', b'\n') for name, raw in sources.items()}
    for name, expected in MODULES.items():
        if sha(normalized[name]) != expected:
            raise ValueError('unreviewed horizon module: ' + name)
        for function, (start, end, digest) in BODIES[name].items():
            if sha(_span(normalized[name], start, end)) != digest:
                raise ValueError('unreviewed horizon function: ' + name + ':' + function)

    changed = dict(normalized)
    b = changed['combat.mjs']
    b = _replace(b, b"  const o={rounds:3,ids:all,choke:false,pursuit:false,reach:30,job:'combat',...options};",
                 b"  const o={rounds:3,ids:all,choke:false,pursuit:false,reach:30,job:'combat',...options};\n"
                 b"  // Only the scheduler sees the simulation cutoff; it is not a PC forecast.\n"
                 b"  const decisionOptions={...o};delete decisionOptions.rounds;")
    b = _replace(b, b'  if(parity.bind(day,foes,o.ids,{...o,newEncounter:true})){day.parityRounds=o.rounds;}',
                 b'  parity.bind(day,foes,o.ids,{...decisionOptions,newEncounter:true});')
    b = _replace(b, b'{...o,urgent:o.urgent||r===o.rounds}', b'{...decisionOptions,urgent:o.urgent}', 2)
    b = _replace(b, b'urgent:o.urgent||r===o.rounds', b'urgent:o.urgent')
    b = _replace(b, b'control(day,index,alive,o)', b'control(day,index,alive,decisionOptions)')
    b = _replace(b, b"o.healer&&r===1&&a.policy===2&&o.rounds>=3&&o.ids.length>=2",
                 b"o.healer&&r===1&&a.policy===2&&o.ids.length>=2")
    changed['combat.mjs'] = b

    b = changed['parity_actions.mjs']
    b = _replace(b, b'    day.parityRounds=opt.rounds??day.parityRounds;\n', b'')
    b = _replace(b, b'pug.prepare(a,foes,{...opt,rounds:day.parityRounds})', b'pug.prepare(a,foes,opt)')
    changed['parity_actions.mjs'] = b

    b = changed['parity_pugilist.mjs']
    b = _replace(b, b'const exposed=ctx.rounds>1||a.hp<a.p.hp*.65||ctx.urgent&&m.cr>=n*.65;',
                 b'const exposed=a.hp<a.p.hp*.65||ctx.urgent&&m.cr>=n*.65;')
    b = _replace(b, b'(day.parityRounds>1||e.hp>40)&&spend', b'e.hp>40&&spend')
    changed['parity_pugilist.mjs'] = b

    b = changed['parity_other_actions.mjs']
    b = _replace(b, b" if(st.Enspell===mark&&a.p.level>=11&&e.hp>12*mark.rank&&day.parityRounds>1&&!opt.lastRound)return;",
                 b" // Explicit urgency above, not a simulation cutoff, governs this legal release.")
    changed['parity_other_actions.mjs'] = b

    b = changed['parity_shapes.mjs']
    b = _replace(b, b'   if((day.parityRounds??1)<2&&a.hp>a.p.hp*.5)return false;',
                 b'   // Known form, actual costs and utility below decide; no forecast from a loop limit.')
    changed['parity_shapes.mjs'] = b
    if any(b'parityRounds' in b for b in changed.values()):
        raise ValueError('unreviewed remaining parity horizon consumer')

    modules = {}
    for name, b in changed.items():
        modules[name] = dict(originalSha256=sha(sources[name]), reviewedLfSha256=MODULES[name],
                            derivedSha256=sha(b), functions={
            function: dict(originalLfSha256=digest, derivedLfSha256=sha(_span(b, start, end)))
            for function, (start, end, digest) in BODIES[name].items()})
    return changed, dict(
        edition=EDITION, producerSha256=sha(Path(__file__).read_bytes()),
        policy=dict(path=POLICY, sha256=POLICY_SHA256, text=policy.decode('utf-8'),
                    basis='Project knowledge boundary, not a new spell or class rule'),
        modules=modules, bodyHashNewlines='LF',
        removed=['Three last-simulation-round urgency promotions',
                 'Prayer of Mending minimum simulated encounter length as a selection gate',
                 'Parity horizon cache and forwarding; all four strategy consumers are edited explicitly',
                 'Horizon-based Dig Deep/Fists of Faith triggers, Enspell release deferral and Shapechange veto'],
        preserved=['Explicit source-declared and actor-known urgent input',
                   'Actual round number, iteration cutoff, Session deadline and initiative',
                   'ownerTurns/until effect durations, mark expiry, recovery and resource payment',
                   'Source Actor/IO, enemy resolution, damage/save RNG and all other selection conditions'],
        remaining=['Enemy exact HP, defenses and other hidden-statistics-aware choices still need separation',
                   'Legacy effect/acquisition gaps remain; bundled extension edits grant no new identity or capability',
                   'This horizon-only correction does not complete P1 or qualify any ranking'],
    )
