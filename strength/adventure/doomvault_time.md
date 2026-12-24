# 2E　交接、休整与持续中的法术

[本轮结论](../../docs/work-notes/2026-12-24-horizon.md) · [交互比较](../../docs/weight-preview/horizon.html) · [来源和逐项指纹](../../docs/work-notes/horizon-20261224/evidence.json) · [前一轮](rejoin.md)

## 复算已提交的结果

在有固定版本规则资料的项目根目录运行。程序按原始输入和执行包指纹核对，重建全部汇总表，检查最初的 32 个分层开局有没有发生无关变化。页面命令不带参数时校验现有页面。

```bash
python -B -m strength.adventure.horizon_report
python -B -m strength.horizon_choices
python -B -m unittest discover -s tests -p 'test_adventure_horizon_window.py' -v
python -B tools/build_review_skill_bundles.py --check
```

从空目录重放时只用物理核，下面以八个核为例。若上次运算中断，保留同版请求和逐场文件即可续算。报告的输出目录必须是新的。复核可以只读已提交的精简记录。

```bash
set -e
work=$(mktemp -d /tmp/5r-horizon-XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
play="$work/native"
mkdir -p "$play"
python -B -m strength.adventure.horizon_ward "$play" 8 keep aid4 ward-key ward-medic
for run in exile resume tracks tail watch shelter courier assemble
do
  python -B -m strength.adventure.horizon_"$run" "$play" 8
done
python -B -m strength.adventure.horizon_report "$play" "$work/check"
python -B -m strength.adventure.horizon_report "$work/check"
python -B -m strength.horizon_choices "$work/view.html"
cmp "$work/view.html" docs/weight-preview/horizon.html
```

## 固定的输入

沿用上一轮现场、两批各 64 个开局、每批九级和十级各 32 个。牧师已有对应准备。第一段不使用队友协助黑门的新增分支，沿用有施法支援的同一套流程。已经允许在二环位耗尽、仍有威胁和至少两个一环位时用一环治疗真言。除上轮验证所用的 32 个开局，另 96 个也按同一规则重放。[第一段](../../docs/work-notes/horizon-20261224/openings.csv.gz)和[分组表](../../docs/work-notes/horizon-20261224/summary.csv)区分全批、等级、批次及固定子集。

| 组名 | 记录数 | 复核要点 |
| --- | ---: | --- |
| [wards](horizon_ward.py) | 1,024 | 四套开局、两种量距、128 个初始状态。与上轮重叠的 128 条控制记录逐项比对 |
| [exile](horizon_exile.py) | 320 | 允许同地返回的放逐 256 条，屏障阻止首次尝试 64 条 |
| [regroup](horizon_resume.py) | 2 | 接续第 2 场恢复行动后的现场，重核原行为、钥印和时钟 |
| [trails](horizon_tracks.py) | 128 | 两种踪迹条件、两把尺、32 个相同开局 |
| [deeper](horizon_tail.py) | 384 | 六种投入、两种时段安排、两把尺、16 个相同开局 |
| [watchpost](horizon_watch.py) | 32 | 满足弹药耗尽或巨魔生死未决条件后，把同开局的两种时段、两种量距与两种箭量都复算 |
| [shelter](horizon_shelter.py) | 64 | 从战利品中补足回门房需要的钥印，不能借走后援手里的主钥印 |
| [courier](horizon_courier.py) | 64 | 只有目击红袍巫师倒地且实际能抵达时才查身上的钥印 |
| [assemble](horizon_assemble.py) | 128 | 两套取钥范围都在原队重新集合后进实验室，能同一回合完成的收纳要实际占用动作 |

这些会话共用 128 个开局。每隔四个编号取一个组成 32 场，每隔八个取一个组成 16 场。两者重叠，不是新的独立开局。不能按会话数平均。脚本和原始数据中的 `level`、`seed`、`lane`、`arm` 分别标识等级、开局、量距和事前选择。时刻均为从开场算起的秒数。

## 时间和资源

