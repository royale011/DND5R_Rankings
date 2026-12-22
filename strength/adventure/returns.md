# 1A 的路口、岩架和返程

[看实际分差](../../docs/work-notes/2026-12-22-returns.md) · [切换条件](../../docs/weight-preview/returns.html) · [可复核的表](../../docs/work-notes/returns-20261222/) · [分段重复和评分接口](branches.md)

一级采用《Phandelver and Below: The Shattered Obelisk》第一章，二级作同阶对照。地精和狼沿用章节数据。两队都是牧师、魔契师、游荡者，再加法师或普通替补。守军没有队伍评分信息。生还始终另记，不改一车完整签收 75 分、希尔达活着回村 25 分的试算口径。72 小时是观察上限。没有给原作补一个处决时间。

## 一次开局的权重

- [开局登记](return_openings.py)把旧的 512 对与另外四段各 128 个种子分开。新增名单前两段归 A，后两段归 B。两级、两队、两把尺分别按相同名单走，不能据此把一级样本数乘四。四段按偏移交织，只为断点续接。新增开局跑原策略时预先登记为每次只用一组后续骰。精确枚举的调查人数仍服从原概率。其余补充对照用于查找差异，不能当作未看过的正式确认。
- [原策略](return_controls.py)先取得官道结束时的实际观察。决定先送货的队伍使用短休前的记录，可以多花一个动作取回装备。选择短休的先结算，再按[路口分工](convoy_inputs.py)决定去向。替补队也重新分工。核对选择前的生命、生命骰、法术位和时间。没有通过伏击的开局不安排驾驶者。
- [核验](return_records.py)比较旧版已公开的每条摘要。新执行检查请求、程序、动作前段、完整收据及统一量距。第二次接敌不能沿用第一次的先攻或调查骰。现有重返记录在初次撤退前均未掷过调查人数。若两次都触发，当前程序中止汇总，需先把第二个独立节点登记进评分树。
- [汇总](return_summary.py)先按开局还原未触发的一条或完整四种人数的期望，再用[正式接口](repeated_scoring.py)计算两队的成对差。每个开局只有一份权重。队友能否存活、交货与救出人质分开。保留较宽的未确认交付范围与程序原本明确标记的缺口。后者可能漏掉可继续行动的局面。两者都不能当成新排名。上下 2 分和方差改善 10% 仅供校准。

## 从中止处继续

1. **官道。** [落败后](return_loss.py)四人按各自的击昏时点恢复。先按被劫分支隔离借用装备及掉落武器，不据此推断谁实际带走了所有物品。确认都能走后，实走十二英里到村。车、牛和补给不跟随，不把路边的位置标记当成可取用的战利品。没有自动补发装备、报酬或第二套车货。没有向替补虚构法术书。装备总价是借用品的标价，不能当作角色的现金或确切损失。
2. **入口与失约。** [撤退](return_checkpoint.py)接着原回合结算。沿用[西岸](duty.md)出图三十尺处断开视线、有同伴留岗且本回合可以在图内接战才追近的条件。守军已清时检查稳定和实际苏醒。撤离时实际支付移动、追击和拖行。没有因司机先到而给其他人返村。司机回到路口而队友没有出现时，失约本身不会暴露伤员位置。回防用 120 秒，首领在场且有下属可用时派同伴回报，去、说、回均有时刻。四人再次进洞要走完五英里，不能借用旧向导。先前已经触发增援并接敌、没有分队或队伍减员时，试算优先把能撤的人送回。对照中不从村庄再免费开启一局。
3. **H4 西路。** [坍塌](return_fall.js.inc)按触发一刻的占格结算。原文说东半段，没有给格心名单。按本项目的[局部坐标](return_map.mjs)，岩架在 (9,6)，东侧斜坡在 (10,6)，溪道口的边界格在 (11,6)。常规候选取前两格，另试只算岩架和三格都算。过了岩架的人已在西边排队。坍塌的 2d6 掷一次，每名受波及者独立掷敏捷豁免。落石、蛇的伤势、已发出的命令和放过的洪水不因重新入场而还原。没有实际交战时，可以让刚苏醒者压后。没有守卫能执行放水命令的局面另查，不把桥上的岗哨凭空移除。
4. **照应和撤离。** [接应](return_help.js.inc)要求先看见伤员。已在西侧的人按排队位置、困难地形和回程扣移动。走不回时下回合再走。东侧施救者必须能到达合法格。援手、医疗包、治疗真言按原回合支付。威胁结束且没有待决洪水时，[撤到弯道](return_cover.js.inc)核对空手、起身、靠近、取装备、擒抱及双倍拖行费用。只有一名施救者能动时，两端都要有原来同行的搬运工照应。按实际路程往返。保留可安全停在 120 尺外的假设，等待生命恢复不送短休。最多三次实际进入西路，抵达上限也不直接给分。
5. **囚室与首领洞。** [独立对照](return_follow.py)只改一处条件。叶米克在战败后仍有交涉条件时，检查既有[重谈依据](crag_terms.mjs)，包括可观察到的战果和恢复后能站立的人数。即使答应，也要走完首领战、取证、交接和送回。另一路只在幸存者都实际位于井底、有人能行动、上层没有已启动的追踪等事件时尝试从已清理的侧道撤出。须有可用照明，仍扣起身、穿过侧道、取车、赶路和交货的时间。假定没有追加追兵。井口仍堵、有人悬在井中或仍在上层时，不把他挪到下层。
6. **施法策略。** [一级官道对照](return_reserve.py)重用新增名单。只改第一战的魔法飞弹。常规组按已有动作使用，保留组停用魔法飞弹，在六十尺内改用冷冻射线，折中组只在还剩一个一环位、四名队员都能行动且眼前敌人至多两名时暂留法术位，仍须确认戏法的射程。下一回合重新判断。保留护盾术的反应和后续施法。对照不让法师看到后续检定。两种新用法都重放整个后续流程。[核对](return_spells.py)要求重新执行的常规组与前述同一批次的实际分工、调查人数、交付、伤亡、截止时点一致。比较第一战后两种打法都赢的子集时，仍把未通过的开局放在整批分母里。折中策略是在看过极端对照后提出的，未独立确认。

