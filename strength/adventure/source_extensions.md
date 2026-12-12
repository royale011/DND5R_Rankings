# 核对 D&D Beyond Drops 的职业法术名单

这次只改新版冒险日的来源判定。**可列入职业名单不等于已经习得、入书、准备或施放。** 不动祖版执行器、角色原本的选择、资源花费或成绩。

## 为什么这样认定

- [公开镜像](../../5etools-homebrew/collection/D%26D%20Beyond%3B%20D%26D%20Beyond%20Drops.json)的 `/_meta/sources/0` 指向 D&D Beyond 的 Drops 发行页，作者是 D&D Beyond；`/_meta/edition` 是 `one`。与项目的第一方数字发行分类相符，不因存放在 `5etools-homebrew` 而排除，也不因 `partnered` 字段便承认其他书。这里核的是仓库提供的发行记录与所镜像的印本，不推定任一玩家账户或桌面已开放该资源。
- XPHB 法术章 **Class Spell Lists** 说明：出版的法术在学派后列出所属职业；另外，只有具体特性才能把未列出的法术加入该角色的名单。`classes.fromClassList` 对应前者。D&D Beyond Drops 不在官方树的 `spells/sources.json` 或生成的法术反查表里，名单在每道 Drops 法术自己的对象上。
- `fromClassListVariant` 不是普通名单字段。只有其 `definedInSource` 与**本次选中印本**的来源都是 `DnDBeyondDrops`，并且职业和职业来源精确相符，才记录为该扩展的名单。可对照 `spells/sources.json#/XGE/Absorb Elements/classVariant/8`：指定 XPHB 法师，定义来源为该法术的 XGE 印本。不同的例子是 `#/PHB/Aid/classVariant/0`：TCE 的追加项目作用于 PHB 的印本，不能当作该印本自身的 XPHB 授权。该 `sources.json` 的 SHA-256 是 `c05fb0cf188a5e2cb7c09b1677ba66c926fb1819867e2623754a923ccfdb6aee`。
- XPHB 各职业的 **Spellcasting**／契术师的 **Pact Magic** 要求从其职业法术中选择，仍受各自的名额、环阶与更换时机限制。法师需要真实入书；诗人的 **Magical Secrets** 是十级开始的新增或替换选择，不赠送已准备法术。EFA 奇械师使用 XPHB 的施法规则，但由 **EFA** 的 **Spellcasting** 选取奇械师法术，合法准备之后仍需手持符合要求的工具。EFA 自己也在 `book-efa.json#/bookData/0/data/1/entries/4` 把书中的新法术加入奇械师名单（文件 SHA-256 `068058baa13869b41d739a582ffffed4c668796237a72bac40db2748d118c7fb`）；这不是把所有书或所有旧印本加入名单的条款。
- 2014 PHB 法术章是该版自己的名单（`book-phb.json#/bookData/0/data/11`，SHA-256 `805db06759682078ba78affe04b629c3d8191337fd65039e952b496d71464cbb`）。2014 诗人十级的 **Magical Secrets** 从任意职业挑两道；2024 条文改为从诗人、牧师、德鲁伊、法师名单内使用相应选择（`class-bard.json#/classFeature/17` 与 `/classFeature/39`，文件指纹见同目录的[核对坐标](source_extensions.json)）。XPHB 的新版说明也明确本书重写的版本替代较旧版本（`book-xphb.json#/bookData/0/data/0/entries/6/entries/3`，同一核对坐标记录其文件指纹）。不能用 2014 职业名字的并集补出 2024 名单或凭名称接纳重印。现有官方树直接名单、扩展及未被替换的旧印本检查原样保留。

## 核对结果

下表的坐标均相对于 Drops 镜像。职业均为 XPHB，带 * 的奇械师为 EFA。每个职业另有其 `/classes/.../编号` 的真实出处。印本正文仍决定怎样施放以及效果；这里的简述不是效果实现。

| 法术 | 环阶及印本位置 | 对应职业 | 正文要点 |
| --- | --- | --- | --- |
| Astral Flood | 3，`/spell/0` | 诗人、牧师、术士、契术师、法师 | 30 尺锥形范围，选寒冷或光耀；附加效果只作用于豁免失败者。 |
| Buzzing Bee | 1，`/spell/1` | 德鲁伊、游侠、术士、法师 | 专注；干扰指定检定和维持专注的豁免，使目标不能受惠于隐形。 |
| Conjure Tools | 2，`/spell/2` | 诗人、游侠、法师、奇械师* | 造出一套自选工匠工具并赋予该套工具的熟练；离施法者超过 10 尺或再次施法会提前结束。 |
| Feign Interest | 1，`/spell/3` | 法师 | 让自己看似专心；可被搜索动作及成功的洞悉检定识破。 |
| Insidious Rhythm | 1，`/spell/4` | 诗人 | 专注；感知豁免失败后影响智力检定与专注豁免，目标每回合末再豁免。 |
| Leomund's Lamentable Belaborment | 6，`/spell/5` | 诗人、术士、法师 | 受魅惑的目标须参与争论；无共同语言或智力低于 3 自动通过，回合末再次豁免。 |
| Pinky Swear | 2，`/spell/6` | 诗人、圣武士、法师 | 触及并许下最多 25 词的诺言；明知而违约引发告知与灼烧，不强制履约。 |
| Quick Clothier | 1，`/spell/7` | 诗人、法师、奇械师* | 临时改造非魔法衣物，不能超过 15 GP，也不能改造他人正穿着的衣物。 |
| Searing Orb | 2，`/spell/8`，扩展 | 牧师、圣武士 | 命中造成光耀伤害；无论命中，爆闪仍要求附近生物豁免以免失明。 |
| Sticks to Snakes | 4，`/spell/9` | 牧师、德鲁伊、游侠 | 专注；木件变成毒蛇，持有人可做魅力豁免阻止，施法者以附赠动作下令。 |
| Tortoise Shell | 2，`/spell/10`，扩展 | 德鲁伊、游侠、奇械师* | 专注；触及自愿目标，移动后 AC 加值从 +3 暂降至 +1。 |
| Void Star | 7，`/spell/11`，扩展 | 契术师、法师 | 远程攻击与目标下回合末的伤害分开；后者实际伤害决定恢复量。七环名单不是契术位，不能代替奥秘选择。 |

## 程序和验证边界

[核对坐标表](source_extensions.json)是项目记录，不是书。程序比对镜像的指纹、发布者、法术对象全体字段、当前选用对象和职业来源，再返回该印本的名单条目及相关原文位置和指纹。若重印标记、印本或证据不符，保持不支持，不退回按职业名猜测。`source_access` 仍须先经现有的公开资源索引找到镜像里的印本；没有索引时，不改变外部印本的定位范围。测试只在临时目录创建小索引，索引使用真实文件、印本位置和校验值，但不是正式发行索引。

检查包括：奇械师正常名单与扩展名单、法师入书不被名单代替、诗人十级前后的可选范围、超环阶与不对应职业、旧 PHB／TCE 扩展、同名不同正文与重印拒绝。当前冷建队伍未装载外部印本索引，实际队员不能借这项来源判定施放 Drops 法术；常规施法仍实扣法术位。未新增 Drops 的队伍施放、目标或效果实现，也未宣称全部等级、构筑或冒险题已经复算。
