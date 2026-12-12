"""Run the unranked two-person vault relay on immutable, unedited Cold selections."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from . import field_edition, spell_day_rules
from .live_pilot import ROOT, HERE, sha

LEVELS = (3, 7, 11, 17)
BASE = ('Bard', 'Cleric', 'Druid', 'Paladin', 'Ranger', 'Sorcerer', 'Warlock', 'Wizard', 'Artificer')
SUBJECTS = BASE + ('Warlock/Fiend Patron/XPHB', 'Rogue/Arcane Trickster/XPHB')
CONDITIONS = ('blind-long', 'early-long', 'early-short', 'missed-long', 'interrupted', 'failed-study')
MAX_LEAD = 2**53 - 100_000  # reserve room in Node's exact integer clock


def pick(subject, level):
    return f'{subject}:{level}:0:0:0:0'


def batch(work, subjects, level, evidence, ritual=None):
    reader = pick('Rogue', level)
    picks = [pick(s, level) for s in subjects]
    # field_edition builds and verifies the actual party parent, with no build-edit args.
    out = field_edition.build(work, [reader, *picks])
    field = json.loads((out/'adventure/field.json').read_bytes())
    if field['project'] != evidence['project'] or field['edition'] != 'solo-field-v2':
        raise ValueError('unexpected field inputs')
    parent = work/field['parent']
    field_edition.verify(parent)
    packet = json.loads((out/'packet.json').read_bytes())
    identities = {}
    for p in [reader, *picks]:
        sel = packet['selections'][p]
        if (sel['pointer'] != '/profiles/0/alternatives/0' or sel['paid'] or sel['variant'] != 'same'
                or p != pick(sel['identity'], sel['level']) or sel['level'] != level or 'sourcePacket' in sel):
            raise ValueError('unexpected initial branch: '+p)
        identities[p] = dict(profile=sel['sourceId'], inputSha256=sel['inputSha256'], pointer=sel['pointer'],
                             print=sel['access']['subjectRef'], classPrint=sel['access']['classRef'],
                             profileSha256=sel['access']['profile_sha256'], tables=spell_day_rules.qualify_selection(sel))
    del packet
    config = dict(picks=picks, reader=reader, conditions=CONDITIONS, evidence=evidence, ritual=ritual)
    rows = json.loads(subprocess.check_output(['node', '--v8-pool-size=1', str(HERE/'spell_day.mjs'), str(out)],
                 input=json.dumps(config), text=True, timeout=120, env={**os.environ, 'UV_THREADPOOL_SIZE': '1'}))
    field_edition.verify(out)
    field_edition.verify(parent)
    expected = []
    for p in picks:
        expected.extend((p,c,None) for c in CONDITIONS)
        if ritual and p == pick('Wizard', level):
            expected.extend((p,c,arm) for c,arm in ritual['trials'])
    if [(r['pick'], r['condition'], r.get('arm')) for r in rows] != expected:
        raise ValueError('incomplete relay matrix')
    for r in rows:
        for role, p in r['roster'].items():
            if r['initial']['states'][role]['slots'] != identities[p]['tables']['slots']:
                raise ValueError('native opening pool differs from current printed row')
        r.update(parentEdition=parent.name, fieldEdition=out.name)
    return rows, identities


def execute(work, subjects=SUBJECTS, levels=LEVELS, *, ritual_lead=None, protect=()):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    for selected, allowed in ((subjects, SUBJECTS), (levels, LEVELS)):
        if not selected or len(set(selected)) != len(selected) or not set(selected) <= set(allowed):
            raise ValueError('select distinct reviewed subjects and levels')
    if ritual_lead is not None and (type(ritual_lead) is not int or not 0 <= ritual_lead <= MAX_LEAD):
        raise ValueError('ritual lead must be a representable nonnegative integer in seconds')
    if isinstance(protect, str) or any(not isinstance(n, str) or not n.strip() for n in protect):
        raise ValueError('protect requires exact nonempty ordinary spell names')
    protect = list(dict.fromkeys(protect))
    enabled = 'Wizard' in subjects and (ritual_lead is not None or bool(protect))
    evidence = spell_day_rules.evidence(ritual=enabled)
    ritual = None
    if enabled:
        lead = 0 if ritual_lead is None else ritual_lead
        trials = [(c,arm) for c in CONDITIONS for arm in ('slot-control','book-ritual')]
        if lead >= evidence['ritualTiming']['castSeconds']:
            trials.extend(('early-long',arm) for arm in ('ritual-interrupted','book-unavailable'))
        ritual = dict(lead=lead, protect=protect, trials=trials, scope='First appointment only; no rest added.')
    rows, actors = [], {}
    # Bound size of the materialized packet and peak memory of a single replay.
    for level in levels:
        for i in range(0, len(subjects), 3):
            results, refs = batch(work, subjects[i:i+3], level, evidence, ritual)
            rows.extend(results)
            actors.update(refs)
    files = ('spell_day.py','spell_day.mjs','spell_day_policy.mjs','spell_day_rules.py','spell_day_ritual.mjs')
    return dict(edition='spell-day-v1', rankingEligible=False, sources=evidence, actors=actors, rows=rows,
                program={f: sha((HERE/f).read_bytes()) for f in files},
                seeds=dict(native=41, field=17, study=2, hardCipherStudy=1),
                scope='Conditional vault-table supply; two real members; local recon and first aid, not module completion.',
                limitations=['Original adventure levels 1–3. All relay geometry, signals, damage, delay and repeat stations are project fixtures; higher levels are matched transpositions.',
                             'Only Fiend Patron and Arcane Trickster selected as subclass demonstrations. Other subclasses (including Eldritch Knight and EFA specializations) are not measured, not ruled incapable. The party edition has a limited exact subclass registry; this relay does not bind full subclass service effects.',
                             'Only existing represented choices, no purchase, scribing, level gain, off-screen aid or inference from missing grants.'],
                **({'ritualVariant': ritual} if enabled else {}))


def lead_seconds(text):
    result = int(text)
    if not 0 <= result <= MAX_LEAD:
        raise argparse.ArgumentTypeError('ritual lead must be a representable nonnegative integer in seconds')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    parser.add_argument('--subject', choices=SUBJECTS, action='append')
    parser.add_argument('--level', type=int, choices=LEVELS, action='append')
    parser.add_argument('--ritual-lead', type=lead_seconds, metavar='SECONDS',
                        help='Append first-arrival appointment variants for XPHB Wizards')
    parser.add_argument('--protect', action='append', metavar='SPELL', default=[],
                        help='Keep this existing ordinary Wizard preparation in optional arms (repeatable)')
    args = parser.parse_args()
    if any(not n.strip() for n in args.protect):
        parser.error('--protect requires an exact nonempty spell name')
    # Freeze hash order BEFORE importing the Cold producer, including when
    # invoked from an ordinary shell. Never persist an edited parent snapshot.
    if os.environ.get('PYTHONHASHSEED') != '0':
        os.execve(sys.executable, [sys.executable, '-B', '-m', __spec__.name, *sys.argv[1:]],
                  {**os.environ, 'PYTHONHASHSEED': '0'})
    print(json.dumps(execute(args.work, args.subject or SUBJECTS, args.level or LEVELS,
                             ritual_lead=args.ritual_lead, protect=args.protect), ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main()
