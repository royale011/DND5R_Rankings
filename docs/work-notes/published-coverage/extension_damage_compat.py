"""Closed, hash-pinned history of equivalent numeric jobs for this isolated edition."""
from functools import lru_cache


# Each line is a reviewed whole generated JS preimage. The following revision
# adds/changes only events bearing a listed key. The source records and original
# target/sample/input hashes remain necessary when lending a physical result.
HISTORY=(
    ("dac894a699ec01406fc91ad53df6e15202c02a6b7def74d80d2a25c1590ea24d",
      frozenset({"extHalfPenaltyDie","extFirstDisadv","extRerollLow","extChainTarget","extTargetAC","extTargetTypeChance"})),
    ("09c76483d74472eee64b17fb3dd1e78f54ccef3d41f45e5dd5facb35644bd0f5",
      frozenset({"extRerollAdvantage","extRicochet","extTripleCrit","extRisk"})),
    ("168c536c947c78c4c4029108cd8cbfebc5d8e27740c7257057db0b118ed528c4",
      frozenset({"extCharmDie","extFlameCharm","extFlameTick","extGates","extHardKnocks","extJade","extHallowed",
                 "extCaustic","extCriticalCondition"})),
    ("628f1e681ad4baa848c3f8986c346ad5636aae5cc1e4bb831206ecc82d443ee7",frozenset({"extSwarmOrdinal"})),
    ("314a86d83627b80c4fd7e172ba1ad91793ae3bf56f35fb6be5fc9236c3c5927a",
      frozenset({"extCriticalCondition","extCaustic","extExorcismAugment"})),
    ("d480b23efc4eece0985db7cfa146239ae4ddfb72c9be6b50664b806b2f8a9e1f",
      frozenset({"extSealCritical","extSealReroll","extSealCrit18"})),
    ("a475107f1adb0dbd7f3208061772ee8158dbc26253d1883a46acccd08394c480",
      frozenset({"extPoisonWeb","extPoisonTick","extBeastChoice","extSeparatePoison","extHunger"})),
    ("bd75cc345e34a0112ca4768352e6176b2e19bf96404fcaae397f47cc3d43e609",
      frozenset({"extFormulaFight","extPestilence","extBloodWorm","extWormBorrowed","extWormDC","extDystrophy"})),
    ("245d0e47714eb4b4cacc6b529936a0c7712e4d14f42c884de1b6311552d7e11c",frozenset({"extHelpDelta"})),
    ("ecb219d58f68520508bdae3093f8a923a21868216aff762c88fe98c97b36a724",
      frozenset({"extGrazingBudget","extGrazingDie","extGrazingMod"})),
    ("320193163eb2c073e19664e4a245b1584704f92513c71785e5f826a229746159",frozenset()))


def event_flags(event):
    keys=set()
    for name,value in event.items():
        if name.startswith("ext"):keys.add(name)
        if isinstance(value,dict):keys.update(event_flags(value))
        elif isinstance(value,list) and value and isinstance(value[0],dict):
            for item in value:keys.update(event_flags(item))
    return keys


def flags(turns):
    return frozenset(k for t in turns for e in t for k in event_flags(e))


@lru_cache(None)
def licensed(now,active):
    versions=[x[0] for x in HISTORY]
    if now not in versions:return (now,)
    index=versions.index(now);allowed=[now]
    for i in reversed(range(index)):
        version,changes=HISTORY[i]
        if changes & active:break
        allowed.append(version)
    return tuple(allowed)
