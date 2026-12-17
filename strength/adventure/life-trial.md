# 五个本职的队伍生还试算

[主要结果和待定口径](../../docs/work-notes/2026-12-17-life-trial.md) · [离线试算页](../../docs/weight-preview/survival.html) · [证据目录](../../docs/work-notes/adventure-policy-evidence/life-trial-20261217/)

这组程序只读既有公开史料，在独立目录组装工坊。输出全部标记为 `rankEligible=false`。没有修改 [原配比](../reader_dimensions.py)、[死亡和生还的定义](survival.md)、原入场先攻或历史执行包。没有把任务完成率或剩余生命当成职业综合分。

## 三种来源要分开读

1. [旧版筛查](life_trial.py)以固定版 `profiles.jsonl` 和 `terminal.jsonl` 为输入，核实摘要、题卡、每级两队各两批和相同替补。另从原始逐场回执逐项比对 100 套本职等级记录，64,000 对均可还原相同的任务与生存计数。区间下界用本队下界减替补上界，反之得上界。每级每题在阶段内等权。旧版没有完整的倒地后续，不能向其中移植某个工坊的死亡率。
2. [原山门和海湾](survival_pair.py)的 `cases.csv` 只取 `comparison=reference`，从双方四个原始状态与任务上下界重算，并比对既有净增。不同地图、分工、控制办法与批次分别保留。山门沿用原图，海湾两种量法均列出，主条件沿用已验收的固定五尺。
3. [工坊](life_room.py)用 `retry_local.prepare` 冷建此前的 4D 执行包。把 17 级本职的真卡装进第二个位置，保持另外三人的等级、选择、准备和资源。内部 `cleric` 只是位置名，身份另查 `begin.team`。法师入场两次时，各自有独立的 Actor、法术位和行动。沿用 [法柱与本体](workshop.md)及[救援](aftermath.md)的局部条件。新表只算本次路线的实际三项交付，不从另一条路线补抽撤回、生还或余量。

## 角色与局部条件

- [各人承担的动作](life_guard.mjs)核对 2024 玩家手册。圣武士的六项豁免已有本人灵光，先去掉表内的固定项，再按当前资格放回。距离按房间、各自走完的尺数和拐角核对。目标能接触时，圣疗用附赠动作，每次最多投入 25 点，从本次尚未动用的 85 点开始支付。25 是项目分配。回气调用本人的现有资源入口。战士不屈、野蛮人狂暴时对物理伤害的抗性和坚韧狂暴受各自触发条件约束。死亡豁免按自然 1、20 和既有成败记录继续。未启用的反应、完整施法表、预布防和其他交战策略仍是范围限制。
- 先固定场景和可用办法，事后再代入权重。首批种子从 28246201、28974101 各取 64 个。第二批从 31027701、31946701 各取 256 个，只跑三人在 13 室、魔像优先攻击固定法师、先用群体治疗或趁能搬走时先搬的分工。第一批的另一种分工先救醒或稳定。更换优先攻击对象只改变相同条件下可见且能攻击的剑击目标。不能根据结局调换某个角色的条件。
- [接近法柱](life_close.py)限第一批。三人一开始就在西柱旁，向第二个位置提供刺剑。原本未准备解除魔法的战士、野蛮人和替补按约定持剑，持物也影响搬人。法师、牧师、圣武士保留解除魔法路线。核对 5R 刺剑、熟练、重击、攻击次数、狂暴伤害和动作如潮的实际支出。每一击单独过 AC 17、伤害阈值 10、柱体 80 HP。不把要求命中生物的效果用在柱上。跟原场景相比，变了装备、距离和分工，不能把全部变化归给武器。
- [搬人和改派急救](life_after.py)从开场重放。新选择只能从第一次真正可搬人的地方开始改变。含搬人的原路线全部重放，每组首批 60、第二批 183。未搬过人的开场保持原结果，仍在每组分母内。新增计重只改变原本负责搬法师的第二人，不会使原本拿不动的人突然可以搬动。曾在举起后才稳定、途中死亡、放下后再死的情况分别保留。用动作如潮时，额外行动与主动作分别登记，实际扣次数，同一回合限一次，不授予额外魔法动作。
- `breast`、`scale` 只试同 AC 的两种重量，不把护甲当作职业额外收益。野蛮人按无甲防御。替补是项目中的普通位置，没有推定其额外法术、护甲训练或购买权。未加入背包和其他装备。人物体重、搬起要用动作、普通搬运需要空出双手、把同伴放在安全侧的做法，均继承本题设定。
- `grip-*` 在原搬运机会中另试同体型擒抱。只允许已在五尺内、空手、面对零生命昏迷法师的搬运者，使用攻击机会，其余攻击放弃。普通移动按每尺花两尺处理，超重者在这条对照里不再叠加限速。拐角前逐段记账，按先攻继续结算追击，恢复行动立即放开。`rush-breast` 另准战士以动作如潮追加疾走。没有试图拿这些局部结果推定其他重量、种族、装备或所有遭遇都适用同一裁定。
- [首轮约定](life_order.py)按第二批原条件，只改固定法师首轮是否回避，并保留剔除灵光对其他人的加值的因果对照。保留本人加值的那一支不能当作玩家选项。这个问题从数据中发现，仍用原开场找原因，不能当成第三批独立验证。

