"""Reviewed XPHB Command source for derived adventure execution."""
import json
from pathlib import Path
from .live_pilot import ROOT, encode, sha

PATH = '5etools-src/data/spells/spells-xphb.json'
POINTER = '/spell/56'
DIGEST = 'e1296abb4ec2e64e32cb80cb4527a9a61689f1263cfb71491a53ca63087b3230'
WORDS = ['Approach', 'Drop', 'Flee', 'Grovel', 'Halt']


def command_source():
    file_bytes = (ROOT / PATH).read_bytes()
    row = json.loads(file_bytes)['spell'][56]
    if sha(encode(row)) != DIGEST:
        raise ValueError('unreviewed XPHB Command source')
    return dict(name=row['name'], source=row['source'], ref=PATH+'#'+POINTER,
                producerSha256=sha(Path(__file__).read_bytes()), objectSha256=DIGEST, fileSha256=sha(file_bytes), level=row['level'], words=WORDS,
                rangeFeet=row['range']['distance']['amount'], verbal=row['components']['v'],
                concentration=False, duration='instantaneous; command on target next turn',
                action='Magic', save='Wisdom', additionalTargetsPerSlotLevel=1,
                boundWords=['Drop', 'Halt'],
                unresolved=['Approach/Flee require actual path, available movement modes and opportunity attacks',
                            'Grovel requires source Prone immunity, actual flight altitude and falling',
                            'Overlapping commands require a reviewed effect-combination binding'],
                text=row['entries'])
