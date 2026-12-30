# 2E　误伤决策与子职能力的同场对照

[读者复盘](../../docs/work-notes/2026-12-25-friendly.md) · [交互比较](../../docs/weight-preview/friendly.html) · [上轮来源](connection.md) · [执行清单](../../docs/work-notes/friendly-20261225/evidence.json)

## 复查已有结果

从项目根目录运行，需有固定版本的规则资料和原来的 2E 公开证据。

```bash
python -B -m strength.adventure.friendly_report
python -B -m strength.friendly_choices
python -B -m unittest discover -s tests -p 'test_adventure_friendly.py' -v
python -B tools/build_review_skill_bundles.py --check
```

要重新执行全部条件，使用同步目录外的新工作目录。下例最多使用八个物理核心。不同程序按已确认的版本、请求和完整结果续跑。不在个人主工作区生成短期运行包。

```bash
set -eu
work=$(mktemp -d /tmp/5r-friendly-XXXXXXXX)
play="$work/native"
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 TMPDIR="$work"
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python -B -m strength.adventure.friendly_report --cold "$play"
for kind in trial grid flank healthy relief
do
  python -B -m strength.adventure.friendly_"$kind" "$play" 8
done
python -B -m strength.adventure.friendly_report "$play" "$work/summary"
python -B -m strength.adventure.friendly_report "$work/summary"
python -B -m strength.friendly_choices "$work/local.html"
cmp "$work/local.html" docs/weight-preview/friendly.html
```

## 哪些东西保持不变

从[上一轮](sentinel_report.py)实际出现连接的 32 次重放接续。两种量距各有自己的父记录。开场都是《死于赛尔》九级第 12 场的同一支队伍。前段、简报、治疗、物品、法术位、短休和到第 14,436 秒前的行动保持相同。在这以后，一次只把一个特性的相关效果加回去。对照保留同样的职业、人物、准备法术和队友。

第 14,436 秒是庭院巡逻队第三轮结束。每个幸存的传导者都能在自己的回合使用自己的动作，共用瓦尔原有的一套法术位。首次反制由魔契师支付，下一名武士仍可能施法。主尺和备用尺分别检验完整队列，联络门房的停点不等于已获救。没有把 32 次统计成 32 个独立的冒险日。没有触发连接的 32 次不参与放大效果的推断。

对照程序合并了[两人守候](sentinel_watchers.py)和[幸存者交付](sentinel_survivors.py)。两边都核对稳定后的新伤、自然苏醒、照看者的行动、游荡者的短剑、手上物件、幸存者实际取得的情报和施法位。继承原题对第三轮后行动的有限策略，未覆盖全部合理走法。只有实见同伴死亡、知道方法、拿到钥印，且有能力完成余下行动的人才能接手。可能继续行动的停点不作零分。

## 五组执行程序

| 程序 | 回放条数 | 作用 |
| --- | ---: | --- |
| [原落点与东侧](friendly_trial.py) | 768 | 三种条件 × 四种能力设置 × 两套量距 × 32。原落点允许或禁止波及尸妖，另试东侧安全落点 |
| [格线交点复查](friendly_grid.py) | 48 | 第 2、41 次分别用交点程序重放上述全部组合。检查实际覆盖、移动、反应、伤害和交付 |
| [侧面选择](friendly_flank.py) | 272 | 256 条为安全打两人的选择。额外 16 条在第 2、41 次同时给出侧面落点和允许波及尸妖的选择 |
| [未重伤的尸妖](friendly_healthy.py) | 20 | 五次尸妖还有一半以上生命，各两种决策、两把尺。只改变第一次反制的体质豁免分支 |
| [重新安排留守者](friendly_relief.py) | 10 | 同样五次允许波及尸妖的压力分支，允许游荡者逐人确认伤情并留守 |

合计 1,118 条原生记录，计入主比较的 1,024 条包括两套量距。64 条程序对照与 30 条补充压力及救援对照不进入主分母。[完整回放](../../docs/work-notes/friendly-20261225/trade.jsonl.xz)中用程序、请求指纹和执行回执还原现场。行为由实际程序选择，不能凭目标能力直接改写成功率。

