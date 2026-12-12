"""Join the reviewed first-party digital collection to the revised class list.

The legacy producer unions owner names. Its selected spell is a necessary
witness, but the class edition and grant must come from the public printing.
"""
from functools import lru_cache
import json
from pathlib import Path

from dpr.published_sources import DROPS

from .access_evidence import DATA
from .source_inventory import pointer


@lru_cache(maxsize=1)
def reviewed_sources():
    return json.loads(Path(__file__).with_suffix('.json').read_bytes())


def pinned_document(public, pin):
    try:
        stamp, document = public.reader.read_file(pin['path'])
    except (OSError, ValueError):
        return None
    return document if stamp == pin['sha256'] else None


def membership(public, rec, cls, class_source, model_entry):
    """Return only a verified row of this printing's own class-list metadata."""
    if not (rec.get('source') == DROPS and model_entry and
            cls in model_entry[1] and model_entry[0] == rec):
        return None, None
    if rec.get('reprintedAs') or rec.get('isReprinted'):
        return None, None

    review = reviewed_sources()
    rule = review['classFeatures'].get(cls)
    if not rule or rule[0] != class_source:
        return None, None

    publication = review['publication']
    doc = pinned_document(public, publication)
    if doc is None:
        return None, None
    publisher = pointer(doc, publication['pointer'])
    if not (doc['_meta'].get('edition') == 'one' and publisher.get('json') == DROPS and
            publisher.get('authors') == ['D&D Beyond'] and
            publisher.get('url') == 'https://www.dndbeyond.com/en/drops'):
        return None, None

    name = rec['name']
    hits = [(i, r) for i, r in enumerate(doc['spell']) if (r['name'], r['source']) == (name, DROPS)]
    if len(hits) != 1 or hits[0][1] != rec:
        return None, None
    if any(public.rows(f'{DATA}/spells/spells-{src.lower()}.json', 'spell').get((name, src))
           for src in ('XPHB', 'EFA')):
        return None, None

    index, printing = hits[0]
    classes = printing.get('classes', {})
    candidates = []
    for field, kind, defined in (('fromClassList', 'selected-public-print-list', None),
                                 ('fromClassListVariant', 'selected-public-print-extension', DROPS)):
        for i, row in enumerate(classes.get(field, ())):
            if (row.get('name'), row.get('source'), row.get('definedInSource')) == (cls, class_source, defined):
                candidates.append((f'/spell/{index}/classes/{field}/{i}', kind, defined))
    if len(candidates) != 1:
        return None, None

    # This feature identifies the class list, not this character's acquisition
    # or payment rule. For example, level 7 spells do not use Pact Magic slots.
    _, feature, feature_loc, feature_sha = rule
    base = public.class_entry(cls, class_source)
    class_rule = public.class_feature(base[0], feature, 1) if base else None
    convention = review['listConvention']
    if not (class_rule and class_rule['pointer'] == feature_loc and class_rule['sha256'] == feature_sha and
            pinned_document(public, convention) is not None):
        return None, None

    path = publication['path']
    row_loc, kind, defined = candidates[0]
    detail = dict(rule=kind, owner=cls, ownerSource=class_source, classRuleRef=class_rule,
                  publisherRef=public.at(path, publication['pointer'])[1],
                  listConventionRef=public.at(convention['path'], convention['pointer'])[1])
    if defined:
        detail['definedInSource'] = defined
    return public.at(path, row_loc)[1], detail
