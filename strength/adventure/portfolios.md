# 纯职路线、法术选择和物资条件

[查看这轮实测](../../docs/work-notes/2026-12-18-careers.md) · [离线试算](../../docs/weight-preview/index.html#career) · [按条件查表](../../docs/work-notes/career-options-20261218/report.json)

## 三个问题分开回答

| 想知道什么 | 先锁定什么 | 怎样比较 |
| --- | --- | --- |
| 这份兼职路线值不值得照着练 | 一份具体人物的起源、购点、装备、技能、专长和升级史 | 与同起点继续升本职的路线逐级比。在第一次分叉前，同卡必须同结果 |
| 一个子职通常能发挥多少，哪种配法特别适合它 | 事先有根据的几种打法，每种打法下的完整成长路线 | 先跑完每条路线，再按打法汇总，同时列出招牌路线和适用条件 |
| 面对这项任务，角色能否换出一个办法 | 当时已经获得的情报、队员、已付成本、可用时间与资源 | 只改变当时可变的选择，保留原本能做的低消耗行动。换人后允许重新分工 |

[现行具名库](../build_scope.py)按原稿逐级核对。升到 20 级仍只有一个职业的实例归所属子职。兼职要求每个达到子职等级的职业都已明确子职。这批 2024 职业在本职 3 级选择。新增不同规则版本时须核对取得等级再接入。独立来源、数值与历史审计仍保留全部原稿。

当前发布文件、调权页、榜单与清单只展示符合条件的构筑。原始测量的核验通过 `build_careers.load(folder, archive=True)` 和 `python -m strength.adventure.named_selection --archive --out /tmp/...` 进行。原始测量库和当前参评范围各自有独立的数量与身份条件。旧实验对照用[当时的完整名单](../../data/strength/history/publication-before-build-scope.json.gz)，核对解压后的原始 SHA-256。部分旧回执包含了读取程序自身的指纹。[复验规则](study_sources.py)同时锁定当时的完整回执和为读取旧名单而修改的文件，仍逐项重算并比较记录。不能把旧名单拿来报名。

## 一条路线的边界

1. **升级时的选择。** 包括职业顺序、属性、技能、专长、武器专精、法术的取得和替换史、法术书、祈唤以及造物方案。每次更替按对应规则写入成长记录。不同的固定法术列表可能改变主要分工。若只是同一打法内部的选择，在本组内分配份额。两个开场暂时相同，后面升级、换备或免槽资格却可能不同。
2. **通常带什么。** 在不知具体遭遇时，按角色日常用途、队伍已有分工和模组公开前提，确定通常准备的法术与自购物资。购置按整份预算扣费，保留未花金币、负重、双手和耗材数量。法术位可以支持多个用途，不能在每个用途下都当成独立储备。
3. **实际取得的资源。** 模组初始物资、奖励、卷轴和借来的物品要记录取得过程、持有人、可用时间、同调和消耗。礼包编号只是一种环境条件。不同来源给的同名法术或装备保留各自限制。不能在知道战果后倒填分配。
4. **临场调整。** 取得情报不等于已经做完准备。按职业核对休息、读书、抄录、换备和部署。只因一次合法休息换入一道法术，不会多生成一名参评人物。技能或法术恢复后还得追到后面是否真正用上。任务、生还、时间、支出和未判结果各自记录。

[汇总程序](portfolio.py)接收同一条件下完整路线的结果。默认给各打法等份，再在打法内分配。缺少真实采用率时，这是检验结果对选择有多敏感的假设。使用者若给出比例，须覆盖所有参与的分支且合计为一。重复记录不会扩充权重。不同物资条件和不同队伍分别核对，不允许取每道题的最强路线。跨等级对照需要逐级记录，不能在缺项处插入另一份构筑的成绩。

## 复算方法

使用项目固定的英文规则、实际评测资料和 Python、Node.js。运行目录应在同步区外。并行任务由[物理核工作进程](../physical_workers.py)限制。以下步骤按顺序运行，工作目录首次使用时生成。并发数可调小。

```bash
work=$(mktemp -d /tmp/5r-options.XXXXXXXX)
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python -B -m strength.adventure.portfolio_scan "$work/openings" --workers 8
python -B -m strength.adventure.career_replay "$work/cases" --workers 8 --samples 256
python -B -m strength.adventure.career_bard "$work/cases" --workers 8
python -B -m strength.adventure.respite_followup "$work/cases" --workers 8
python -B -m strength.adventure.respite_isolation "$work/cases" --workers 5
python -B -m strength.adventure.career_report --work "$work/cases" --openings "$work/openings" --out "$work/report"
python -B -m strength.adventure.career_report --out docs/work-notes/career-options-20261218
python -B -m strength.weight_preview --check
```

- 第一项使用 `same`、`paid=False` 的全词表输入。每个身份、等级固定其余条件，仅改变窗口或配发。按原始权重合并完全相同的清单集合，再比较两种条件下分布的总变差距离。一个族内的可选形态不拆成等概率路线。字段差异不证明权限、换备、取得或生效。
- 第二项按十条原稿路线、三种纯职战斗大师打法及选法、备箭与保留法术位对照重放旧题。冒险日为双方各五题同权，现场岗位为 17 项各两个分支，沿用另一批决定可代劳者的方法。队友依照各自的属性与明示熟练重建。候选不读取题号更换通常准备。未接入新任务的目标、行动和时钟不能视为已验证。旧控制器中的个别分支仍使用敌人的参数或共享骰序，不能据此签收正式版。
- 第三项核对三份[诗人成长记录](bard_selection/README.md)。两份同条件 XPHB，另一份在 8 级支付 AU 专长代价。三份都按当级锁定普通列表。支付记录区分直接法术位、额外授予、免槽和祈愿复制。并未证明每一道已选择法术的所有用途都已接入任务。
- 十分钟是新增压力条件，只在原控制器考虑休息、四名队员可集中，且假定整个时段双方能维持 30 尺内距离、不受打断时开放。仅试第二环，已维持其他专注时保留原专注。依次执行 100 个六秒回合，完成才扣位，合格目标恢复相应资源，按既有策略至多再用一颗生命骰。只有本人的长休重置受益资格。此处只给短休利益，不额外触发普通短休换备。旧题的开场时间和这一条件均不是原模组统一承诺。
- 第四、五项按相同开场拆分等待、警报、扣位和实际恢复。为了定位程序原因而禁用效果的对照不是玩家的行动选项。单独的恢复骰不挪用后续敌人骰序。仍须对行动分叉后的消耗和重合骰序分别检查。未用完的激励、恢复受到的伤害和已经完成的任务不能相加。
- 这里没有新增地图裁定。保留斜格固定五尺主条件和交替五尺、十尺对照。按[整批规则](grid_policy.py)确认主条件出现几何矛盾、且完整复核过对照后整体回退。单纯结果不同不触发回退。

## 数据字段

- `fighters.csv` 和 `reserve.csv` 收录预先选定的配法和资源策略。hybrid 为原稿升级顺序，archer、single、twin 为纯战斗大师长弓、刺剑对决、短剑弯刀双持。support、reach、control、thorns 依次是神导术和治愈真言、荆棘之鞭和治愈真言、神导术和纠缠术、荆棘之鞭和纠缠术，均保留星光飞舞。heldout 仅检验能否在另一批开场复现预选策略。两批都已用于研究，不能代替未见的新验证集。
- `switch.csv` 按第二击或第三击取得时点，统一将纠缠术换成治愈真言。只在具有完整逐级记录且当级整张人物卡一致时复用。每级重新开始相同日程，未模拟跨级战役库存。
- `all.csv` 为十条固定路线的两项试算。value = 0.50 × day + field。day 单位为队伍任务净增百分点，field 已乘原权重。batch 0 表示两批合看，both 表示两队等分。不能将这些数值与已发布综合分拼接。
- `bard-profiles.csv`、`bard-payments.csv`、`bard-levels.csv`、`bard-stages.csv` 分别记录人物与成长依据、实际支付、逐级表现和分阶表现。hour 为原有休息机会，ten 和 noCast 分别允许或禁止在有限时段使用祷言。
- `respite.csv` 中的每一对均在同一批次、队伍、任务和等级下比较。Up、Down 统计变好或变差的开场数，Sum 为有符号合计。used 指队伍实际支出的激励，inspiration 是结束时余量。split.csv 的两段名称按后者减前者，观察不同处理是否改变结果，不能当成互相独立的样本。
- `openings.csv.gz`、`paired.csv.gz`、`costs.csv.gz`、`plan.json.gz` 保留逐级扫描、分项净增、使用次数和输入指纹。equipment.csv 将职业装备和向导背景分开核账。所列重量为初始物资与余款，不含未来战利品，也未给严格负重另加惩罚。
