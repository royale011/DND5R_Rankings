"""Cold party/Actor/IO integration of one new initial Bard branch."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import inputs, party_edition, source_access
from strength.adventure.live_pilot import ROOT, tree
from test_adventure_bard_growth import choices


class BardGrowthNative(unittest.TestCase):
    def test_cold_party_real_resources_and_unchanged_fixed_bard(self):
        packet=inputs.produce('Bard',10);projection=source_access.build('Bard',10)
        family=next(i for i,r in enumerate(projection['profiles']) if r['alternatives'][0]['featureEvidence'])
        pick=f'Bard:10:0:0:{family}:0';fixed='Bard:10:0:0:0:0';nine='Bard:9:0:0:0:0';twenty='Bard:20:0:0:0:0'
        parent=party_edition.join(pick,packet,projection)
        with tempfile.TemporaryDirectory() as work:
            out=party_edition.build(work,[pick,fixed,nine,twenty],growth_choices={pick:choices(10),twenty:choices(20)})
            p=json.loads((out/'packet.json').read_bytes());sel=p['selections'][pick]
            self.assertEqual(sel['sourcePacket']['parent']['profileSha256'],source_access.stamp(parent['profile']))
            self.assertEqual(sel['profile']['stat'],parent['profile']['stat'])
            self.assertEqual(sel['profile']['gear'],parent['profile']['gear'])
            self.assertEqual(sel['access']['featureEvidence'],parent['access']['featureEvidence'])
            original=party_edition.join(fixed,packet,projection)
            self.assertEqual(source_access.stamp(p['selections'][fixed]['profile']),source_access.stamp(original['profile']))
            self.assertEqual(p['selections'][fixed]['access'],original['access'])
            self.assertEqual(source_access.stamp(p['world']),source_access.stamp(packet['world']))
            frozen=tree(out)
            subprocess.run(['node','tests/adventure_bard_growth.mjs',str(out),pick,fixed,nine,twenty],cwd=ROOT,check=True,timeout=60)
            self.assertEqual(tree(out),frozen)


if __name__=='__main__':unittest.main()
