"""Inventory actual Silvery Barbs preparations, separately from access to a printed list."""
import gzip
import json
from library import TMP, write

SPELL = "Silvery Barbs"
ORDINARY = {"Bard": "Dissonant Whispers", "Sorcerer": "Magic Missile", "Wizard": "Feather Fall"}
MODES = ("official", "final-production", "final-shelves")


def allow(profile):
    direct = SPELL in profile["known"]
    free = SPELL in profile["free"] or SPELL in profile["mastery"] or SPELL in profile["arcanum"]
    book = SPELL in profile["longBook"] or SPELL in profile["shortBook"]
    pub = profile.get("publication") or {}
    item = SPELL in (pub.get("equipment") or {}).get("spell", ())
    named = any(q.get("name") == SPELL for q in (pub.get("chassis") or {}).get("originalSpells", ()))
    return direct, free, book, item or named


def run():
    rows = []
    for group in MODES:
        for level in range(1,21):
            path = TMP / group / f"level-{level}.json.gz"
            data = json.loads(gzip.decompress(path.read_bytes()))
            statuses = [allow(p) for p in data["profiles"]]
            for key, windows in data["families"].items():
                for window, stocks in enumerate(windows):
                    low = [0.0]*4
                    high = [0.0]*4
                    for gear, options in enumerate(stocks):
                        for indices, share in options:
                            weight = data["gearWeights"][gear] * share
                            for j in range(4):
                                everyone = all(statuses[i][j] for i in indices)
                                some = any(statuses[i][j] for i in indices)
                                low[j] += everyone*weight
                                high[j] += some*weight
                    rows.append((group,key,level,window,*low,*high))
    write("barbs-access.csv.gz",["输入组","身份","等级","简报窗口","已备下界","免费下界","可换备下界","其他具名来源下界",
                                "已备上界","免费上界","可换备上界","其他具名来源上界"],rows)
    print("逐等级身份窗口",len(rows),"至少一张已备卡",sum(r[8]>0 for r in rows),flush=True)


if __name__ == "__main__":
    run()
