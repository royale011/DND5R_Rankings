# 复算常规配法的默认值与范围

[试算结果](../../docs/work-notes/2026-12-19-choices.md) · [调权页独立试算](../../docs/weight-preview/index.html#choices) · [来源清单](choice_sources.json) · [验收清单](../../docs/work-notes/choices-20261219/audit.json)

## 输入与边界

[汇总器](choice_balance.py)先登记每一层决定和完整成长史，后读结果。分工、是否准备一项重要能力、同类选法中的差别各有层级。每个节点分到的份额只来自上一级。新加一条同类路线，不改变上一级份额。实际权重可由一组完整、正数、合计为一的份额替换。没有这些证据时逐层等分。多个书目或团队条件不能混作更多份额。

同一完整成长史出现多个别名时合并。同名不同史、相同历史在两个分支重复领权重、子分支与父分支同时参评、在同一个位置登记两种未区分的计划、数据不完整或对照团队变化都会拒收。成长史的标识由逐级的实际新增、替换、已准备、法术书和高等级选择构成。当前测试两职业各自使用同版同一初始人物底稿。若把属性、起源、专长、武器、物品等可变选项纳入新路线，还须把它们的取得与代价纳入标识。不能仅凭两份末级清单或相同结果判为同一条路线。

每道任务用同一组开场，先取本队和替补队的差。每条路线完成整组任务后，先求各自的平均差，再按路线份额求默认值。上下界只从完整常规路线取。比较两人时，最小差是前者最低减后者最高，最大差反过来。只比较允许两种配法同时成立的相同环境。上下界严格跨过零才算交换先后。边界恰好是零只表示可能同分。

[旧两层汇总](portfolio.py)仍供已经签收的历史资料复算。本轮默认值只用于冒险日试算。原发布的综合分、官方百分位和评级不变。

## 重建

在带子模块的项目根目录，先按[开场输入步骤](relay_trials.md#复算)建立 shell 变量 `w`、`workers`、八个目录的数组 `run` 和 `$w/health`。并行数不超过可用物理核心数和 16。重建数据始终置于同步目录之外。每个程序的输出目录应事先不存在。下列命令在同一个 shell 执行。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1
x=$(mktemp -d /tmp/5r-paths.XXXXXXXX)
mkdir "$x/source"
python -B -c 'from strength.adventure.career_replay import prepare
from pathlib import Path
import sys
prepare(Path(sys.argv[1]))' "$x/source"
python -B -m strength.adventure.choice_catalog "$x/books" "$workers"
python -B -m strength.adventure.choice_days "$x/source" "$x/books" "$x/days" "$workers" 256
python -B -m strength.adventure.choice_days "$x/source" "$x/books" "$x/held" "$workers" 1024
python -B -m strength.adventure.choice_extra "$x/source" "$x/books" "$x/extra" "$workers"
args=( "${run[@]}" "$w/health" "$x/books" )
for pair in "check testpost" "all post" "fresh postnew"
do
  read -r series dest <<< "$pair"
  python -B -m strength.adventure.choice_station "$series" "${args[@]}" "$x/$dest" "$workers"
done
for pair in "check routeCheck" "all routeA" "fresh routeB"
do
  read -r series dest <<< "$pair"
  python -B -m strength.adventure.choice_giant "$series" "${args[@]}" "$x/$dest" "$workers"
done
python -B -m strength.adventure.choice_reserve "${args[@]}" "$x/budget" "$workers"
python -B -m strength.adventure.choice_continue "${args[@]}" "$x/routeA" "$x/routeB" "$x/continue" "$workers"
python -B -m strength.adventure.choice_recheck "${args[@]}" "$x/budget" "$x/cross" "$workers"
python -B -m strength.adventure.choice_probe "${args[@]}" "$x/verify" "$workers"
python -B -m strength.adventure.choice_probe --missile "${args[@]}" "$x/dart" "$workers"
python -B -m strength.adventure.choice_report "$x" "$x/report"
diff -qr "$x/report" docs/work-notes/choices-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_choice_balance test_timely test_weight_preview
python -B tools/build_review_skill_bundles.py --check
```

[汇总验收](choice_report.py)核对来源、每级人物、运行程序、前序结果和实测指纹。清场后续要读取原批的逐个开场 `.done` 文件，仅有合并表不能接续。合并后的正式证据在 [choices-20261219](../../docs/work-notes/choices-20261219)。`strength.weight_preview` 从这些表和旧版签收模型重建独立试算。不能为了让新版通过而改旧表签名。

## 如何读各组对照

### 逐级整日

[成长记录](choice_catalog.py)使用当版的法表和入书规则，还原 XPHB 的本职人物。诗人恢复和控场各半，控场中有传送术的两份历史再平分。法师三套书目各 1/3，十三级备选传送术与力场监牢各用 1/6。法师后续长休和短休只能动用实际已经入书且在当时允许的选择，不默认抄过卷轴。未获普通换备机会的诗人不重开升级名额。十三级的选法用于辨认整条路线，此前的等级不能提前获得这两道七环法术。

[整日重放](choice_days.py)从旧版人物和任务源重新建立独立运行包，只附加付款观察。每个等级有五项原整日题卡，每题两队，每队两批。按原表保留题内战斗和非战斗比例。每级内等权汇总，整阶对实际等级等权汇总。不会把一次场景检定或一段行程当作整日。两条既有诗人路线逐级对照[先前记录](../../docs/work-notes/career-options-20261218/bard-levels.csv)。只有同级的完整执行输入相同才共用运行结果。首测和复测分别执行 137 组不同的等级与输入组合，保留全部 220 个逐级身份。

- `weights.csv` 与 `growth.csv.gz` 存份额、逐级选择和证明。`daily.csv.gz` 的 party、ref 是整日完成分，net 是相减后换成百分点。primary、secondary、both 沿用每张题卡自己的交付判据，不能把这些数再加到整日分上。
- `estimates.csv.gz` 存 point、low、high 和默认值的分数形式。`individual.csv.gz` 保存每条路线的未舍入差额。scope 为 card、level、tier 时分别表示单日、等级和整阶。样本 first、confirm 和 large 分别使用 256、1,024 和 4,096 次。batch 为 0 时合并同一设置两批。按条件查不同队伍时不混用两个替补。
- `flips.csv.gz` 分开检查各本职相对普通替补是否跨零，以及诗人减法师是否跨零。bothPanels 要求找到同一对负向例子和同一对正向例子，各自在两份样本的全部四批方向相同。这个标记不表示统计显著。
- [额外复查](choice_extra.py)在 1、2、3、5–10 和 13 级各自重放两批新开场，T2 仍由完整六级得到。一级入书改动只在相同的通常准备位置上传播。`more.csv.gz` 和 `alternative.csv` 另列这个改变的付款与效果，不再加一条路线参与默认值。旧程序未证实所有法术的效果，不能把结果外推到完整能力表。

### 十三级的两项官模任务

[绑定队伍](choice_people.py)复用已验原卡的属性、体力、装备和技能，依据准备重建行动、救治、反制与费用。每项主试验包含 915211、915229、932231、932239、947531、947561 六批。每批轮换十三种本职全部 286 个不重复三人组合，待评人可以和队友同职业。按相同开场重放普通替补。前四批沿用此前的队友登记，不视为未见过的模组。每次选择的参评席在 `openings.csv.gz` 中记作 0，另三个数字是搭档顺序。抽出的三名队友采用项目既有公开开场分布。主表的分工权重只用于待评人物。

[税站](choice_station.py)沿用前次从山路到驻地的常规救援和返程条件。ordinary 按原有供给，ten 允许集结处多出一个不受打断的十分钟窗口。能用牧师原有的神圣干预时仍按原决策，另核真正能付费的治疗祷言与活力灵光。ruby 仅在事前配发价值至少 1,500 GP 的红宝石粉时尝试一次实心力场监牢，针对可见且假定能完整装入十尺立方体的迷诱魔。沿用隔离、专注与释放的空间计算。敌人被关住不算清场。卷轴和法术位必须与实际成功紧急传送相符。清场后若接触条件成立，仍须有同伴可取得传讯石并实际完成交付。carryRounds 是无敌人时的保守通行时间，不给下一段免费动作。

[巨像前段](choice_climb.py)和[交战](choice_battle.py)使用地图 4.3 的局部格图。条件为已经完成定位、知道自毁风险、在外面休整过、带齐两条绳和按本次行程预留的补给。按角色实际负重空间分配食水和共同物品。进场付款含法师护甲。按下层 L5 入口、不取可选宝物、L14 开阔部分交锋、在 L15 通过射界时两名斥候各向随机目标射击一次并撤走的条件运行。L26 按一名先锋先上、其他人仍在井下，实际查运动、水柱、羽落、坠落和结绳。L27 主条件为四人抵达既定交锋位置时决战。没有硬称原作规定了这一站位。侦察兵会优先在能威胁多人的位置布置机关。队伍按目击的危险位置尝试移开，战后可调查与拆除。倒地者仍须结算机关和死亡豁免。打倒首领会使随行斥候离开，不会使余下机关直接消失。

[转移与交付](choice_passage.py)从进场时的真实生命值和付款记录继续，保留取件前后时序。L28 采用此前地图的 85 尺落差，已知出口可提前安排。按一次失衡、实际守卫先攻、守卫守在本区、尝试传送后可转走井道、九个完整回合计。未按时撤出者照原作结算爆炸。另列是否走出、是否能直接传到椭圆门、八小时内抵达、带齐物品过门和全员过门。采用从区域内传送到当地也受 DC 15 体质豁免限制的解释。陆路按区域每段 2d4 小时、求生劣势失败翻倍，无新敌袭，有两日补给且允许途中停留。本次不能证明八小时是任务时限。生还未决仍可能因将来的救援而变化。

- `giant.csv.gz` 主条件为清场后四人仍能行动再继续。outside 在安全出口集合才尝试传送，walk 不传送，tenth 多给第十个完整回合，separate 不提前把第二块碎片交给第一名取件者，pooled 由负重宽裕者集中携行。进入大井时，常规组把原作 DC 12 检定计入移动，失败当回合不再推进。costly 另收动作，可能和撤离近战相冲突。hold 不主动避让危险格，noSnare 不布机关，finalOnly 只在最后交锋见到斥候，jetOnly 不另收坠落伤害，worn 从 75% 生命出发。
- [七环支出](choice_reserve.py)按 normal、own、all、release 分别测试照常、仅待评者预留、全体有此准备者预留、遇险允许改用。预留者必须有传送术。危急条件为自身半血或更低，或已见原队员倒地。观察的是作战中使用高环位的时机，进入引擎室前的每项代价仍然发生。`seventh.csv.gz` 只列四人都能继续的那一组逐笔去向。
- [战后接续](choice_continue.py)和[交叉重放](choice_recheck.py)的 now 是即时，wait 允许等已经稳定的同伴自行醒来，continue 允许减员继续。只重放已经打赢 L27 而进入 L28 仍有障碍的状态。每次必须先复现未接续的原结果。没有为此前已发生的死亡、在场人员、物资产生新骰子。确认死亡者不能继续使用能力。全员躺倒且无人能醒来、有人仍在死亡豁免、无法取得装备或没有携行空间时不赠送进度。`after.csv.gz` 的 wait 是有过等待的伤员人数，resumeFour 和 shortHanded 分别是能恢复为四人和减员前进的场次。没有由此获得免费长休或复活。
- `resume.csv.gz` 的 delivered 是拿到两件物品并实际通过椭圆门，returned 为四人都回来。每一条都是同一开场的单独重放。从同一题的不同策略中取到的交付、人员结局和余量不能交叉拼接。每人可能是已过门、已死亡或仍未确定过门。后者可能包含仍在行动、受困或尚可救起的人。程序到达观察上限的结果只计已确认成果。该表与 `station.csv.gz` 里的确认脱险不共用终点。
- `robust.csv` 检查是否能找到固定例子在六批全部与另一对方向相反。[另一组四批](choice_probe.py)各自重新轮换 286 组队友。`grouping.csv` 只改打法份额，对照从头登记的三分法和另一种二分法。`challenge.csv.gz` 与 `missile.csv.gz` 以相同原卡和固定的新开场检查具体选法。附加分支单独付费、验证，均不获得默认权重。
- 固定斜格五尺与交替五／十尺分别核对。复现同一规则内的重大距离、射程或范围冲突才整批隔离固定五尺。交替量距须通过独立检查才能接替，两者都出错则停下修复。不因职业先后不同择尺。

## 同一打法内比较

[实测说明](../../docs/work-notes/2026-12-26-matched.md) · [按份额切换](../../docs/weight-preview/road.html#sameKit)

[配法比较](matched_styles.py)复用 [Schedule](choice_balance.py)。输入的路线标识只覆盖这次的十三级卡。相同任务先用同一替补，按任务条件保留两批和合计。默认份额与替代份额都先结算整条路线，不把多出来的武器或背景对照计为第三条常规打法。

- [新开局](style_trials.py)使用 `362083` 和 `362103` 两批。每轮独立核对 286 个组合。取件前用[共同状态](assignment_entry.py)核对时钟、人物、生命值、位置、物资和使用记录。到达引擎室看 `engine`，后来成功传送看 `arrived`，最终交付看 `delivered`。历史程序按原输入复核，新增对照不能沿用要求两种分工传送结果相同的判断。
- [逐批表](style_report.py)里 `point` 是等份值，`archer` 和 `front` 是两条打法的值。`pairs` 按前一人减后一人。`matchedFlip` 为同打法下顺序会翻转。`unmatchedLow` 至 `unmatchedHigh` 则容许两人用不同打法。只在同打法差额异号时解两线相交的前排份额 `threshold`。`dropLow`、`dropHigh` 与 `dropSwitches` 删除一组三人搭档的两次出场后再算，用于查敏感性。`broadLow`、`broadHigh` 另查未确认结果，不能解释成样本波动。比率按原分数保存，转成百分点乘以 100。
- [重建长弓背景](same_origin.py)必须按新购点与实际取得时点构建。只重放长弓组，前排与替补按原序逐项验证。由[同背景对照](origin_results.py)替换这一份长弓结果，再算全部指标。保留原来的份额和观察单位。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.style_report
python -B -m strength.adventure.origin_results
python -B -m unittest test_adventure_styles_matched
```

重放输入按[同卡复核](companions.md#重放同卡能力和两条战士路线)准备。并发不超过可用物理核心数，最多十六个。确认原样本与提交的逐场证据一致后再检查同背景表。

```bash
w=$(mktemp -d /tmp/5r-trial-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.style_trials "$roles" "$w/matched" "$n"
python -B -m strength.adventure.style_report "$w/matched" "$w/roles"
python -B -m strength.adventure.same_origin "$roles" "$w/farmer" "$n"
python -B -m strength.adventure.origin_results "$w/farmer" "$w/paired"
```
