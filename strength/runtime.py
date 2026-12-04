"""Open the selected numeric edition and project a policy without rerunning an encounter."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .changes import Scenario
from .edits import load_variant,separate_day_mix
from .release import SCORE_FILES,hydrate
from .scoring import Scores
from .storage import PUBLIC,ROOT,checksum


def data_folder(explicit=None, *, domains=False, root=PUBLIC, version=None, extra=()):
    if explicit is not None:
        if version is not None:raise ValueError('Choose a published edition or a staging directory')
        return Path(explicit).resolve()
    needs=('*',) if domains else (*SCORE_FILES,'public-scope.csv','score-update.json',*extra)
    return hydrate(root,needs,version=version)


def edition_key(folder):
    manifest=folder/'release.json'
    if manifest.is_file():return checksum(manifest)
    key=hashlib.sha256()
    for name in ('baseline.sqlite3','score-basis.sqlite3','resource-manifest.json','function-manifest.json','damage-manifest.json','public-scope.csv'):
        file=folder/name
        if file.is_file():
            key.update(name.encode());key.update(bytes.fromhex(checksum(file)))
    return key.hexdigest()


def cached_variant(directory, scenario, edition, restrict=None):
    """A subject-only run can reuse a global measurement without occupying the global cache slot."""
    case = Path(directory) / scenario.key(edition)
    full = case / 'score-change.sqlite3'
    if restrict is None or full.is_file():
        return full
    subjects = json.dumps(sorted(set(restrict)), ensure_ascii=False, separators=(',', ':'))
    scope = hashlib.sha256(subjects.encode('utf8')).hexdigest()
    return case / 'subjects' / scope / 'score-change.sqlite3'


def evaluation(folder,scenario=None,*,variant=None,restrict=None):
    scenario=separate_day_mix(scenario or Scenario.from_dict({}));store=Scores(folder);replay=None
    if scenario.resources or scenario.scenes:
        edition=edition_key(folder)
        variant=variant or cached_variant(ROOT/'tmp/strength-vectors/variants',scenario,edition,restrict)
        if not variant.is_file():
            from .counterfactual import calculate
            calculate(folder,scenario,variant,identities=restrict,scoring_only=True)
        replay,receipt=load_variant(variant,edition,scenario)
        covered=receipt.get('identity_scope')
        if covered is not None and (restrict is None or not set(restrict)<=set(covered)):
            raise ValueError('This measured variant covers only its declared identities')
    computed=store.evaluate(scenario.policy,replay)
    if restrict is not None:computed={k:v for k,v in computed.items() if k[0] in restrict}
    return store,computed,scenario.policy,replay