- [时钟](horizon_time.py)分别核对是否有接应消息、能否抵达、已知可安全停留的时间和真正有空的时间。信息不足时保留未知。测试中的两种后续安排由环境给出，不作为第一段角色能读取的情报。实际恢复要有四份完整收据。短休使用本职生命骰、奥术回想和契约位的实际记账。牧师不恢复普通法术位。没有模拟自选长休或以八小时倒推必然安全。
- [防死结界](horizon_ward.js.inc)只覆盖一名队员。多次攻击逐击决定是否继续攻向原目标。一次本会归零的伤害让生命变成 1，保留当前物品。若已在维持灵体卫士，按实际伤害检定专注。下一击照常处理。原题内没有无伤害即死的对应使用场合，没有把这条分支当成已验证。
- [放逐术](horizon_exile.js.inc)只测牧师用四环位对付 35 区的巨魔。检查可见、距离、手、材料包、专注和真实支付。巨魔按官模原怪物资料，魅力 7，豁免修正 −2。半位面作为隔离位置，随身物品一并转移。期间不能观察过门、攻击或拿钥匙开门。伤害引起的专注检定使用独立骰序。失去专注或满一分钟，回到原来位置所在的小片区域。沿用该任务的区域站位，地点允许多人，不宣称已经逐格处理拥挤时最近空位。
- [循迹](horizon_tracks.js.inc)只算第一次立即追赶。巨魔察觉闯入者后失去视野，回到现场，未见眼前目标时才尝试。普通足迹按一个搜索动作、DC 15 感知（求生），多组足迹给优势。明确去向组用动作疾走。两组都要从回归点走到大厅、北门，再用钥印过门。没有循迹成功就没有北门方向。查找失败后在狭小地形重寻踪迹至少需要十分钟，可能影响更迟的调查，本次未模拟长时间搜捕。
- [第二段](horizon_tail.js.inc)以实际后援通行作为接手条件。未到达、有人仍不能行动、安全性不足或会越过尚未处理的警戒时，保留原结果。法师从门房获准进入 33 区，其他人也须从门边走到会合点。统一用一小时安排短休或搬运物资，后者占满每人的时间。然后才收到查清 35 区的追加任务。场景借用出版物中的补员，搬运安排和追加任务是项目条件。
- 援助术按八小时逐人保留最大生命与当前生命的变化，不能在第二段重新加一次。等待第二段才施法的组需要还有一个四环位、可用动作及三个在场对象。所有测得的结束时刻都早于增益到期。跨过到期时刻时不再报告有效剩余时间，本次未推演效果消失后的生命变化。
- [观察记录](../../docs/work-notes/horizon-20261224/windows.csv)中的 `all` 保留全部 16 个开局，`shared` 要求所有做法都真的走到第二次交战。`firstFull` 只核对第一段。`complete` 还要求真实处理补员。`bothStanding` 另要求结尾四人都有生命值。不能把三者相加。主表仍使用现有装备，额外一壶箭见[独立检验](../../docs/work-notes/horizon-20261224/arrows.csv)。
- [回门房](../../docs/work-notes/horizon-20261224/access.csv)是另一套对照，使用 `assemble` 条件比较取钥范围。按粗粒度的战斗地点，沿途只拾取已在身边且确实掉落的钥印。从庭院去红袍巫师倒地处，沿已连接的近点、台前、房间和门口实际移动，另外花一个动作搜查。是否能看见倒地、能否走通、交涉者是否被延误，都可能改变此前结果。缺钥印时不强行让队伍分散，未穷举其他回程办法。

## 复核和修正

[第一段校验](horizon_check.py)检查法术位、逐击生命、动作、物品、通行和法术持续条件。[后续验证](horizon_after.py)逐条核对动作前缀、接应者、实际时间、过门和死亡。原生执行包的投影点用[统一量距](grid_policy.py)和独立整数距离交叉核查。任一主尺内部矛盾而备用尺核验通过时，整批按备用尺解释。两个结果不同、资料缺口或尚无后续处理都不触发换尺。

调试时修复了防死结界变量与庭院房间表重名的问题。第一批验收发现原校验器把所有本应归零的攻击都要求结算为零。新校验必须同时有施法、消耗和具体命中凭证，才允许这一次变成 1。旧记录未动。后续一批运算被终止，按逐场指纹续算。9 级第 32 场的一次暂时归零触发补查，实际等到巨魔下一轮才判定火焰阻止再生。另用第 24 场检查箭量，依 2024 版箭支和箭袋的价格、容量与当前可支付的钱重建库存。

[报告生成器](horizon_report.py)同时验证输入、当前文件指纹和压缩记录。公开结果只含必要记录，原生运行包留在同步目录之外。没有更改原成绩、正式发布版本或历史战斗策略的指纹。
