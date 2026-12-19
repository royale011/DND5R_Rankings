"""Bind the original December evidence to the readers of the frozen population.

These receipts include their own verifier or a card/table reader in the recorded
source hashes. The approved reader changes select the original population and
old card serialization explicitly. Do not rewrite an old producer's identity,
or accept a replacement program on any other receipt.
"""
from pathlib import Path

from .live_pilot import HERE, sha
from .validation import digest

# Each key is the digest of the entire original JSON receipt, including all
# producer hashes. The values bind exactly the source files that changed.
READERS = {
    "b6615390e0fe0aaa177b7ca83fbdb9080c3e34ccdf314c9e88ff83483201266f": {
        "survival_census.py": "6bca3f50dcbbd98104a840988e447ad8ee7e3fb34a36f97a96d3cdacd29b3cac",
        "survival_trials.py": "8c5416c4e6e8fb7f51899af2742aa4e8de012dcdc8035c78b3f49e6667cc61fa",
    },
    "b8f020c7e862360d90e2890a57381be47cdd0cf57c11a238a4ed194c50f9646b": {
        "college_audit.py": "b92ba0fee8b313ca985db1cd6459ccb0fbd5a69f2478af60f637c4bb5a9b18f7",
    },
    "c0f17c685d9e1736cd7a11b8044fbd1e4a2b3efd39041477083d67d4d92222b7": {
        "field_profiles.py": "0781630fab45e4868ebe0c0675cb7458f3e981a182a2210d0e7daec76bf88c20",
    },
    "e34eaa118459088f39be937cfd0435a02463041779a4c6a0afd8e15235688686": {
        "wing_catalog.py": "52d47bd019e0c2bbb815b195434a14b3f3cd7cf07e945d8fa6ebead10f28146d",
        "wing_report.py": "5d90f16f70b8105622d5d838be3507234ea469c9fff31f62b1e6f3ba72d90d4b",
    },
}


def verify_programs(receipt, field):
    expected = receipt[field]
    if not expected or any(Path(name).name != name for name in expected):
        raise ValueError("invalid program list")
    current = {name: sha((HERE / name).read_bytes()) for name in expected}
    if current != expected | READERS.get(digest(receipt), {}):
        raise ValueError("changed study source")
    return current


def check_receipt(recorded, replayed, field):
    if recorded | {field: verify_programs(recorded, field)} != replayed:
        raise ValueError("changed study results or evidence")
