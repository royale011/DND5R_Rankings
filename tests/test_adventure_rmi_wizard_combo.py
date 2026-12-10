"""Cold mixed-level compatibility fixture; no targets, effect or score claim."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from strength.adventure import party_edition, rmi_edition, turn_rules
from strength.adventure.live_pilot import ROOT, HERE, encode, refresh_runtime_manifests, sha, tree, write
from test_adventure_rmi import choices as rmi_choices
from test_adventure_wizard_high_growth import choices as wizard_choices, CANTRIPS

WIZARD = 'Wizard:20:0:0:0:0'
ARTIFICER = 'Artificer:6:0:0:0:0'


def build_combo(work):
    """Use existing source producers and the already reviewed RMI turn host."""
    work = Path(work).resolve()
    base = party_edition.build(work, [WIZARD, ARTIFICER],
        growth_choices={WIZARD: wizard_choices(20)},
        rmi_choices={ARTIFICER: rmi_choices()},
        cantrip_choices={WIZARD: CANTRIPS, ARTIFICER: ['Guidance|XPHB', 'Fire Bolt|XPHB']})
    before = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp) / 'edition'
        shutil.copytree(base, dest)
        (dest / 'manifest.json').unlink()
        packet = json.loads((dest / 'packet.json').read_bytes())
        adv = dest / 'adventure'
        refs = turn_rules.evidence(dest, packet['nativePath'])
        relative = lambda p: os.path.relpath(dest / p, adv).replace(os.sep, '/')
        write(adv / 'combo-own-turns.mjs', turn_rules.binding(
            relative(packet['nativePath']), relative(refs['healing']['path']), refs))
        shutil.copyfile(HERE / 'turn_authority.mjs', adv / 'turn_authority.mjs')
        body, evidence = rmi_edition.mechanism_session()
        write(adv / 'combo-session.mjs', body)
        write(adv / 'combo-host-evidence.json', encode(evidence))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            assert tree(out) == tree(dest)
        else:
            dest.rename(out)
    assert tree(base) == before
    return out


class RmiWizardCombo(unittest.TestCase):
    def test_same_source_party_inventory_clock_and_real_rest_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_combo(tmp)
            before = tree(out)
            subprocess.run(['node', 'tests/adventure_rmi_wizard_combo.mjs', str(out)],
                           cwd=ROOT, check=True, timeout=120)
            self.assertEqual(tree(out), before)


if __name__ == '__main__':
    unittest.main()