- [能力与动作](friendly_trial.py)核查 XPHB 的 `class/class-wizard.json` 子职特性 134、140 及 `class/class-warlock.json` 子职特性 87。预兆明确假定还留有一枚 8，在首次符合条件的反制豁免掷骰前使用。强力戏法只补这段行动里法师失手的火焰箭，半伤向下取整，仍核对不死坚韧。黑暗强运模拟尚余一次，魔契师看见自己的敏捷豁免总值不超过 15 时使用，不能读瓦尔的 DC、下颗骰或伤害。
- [目标选择](friendly_aim.js.inc)根据当时看得见、能行动的目标和友军决定。每次施法前都重新选点。能同样命中三人时不牺牲尸妖。只开放原落点，或侧面能安全打两人时，对照是否接受波及唯一一只尸妖来覆盖三名仍在作战的敌人。稳定昏迷的牧师不参与决策阈值，落在范围内仍要受伤。其他队员、额外武士和尸妖不能彼此冒名。
- [独立验收](friendly_check.py)从相同事件地址重算反制体质骰、低点预兆、黑暗强运、火焰箭补伤、共享火球伤害和射线命中。只向旧伤害核验传入已独立验过的有效调整值。验证触发前的资源与行动、每次声明和实际付款、压制时限、升警、返程增援、继任者及后援真正通行。第 24 次的旧证据要求游荡者一定在庭院拔剑，后来其他人的补伤有时使这一步不再需要。改为按实际发生的拔剑、瞄准、攻击和收剑核对。旧证据保留原样。

## 量距与覆盖

[城主指南第 44 页](https://www.dndbeyond.com/sources/dnd/dmg-2024/running-the-game)的格线交点与至少半格覆盖，和第 45 页对移动与射程的斜格处理分开。沿用[特里博尔的范围模板](triboar_templates.mjs)，火球取离地五尺的原点，地面人物在 2.5 尺高的平面核算。另按圆形截面的面积积分，与原有的[分片积分](triboar_proof.py)互验。按原点与施法者坐标的轴差向上收至整格，检查射程。

这是原项目交火区域的一种局部展开。以魔契师为坐标原点，法师在北 5 尺，游荡者在南 5 尺，倒下的牧师在东 5 尺。尸妖实际接近到西 5 尺。示意图不代表原图精确布置。没有证明庭院处处允许任一落点，也没有假定各站位等概率。

| 候选 | 交点（尺） | 第一次施法覆盖 |
| --- | --- | --- |
| 原落点 | (2.5, 2.5) | 四名队员与尸妖 |
| 侧面 | (7.5, −17.5) | 法师、魔契师、牧师 |
| 东侧 | (17.5, 2.5) | 四名队员 |

原执行器使用位置标签和相应范围记录。验收用上表的交点对每一个可选目标重算面积，只有选择与实际受影响者都一致才接受原回放。另 48 条直接使用交点的实跑须逐项复现原记录。加上侧面落点后，允许误伤组每次也检查安全选择能否增加或等量覆盖，若选择会改变则必须另跑。额外 16 条直接核对同一场次加入候选后是否改变结果。不会根据得分事后选用某一种量距。

[站位枚举](../../docs/work-notes/friendly-20261225/adjacent.csv)使用平面上的八个相邻格，任选三个站立的对手。枚举所有可以波及这些格子的交点，排除会波及中央尸妖的交点。只研究开阔空间，不模拟高度变化、阻挡或角色为此行走的代价。

## 怎么读表

- [汇总](../../docs/work-notes/friendly-20261225/summary.csv)中 `all` 是 32 个编号，`first` 为原 1 至 16 中的 7 个，`more` 为原 17 至 64 中的 25 个。两批来自同一现场，各自的分母随进入条件改变。角色与动作的分布没有用社区频率加权。
- [逐次对照](../../docs/work-notes/friendly-20261225/pairs.csv.gz)以同一落点规则、同一编号、同一把尺的无新增能力组为参照。`more`、`less` 是多确认或少确认完整交付的次数。`saved`、`additional` 按人核对同一角色的死亡记录。`lower` 和 `upper` 允许未决的后续取得或未取得交付，只给数学边界。`pairFifth` 和 `pairPact` 只在双方都已完成时比较各自的法术位支出。
- [施法和射击](../../docs/work-notes/friendly-20261225/decisions.csv)记录首次实际施法的候选、尸妖何时受伤，以及游荡者同轮是否获得优势、偷袭和伤害。[交点](../../docs/work-notes/friendly-20261225/positions.csv.gz)保留真正选择火球术时的交点与射程，反制成功时仍保留这次瞄准。
- [计算代码](friendly_results.py)另算第一道法术的条件概率、22 点生命那一箭，以及[第一次火球对尸妖的危险](../../docs/work-notes/friendly-20261225/wight.csv)。[补充对照](../../docs/work-notes/friendly-20261225/healthy.csv)以 14 代表豁免通过的 14 至 20。这里只检验当第一次反制没能打断时会发生什么，不拿这个结果替换原骰。

主尺为固定斜格 5 尺。若只有主尺出现内部矛盾则隔离整批主尺记录，备用尺须整批通过。两套均有矛盾时不选取结论。不同规则导致的正常数值差异不触发切换。上一轮和本次对照不能替代全部职业、子职、构筑和普通替补的完整冒险日重评。
