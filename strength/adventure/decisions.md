# 如何复查同一队伍的不同选择

[读主要结论](../../docs/work-notes/2026-12-13-decisions.md) · [同级分工表](../../docs/work-notes/adventure-policy-evidence/decisions-20261213/people.csv) · [完整运行程序](decision_days.py)

本轮不改发行、分数、权重、DPR 和档位。先问程序能否找到并保留解法，再问团队采用哪条解法，最后检查实际交付。各表都保留未判定结果。下面的试验没有给决策习惯或情报分配出现率。

## 搜索与执行

[通用搜索器](policy.mjs)只接收公开行动、明示先验和当事人已知状态。操作只改标签时合并。换人、换来源、改变成本、时机或后果要分别尝试。行动之间按来源、条件和后果的稳定顺序查，不凭名称决定先查谁。每种首步分到独立的预算。固定模型及推演深度，增加节点数会延长同一搜索顺序。不同的实际消息与剩余资源需要重新规划。

`budgetSeries` 保存每档的首步和后续分支。分支的键包括当事人已观察到的结果。看不出差别的两个结果共用后续决定。失效的持续条件先结算，不能等到下次工作完成时再让它恢复。

- `lowerBound` 是在所给预测模型中可以得到的保守值。有尚未结算的动作但推演已被截断时，该分支按下限零、上限一保留。可以合法停止时，下限包含已实现部分。
- `upperBound` 也考虑没有入选的备选策略。`predictedValue` 可以用进度估计帮助决定先试哪条路。这三个数都不进入任务成绩。
- 数值使用浮点计算。只有每个正概率分支都已证明达到目标，才标 `allBranchesMeetGoal`。不要从显示为 1 的期望反推。待结算动作缺少后续时标 `hasPendingGap`。节点、深度和重复状态截断分别报告。
- [送件执行器](live_pilot.mjs)等真正完成或失败后按最新观察重算。执行日志记录计划摘要，调查失败后会不会再次行动取决于实际时间。其他日程使用各自的原生控制器。

## 玩家会怎样分工

[选人程序](decision_policy.py)只看四人的候选技能和协助资格。两个问题交叉成四种情况。

| 变量 | 第一种 | 第二种 |
| --- | --- | --- |
| 时机 | 先定主手，再找合资格的协助者 | 先把协助纳入比较，再定主手 |
| 对能力的熟悉程度 | 比较时只记得固定加值和正在评估的协助 | 比较时还记得该卡的保底和自身优势 |

两种习惯都按实际人物卡结算。预先知道一项特性可以改变人选，未想起它也照常享有被动效果。默认有机会完成相应协助，协助者必须具备该项熟练、不能协助自己，优势不叠加。实际环境不满足时不能沿用。选择只比较预期检定总值，平手时优先省下协助，再按席位和技能名稳定排序。角色队与替补队逐组使用相同习惯和相同三名队友。

[全等级对照](decision_trials.py)先在每一种实际配置和诗人队友组合上选人、结算，再按原有构筑比例合并。逐项输入见[7、8 级检定](mission_checks.md)。只有 7 级守卫和符文、8 级交涉和雕刻是原等级。这里检验已知解题方式下的分工，不能覆盖额外法术、替代机制、时间紧张时的协助或整场冒险。没有证据证明玩家在其他团练过某项能力，故不用法术入书等级或经历的等值遭遇数替代实际练习。

### 五组边界的适用范围

固定一道障碍、队伍和熟悉条件。用两种习惯各求角色队减替补队的差。只在该对照中取阶段内等级等权、四个阶段等权。若各阶段采用第二种习惯的比例 p₁ 到 p₄ 单调不减，依次用 `0000`、`0001`、`0011`、`0111`、`1111` 的结果，以 1−p₄、p₄−p₃、p₃−p₂、p₂−p₁、p₁ 加权。各权重非负且和为一。只有线性差值可作此处理。任意搭配不同玩家、跨阶段连续学习、角色资源结转、每步随机改主意、分档或重排都不在这项证明里。缺等级者仍保留已测行，不补零。

## 连续日程

| 日程 | 同条件改变的决定 | 另外核对 |
| --- | --- | --- |
| 1E | 一直赶路、普通移动，或进场看见敌人时暂停急行 | 进入和活着撤出分别判断。另给无人能复活、没有外援时的上界，只排除已有死亡时的全员撤离 |
| 2D | 已经防备门锁，短休是否换回任意门，法师不够用时是否请队友接手 | 法术书不在、没有测量、实际落点被堵。两种隐藏落点的首发传送前声明必须逐项相同 |
| 3D | 战士立即护持、首次有护持机会时等一轮、诗人负责、撤去护持 | [当前开门判据](breach.md)以真实通路为准。另按末三轮均护持、全程未打断重读同一记录。原卡只提供权重与原场景定位 |
| 4B | 接受承诺后不派人、按时派法师或游荡者 | 听到门锁情报或只听到担保安排，事后履约或反悔。真实获释和次日停战分别确认 |

每种条件两批各 32 个初始种子。相同初始种子不能保证分支后的骰子相同。一组动作可能改变下一项的资源、掷骰和时机。差值区间左端用后一组下限减前一组上限，右端反过来。上下限表示未结算目标留下的范围，不表示统计置信度。

## 从头复算

在包含公开资源的项目根目录使用新建的外部工作目录。下例为 Bash，按物理核数设置并发。先按[队伍准备](companion_roles.md)生成全部等级的 `sectors/native`，将其路径赋给 `native`。原生四题也可复用已验证且内容地址相同的父包和运行包。

```bash
work=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 UV_THREADPOOL_SIZE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m strength.adventure.decision_trials --native "$native" --out "$work/paired" --workers 8
for day in 1E 3D 4B 2D
do
  case "$day" in
    1E) name=mountain_return_edition ;;
    2D) name=storm_cove_edition ;;
    3D) name=breach_edition ;;
    4B) name=parley_edition ;;
  esac
  mkdir -p "$work/base/$day"
  python -m "strength.adventure.$name" --work "$work/base/$day"
  python -m strength.adventure.decision_days --day "$day" --base "$work/base/$day" --out "$work/live/$day" --workers 8
done
pilot=$(python -m strength.adventure.live_pilot --work "$work/pilot")
mkdir "$work/probes"
for start in 28151 43741
do
  node --v8-pool-size=1 strength/adventure/dispatch_check.mjs "$pilot" "$start" 32 > "$work/probes/probe-$start.jsonl"
done
python -m strength.adventure.decision_report --root "$work/live" --paired "$work/paired" --pilots "$work/probes" --out "$work/publish"
python -m strength.adventure.eye_trials --work "$work/eye" --base "$work/base/2D" --workers 8
python -m strength.adventure.decision_report --check docs/work-notes/adventure-policy-evidence/decisions-20261213
python -m unittest discover -s tests -p test_adventure_cove_eye.py
```

公开目录把单独运行的 `eye.json`、`eye.jsonl` 与 `publish` 的内容放在一起。`levels.json` 用索引引用重复的分数向量，仍保留各身份、路线、等级、队伍和目标。验收时逐级还原 20 张表，核对指纹，重算五个边界和同级速查。每个配置的主手、助手和具体技能可在复算生成的 `rolesNN.csv` 中查，0 是待测或替补席，1 是护卫，2 是向导，3 是另一名普通队友或固定诗人。排列顺序见 `MENUS`。同级验收只对原来采用的分工规则要求和先前表格一致。