如果洪水将人员冲散时岩架还完好，上方队员留在已通过的一侧。由下方确实能行动的同伴支付点火、走近、拖行、守候和返回的成本。长时间等待后，返程仍要有照明。原有过路记录只用来证明谁在上面。下方各自另掷，承受新触发的坍塌。此时还要另外复核边界格是否波及旁人。[洪水分离补跑](return_flood.py)将这些结果按原先开局、队伍、施法方案和骰面替换进同一笔权重，往返凭据见 flood 表。

## 怎样查表

- `records.csv.gz` 保存整日基线及补跑的分支。旧记录与新增记录按 `source` 区分。关联时先看 `origin`，同一条路线又做了单独对照时看 `parent`。不得把文件行数当独立开局数。四位 `life` 依次对应参评席、牧师、魔契师、游荡者。V 为实际返村，D 为确认死亡，问号为未决。法师席的运行编号始终是 wizard，实际身份看 full 或 ref。
- `summary.csv` 分列原策略 origin、西路 ridge、接通其余后续的 standard，以及分别打开井底撤出 base 或重谈 offer。旧开局的 64 对预演另列接应、排队及波及范围。每项保留两边的实际份数、分差和生还。只有同一阶段的 A、B 能相加还原其样本。各组净增按自己的分母算，不能直接相加。
- `roads.csv` 对应[一对开局一行](../../docs/work-notes/returns-20261222/paired.csv.gz)。share 用全部开局作分母，conditional 用该组作分母。pending 逐个中止原因列出人数和未确认目标，exposure 按最后位置或状态归类。wide 用未确认为已交付的目标所剩分值算最宽余量，flagged 只看程序标记。两者各自除以全批开局数。changes 与 history 接续此前的均分和净增方向复核。
- `boundary_plays.csv.gz` 和 boundary 对照新增开局。只在掷豁免前有人站在差异格时才需重跑，其余保留原开局的实际结果。按[共同伤害和各自豁免](return_edges.py)核验后，重新合入整日分母，不能按坍塌次数或落石命中的人数加权。
- `spells.csv.gz` 对应三种第一战策略。strategy_pairs 及 strategy 的 spend 列是常规组。hold 列是跟它比较的用法，具体看 alternative 的 hold 或 adaptive。pairedChange 与 otherChange 合计为整批变化。只有两种打法都赢、确有观察记录的开局才比较生命缺口和法术位，wounds 指路口第一次决策前相对生命上限的缺口，包含已受治疗的影响。beforeRest 和 slots 分别为第一次选择和实际出发时的余量。

## 复算

沿用[上一轮复算](branches.md#复算)的外部工作区、`$cc`、`$reps`、`$w/junction` 和物理核心数 `$n`。本轮的中间记录也全部留在同步目录之外。各段按以下顺序跑。相同程序和输入才能续用断点。独立核验会拒绝缺支、重复、原样本对不上、施法前库存不符和只跑一个量距。只有固定五尺发生实质几何冲突且交替方案完整通过时才整批回退。若交替方案也有冲突，先隔离。

```bash
run_adventure_module() { python -B -m "strength.adventure.$1" "${@:2}"; }
u="$w/returns"
mkdir -p "$u"
run_adventure_module return_openings "$w/junction" "$u/starts" "$n"
run_adventure_module return_controls "$w/junction" "$cc" "$u" "$n"
for source in old fresh; do
  run_adventure_module return_ridge "$cc" "$reps" "$u" "$n" west "$source" 0
done
run_adventure_module return_checkpoint "$cc" "$reps" "$u" "$u/guard" "$n"
run_adventure_module return_loss "$cc" "$reps" "$u" "$u/loss" "$n"
for stage in shelter base offer appointments pilot; do
  run_adventure_module return_follow "$cc" "$reps" "$u" west guard "$stage" "$n"
done
run_adventure_module return_edges "$u" west guard "$n"
for stage in road day adaptive; do
  run_adventure_module return_reserve "$w/junction" "$u" guard "$n" "$stage"
done
run_adventure_module return_flood "$u" west guard "$n"
run_adventure_module return_report "$w/junction" "$cc" "$reps" "$u" "$u/check" west guard
diff -qr "$u/check" docs/work-notes/returns-20261222
python -B -m strength.return_view
```