## 数据与验收

`screen.csv` 按本职、题目或阶段、队伍、参评队／替补／净增列出。工坊两批分别查 `arms.csv`、`net.csv`、`pairs.csv` 与 `fresh-` 同名文件。时间对照查 `timing.csv` 及 `timing-pairs.csv`。任务码依次代表停柱、通过和压制本体，Y 表示完成。状态码按固定法师、参评位置、魔契师、游荡者排列，A 活着并脱险，H 稳定并脱险，D 确认死亡，S 和 U 未决。退路的五轮截止与随后伤亡的结算时刻分别核对。诊断列 `residual` 为生还净增减去 25 倍的全员通过概率差，概率用 0 到 1 表示。它只用来找“没能全员通过就恰好死一人”这一假设的反例，不进入任何加权结果。只看双方任务相同的局部子集也不作评分。

初版交叉复核时，发现先前轮次是否挥剑会挪用后来轮次的取骰次序。32,896 次比较中有 379 次不一致。初版和试跑数字均废弃。按时刻、行动者、动作、对象、尝试和骰子用途分开后，重放全部确认组。[核验程序](life_review.py)检查人物、实际支付、行动冲突、伤害阈值、法柱判定、搬运与速度。[报告程序](life_report.py)另查多组共同的剑击、解除检定、急救和死亡豁免。核到实际触发的项目才计次数。相同部分不得挪用骰点。

本轮共保存 13,208 次工坊执行，包含 2,048 次时间与灵光诊断。两批合计只有 640 个不同开场。两段直线通道各 20 尺，没有斜步。握持伤员走 15 尺还不能过拐角，铁魔像追上时另付移动，按实际能否挥剑结算。两种量距在直线等价，本轮没有触发[整批回退](grid.md)。若同一处两种量法都不成立，先修共用通道再重放。

在 NERO-FLOW 单机使用物理核心，临时目录位于系统临时区。按项目分工，连续回放、规则和归因核查由本轮直接完成。重新构建结果时用下面的命令。临时文件保留到验收结束，复算不会改写仓库内的证据。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1
study=$(mktemp -d /tmp/dnd5r-life.XXXXXXXX)
workers=4
python -B -m strength.adventure.life_room "$study/base/first" --workers "$workers"
python -B -m strength.adventure.life_room "$study/new/first" --workers "$workers" --confirm
python -B -m strength.adventure.life_close "$study/base/first" "$study/base/blade" --workers "$workers"
for batch in base new; do
    for rule in retry walk surge breast scale grip-breast grip-scale rush-breast; do
        case "$rule" in
            grip-*|rush-*) prefix=route ;;
            *) prefix=after ;;
        esac
        python -B -m strength.adventure.life_after "$study/$batch/first" "$study/$batch/$prefix-$rule" --mode "$rule" --workers "$workers"
    done
done
python -B -m strength.adventure.life_order "$study/new/first" "$study/order" --workers "$workers"
python -B -m strength.adventure.life_report --root "$study/base" --fresh "$study/new" --order "$study/order" --out "$study/out"
python -B -m strength.adventure.life_preview --root "$study/out" --out "$study/survival.html"
```

用仓库里的证据直接复核，不需要原临时目录。

```bash
python -B -m strength.adventure.life_report
python -B -m strength.adventure.life_preview
python -B -m unittest discover -s tests -p 'test_adventure_life_trial.py' -v
```

定向回归覆盖生还、后续救援、工坊撤出、通行证明、重试、量距与本次试算，52 项 Python 和 25 项 Node 检查通过。新测试冷建 6 个位置选择并各重放两个开场，另从压缩记录还原全部表格。原调权页和四套评审技能包的校验通过。离线页面在 390 与 1366 像素两种宽度各测试全部 48 个可选条件。

这次没有重跑所有职业的新版整日任务。此前的[名册边界](roster_review.md)仍须逐项完成。不得将旧程序的二十题筛查、新版工坊的一个局部片段及早期山门和海湾结果拼成正式评分。
