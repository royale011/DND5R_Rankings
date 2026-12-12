# 核对 XPHB 本职上实际购买的专长法术

```python
import json
from strength.adventure.feat_evidence import review, review_at

result = review('Wizard/Evoker/XPHB', 9)
print(json.dumps(result, ensure_ascii=False, indent=2))

# 核对原构筑另一个准备窗口、装备档，以及确实交换了背景的版本：
paid = review_at('Bard/College of Lore/XPHB', 9, window=3, stock=2, paid=True)
```

`review(identity, level, *, index=None)` 核对原始默认窗口和装备档（均为 0），不另行购买专长。可选的公开索引用于核对身份是否获准。`input_sha256` 是完整原输入的指纹；`options` 按原顺序列出 `family`、`alternative`、`profile_sha256`、`accepted` 和 `unresolved`。`accepted` 以法术名为键，附印本、规则行和实际取得历史。同一成品若合并了不同的取得历史，只有每份历史都成立才确认；首次开放等级若不一致，`firstLevel` 为 `null`，各等级见 `firstLevels` 和 `histories`。无法核对的身份会返回 `status: "unproved"`；某选项的部分来源缺证时，缺口留在 `unresolved`，不影响其他已有证据的来源。

- **塑能专家（Evocation Adept，AU，第 30 页）**：确认实际使用了哪一级的专长机会、当时的施法或契约魔法资格，以及每道法术首次符合的法术位进度。仅核对原选项确实列在 `known` 的 XPHB 印本：Chromatic Orb、Shatter、Fireball、Vitriolic Sphere、Wall of Force。契术师按契约法术位，奥法骑士和诡术师按各自子职表。相同法术也可因普通准备或子职特性而在 `known` 中；这些情况本身不证明专长来源。
- **Fey Pact（D&D Beyond Drops）**：只在原诗人确实以 Pact Seeker 背景交换取得该专长的版本中，确认固定的 Druidcraft 和原构筑选择的 Guidance。等级 4 的 Tactical Combatant 交换不赠法，也不能与同一级的塑能专家共用一个机会。

直接使用 XPHB 的 48 个子职之外，另查采用同一 XPHB 本职、能够核对继承和专长代价的 82 个印本。继承关系须能回查实际子职条目。奥法骑士、诡术师、Warrior of the Mystic Arts 分别读取自己的三分之一施法进度。未包括独立本职、使用其他本职表的子职、映射和另一套出版卡程序。空 `accepted` 不表示角色不会施法。核对不补入未报告的法术，不改变角色准备、施放次数、资源付款、历史输出或成绩。

```sh
python -B -m unittest discover -s tests -p 'test_adventure_feat_evidence.py' -v
```
