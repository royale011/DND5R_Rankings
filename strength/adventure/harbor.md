# 2D　离开海湾，再把宝石装回去

[当前题卡](respite-card.md) · [读实跑结果](../../docs/work-notes/2026-12-14-harbor.md) · [公开证据](../../docs/work-notes/adventure-policy-evidence/harbor-20261214/) · [上轮的计时问题](course.md)

## 何时开始返程

本次沿用[《风暴将临》](https://www.dndbeyond.com/sources/dnd/drde/chapter-7-before-the-storm)第 138 页的结局分支。项目把“入夜前取回”落实为两枚原物都在入夜前随携带者离开海湾。**只有后来真的装回两枚，队伍才拿到这 35 分。** 救人仍占 65 分，分别确认三人的实际到达和存活。

[当前运行包](harbor_edition.py)从上一版的实际救人、会见镇长、向导行动和秘法眼记录派生。旧包使用的[安装时限题卡](respite-card-20261213.md)保留原始字节。旧方案可以复算，不能拿旧版的假定时间替代当前交付。先前援手的来源、额外住宅、第三轮塌顶的压力设定分别见[上次救援](recovery.md)和[火场核对](respite.md)。

1. 每枚宝石各有一个身份，分别从 B6 和 B13 取得。保管、路上移动、交给别人和安装沿用同一个会话中的物品记录。
2. 报出返程计划、在洞口集合、摸到宝石都不算离开。[启程记录](harbor.mjs)在角色实际开始从海湾去广场的行程时核实他当时携带的宝石。两人分拿和一人带齐都能执行。携带者在途中失去物品，或者返程被取消，不能用那次出发补发成绩。
3. 项目时钟从凌晨一点开始，入夜暂定 18 点，即第 61,200 秒。恰好此时才启程已经太迟。入夜时仍有合格的返程或交付要完成，就只允许这段行程结束，以及回村后必要的移动、收放、转交和安装。没有延长进洞时间或新增休息机会。完成后的实际时刻由原时钟给出，取消了上一轮比较用的固定观察余量。
4. [交付动作](harbor_policy.mjs)检查到场、可用动作、实物和安装位置。入夜前已开始返程但尚未确认交付时，不能预发分数。最终放弃安装或只装回一枚，整项未完成。遇敌后未能续算时保留待判。入夜前安装的压力读数来自同一份记录。
5. [独立复核](harbor_receipts.py)从保管记录重建两次取得、持有人、启程、抵达时间与两次安装，回查两小时返程，再与场景本身的记分比较。

## 本次实际跑了什么

| 组别 | 用途 | 条数 |
| --- | --- | ---: |
| [时限与换人](harbor_trials.py) | 原有固定队、普通替补、交接边界和 149 份配置 | 6,000 |
| [两支基准队，顺序掷骰](harbor_pairs.py) | 保留原来顺序使用随机数的对照 | 4,464 |
| [两支基准队，配对检定](harbor_matching.py) | 同位置、动作与尝试次序使用同一份向导骰面 | 4,464 |
| [补齐固定诗人的组合](harbor_cross.py) | 每张参评卡和替补各对六份诗人配置、十二个开场。原有的 1,800 条不重复算 | 9,000 |
| 宝藏位置 | 比较同一条入口路线之后的三个取物点 | 312 |
| [量距与掩护](harbor_range.py) | 另固定同一名法师和混合队，改变一种感官的距离计算或恢复完全掩护 | 156 |
| [祈唤](harbor_invocations.py) | 两份明确的成长选择，两种队伍，五种条件，各 13 个开场 | 260 |

这些记录包含相同开场的多种条件。只给定一条可核对的路线，不代表每支队伍都应走这条路。两种基准队的常规读数不用旧固定队的法师、牧师和游荡者兜底。未接入的职业、子职和具名构筑保留缺口。

### 参评者和队友

[角色绑定](harbor_teams.py)从出发前生成整支队伍。混合队有参评者、护卫、向导和一名普通队员。固定诗人队用诗人替换最后一人。比较时把参评者也换成普通替补，另一边三个队友、装备和已知信息保持相同。两张相同人物卡也要有各自的角色和资源记录。

为保留同分时的行动次序，运行记录仍用四个位置名。两队的 `wizard` 代表参评者，`cleric` 是护卫，`rogue` 是向导，`warlock` 是普通队员或诗人。职业、子职和具体配置查 `team` 与 `witness.crew`。只有真正的法师能在短休读自己的法术书并换备。这里测试由参评者侦察、本人或固定诗人传送的分工。另一个方向见[原固定队互助](course.md)。

护卫和向导按上轮的[队友属性与明示熟练](companion_skills.mjs)重建。模板只给了属性调整值，负重采用相应偶数下限。向导隐藏和开锁都用主动作。敏捷 +3、熟练 +4，有盗贼工具和该项工具熟练，没有再加巧手熟练或可靠才能。[工具规则](https://www.dndbeyond.com/sources/dnd/br-2024/equipment)与原章第 136 页合用，两道优质锁各为 DC 20。安全处只重试自己知道的隐藏失败，藏好以后继续，不看敌方数值挑骰面。每次开锁失败也要等新的行动。

[配对程序](harbor_rolls.mjs)按种子、向导所在地点、检定、同一项的第几次尝试及骰子序号取数。角色或队伍身份、隐藏难度和结果不参与选骰。掷骰前后的真实占用、是否已做成、失败后还有没有下一次行动仍由原场景决定。此处只隔离向导在洞口的隐藏和两道锁的检定，其他行动继续使用本场原有的随机序列。

每一份参评配置分别与同一开场、同一诗人配置下的替补比较。先用诗人的原配置权重合并，再按参评者原来的各配置权重汇总。权重不解释为玩家采用率。六张诊断卡的变体只与各自的配对条件比较。

### 祈唤的独立对照

[Visions of Distant Realms](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes)从魔契师 9 级起可选。试跑重新核实从 1 级至 10 级的祈唤位置和戏法前置，第九级的位置二选一。另一条路线保留 Gift of the Protectors，未模拟它在其他遭遇里可以提供的保护。不能按这里的得失断言两个祈唤的总强度。

[施法记录](harbor_vision.mjs)要求原有授予、当前可用动作、能说话、有空手、能提供材料，并核对角色和当前状态。该来源免去法术位，仍要专注和逐次引导。试验中的材料包能满足法术要求，拿走材料包时也未提供单独材料或替代法器。没有给其他魔契师补填祈唤，也没有给法术栏添加随时可替换的秘法眼。

### 地形和距离是两个问题

[海湾地图](https://www.dndbeyond.com/attachments/12/98/cobblehook-cove-full-map.jpg)标出 40 尺高台。原章把宝石放在宝藏中，没有给出唯一的取物点。保持洞口、探眼位移、落点和守卫位置，另选下层、坡脚和高台三种取物点。高台路径在楼梯上分段行走到 40 尺高度。用地图区域核实各候选点属于 B13。区域轮廓不证明石壁高度、完全掩护或宝石确切位置。

距离对照只换龙的盲视距离读数，移动、施法和脚步声条件固定。它用于找出结论依赖的假设，不能直接当作整套规则已经切换。以下几种方式都从实际位置计算。

- `center` 沿用三个方向的点到点直线距离。
- `edge` 仍算直线，但按巨型生物的三乘三占格取最近一个格心。高度沿用原高台平面。
- `square` 用[《玩家手册》第 25 页](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game)的相邻斜格也算一格，水平按最近占格测量。本次将高差作为第三方向一起数格，取三轴中最大格数。
- `alternating` 按《城主指南》第 45 页的交替斜格，第一格算五尺，第二格算十尺。本次将同时改变两个或三个方向的移动都算一步斜格。两种方格算法的高差处理是项目试算条件。
- `square-screened` 保持方格算法，只把取物段改回完全掩护。依据[盲视规则](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary)，完全掩护阻断这项感官。本题另设近处能听到普通脚步的条件，不能据此推断声音也被挡住。

### 对稿与复算

[结果表与凭据](../../docs/work-notes/adventure-policy-evidence/harbor-20261214/)中，`benchmark-subjects.csv` 为两支基准队，`cooperation-subjects.csv` 为固定队协作测试。两者的 `earned`、`possible` 给出当前能确认的部分和可能的上限，`subLow`、`subHigh` 为替补队，`netLow`、`netHigh` 为差值范围，1 代表当日满分。压力读数不进入主分。`bard-cross.csv` 对照只抽部分组合和完整交叉的结果。`locations.csv` 与 `sightings.csv` 分开记录交付、只交一枚、在 B6 或 B13 发生接触。取得路径的筛查另见[学院法术复核](college-spells.md)。

`inputs.json` 对应各次运行的条件、来源和程序指纹。`episodes.jsonl` 以组别、序号、基本记录、返程记录及两件宝石记录的索引指向 `receipts.jsonl`。基础记录为空时，从上一批已校验且逐项相同的记录恢复。用[恢复函数](harbor_archive.py)与[复核程序](harbor_report.py)读取。

```bash
python -B -m strength.adventure.harbor_report
python -B -m strength.adventure.harbor_report --case four --seed 6433259
python -B -m strength.adventure.college_audit
python -B -m unittest discover -s tests -p test_adventure_harbor.py
node --test-reporter=tap tests/adventure-harbor.test.mjs
```

全部重跑时按[人物生成说明](field_challenges.md#复跑)准备 `$root/bound`。使用固定的公开子模块。以下工作目录要建在仓库和同步目录外。并行数不超过本机物理核心数。

```bash
job=$(mktemp -d)
day="$job/day"
teams="$job/teams"
python -B -m strength.adventure.harbor_trials "$day" --cards "$root/bound" --workers 8
party=$(python -B -c 'from strength.adventure.course_party import PACK; print(PACK)')
python -B -m strength.adventure.harbor_pairs "$day" "$day/$party" "$day" "$teams" --workers 8
python -B -m strength.adventure.harbor_matching "$teams" --workers 8
python -B -m strength.adventure.harbor_range "$teams" --workers 8
python -B -m strength.adventure.harbor_cross "$teams" --workers 8
python -B -m strength.adventure.harbor_invocations "$teams" --workers 8
python -B -m strength.adventure.harbor_report --generate "$day" "$teams" "$job/days"
python -B -m strength.adventure.college_audit --generate "$root/bound" "$job/grants"
for file in "$job/days"/* "$job/grants"/*
do
    cmp "$file" "docs/work-notes/adventure-policy-evidence/harbor-20261214/${file##*/}"
done
```
