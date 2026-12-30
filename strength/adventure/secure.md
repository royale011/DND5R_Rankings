# 冒险日里如何确认一个人已经脱险

[本轮决策与读数](../../docs/work-notes/2026-12-19-secure.md) · [评审约定](../../.codex/skills/official-dnd-ranking-review/references/module-reviews.md#什么时候算确认脱险) · [来源](secure_sources.json) · [结果校验](../../docs/work-notes/secure-20261219/audit.json)

## 复算顺序

先按[上一轮的输入步骤](relay_trials.md#复算)准备 `w`、`workers`、八个输入目录 `run` 和 `health`。同一个 shell 下继续运行。开场卡和中间结果全程放在同步区外，传入的并行数不超过物理核心数和 16。下面的同名目录必须预先不存在，已签收的测量可复用。

```bash
set -eu
export DND5R_SOURCE_ONLY_ROSTER=1
x=$(mktemp -d /tmp/5r-secure.XXXXXXXX)
args=( "${run[@]}" "$w/health" )
for row in "check probe probeNext" "aid aid aidNext" "all legacy allNext"
do
  read -r arm before after <<< "$row"
  python -B -m strength.adventure.secure_trials "$arm" "${args[@]}" "$x/$before" "$workers"
  python -B -m strength.adventure.secure_extend "$arm" "${args[@]}" "$x/$before" "$x/$after" "$workers"
done
python -B -m strength.adventure.secure_current "${args[@]}" "$x/more" "$workers"
python -B -m strength.adventure.secure_cases initial "${args[@]}" "$x/journeys" "$workers"
python -B -m strength.adventure.secure_cases "${args[@]}" "$x/travel" "$workers"
python -B -m strength.adventure.secure_focus "${args[@]}" "$x/balanced" "$workers"
python -B -m strength.adventure.secure_hold "${args[@]}" "$x/replication" "$workers"
python -B -m strength.adventure.secure_report "${args[@]}" "$x" "$x/output"
diff -qr "$x/output" docs/work-notes/secure-20261219
python -B -c 'from strength.adventure.secure_history import verify_files; verify_files()'
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_secure test_roles test_relay test_watch test_fort test_adventure_grid
python -B tools/build_review_skill_bundles.py --check
```

[常规入口](secure_current.py)的 `enact` 使用真实开场卡和实际队员，逐个重放一项身份。批量时先保留上一版的停表对照，再重放所有可能受影响的开场。[汇总入口](secure_report.py)对来源、代码依赖、批次、座次、三人搭档、主量距、逐场记录和重放结果做核对。历史试验继续使用它们原有的入口。新增诊断表不直接写入排名数据。

## 怎么读脱险记录

- [人员状态](secure_people.py)为同一时点的三种互斥结果。确认脱险的活人可以仍在昏迷，但不能还在做死亡豁免、仍有待结算的伤害或处在尚有威胁的现场。活着而不知去向的人仍然未决。被俘或进入另一处险境不能当作确认脱险。复活和再次遇险会更新下一时点，之前的历史仍可复核。
- [角色与替补配对](secure_pairs.py)按四个原始席位分开。本人是一个席位，队友取另外三个，全队取四个，全员脱险按四人均确认才成立。比如同一批有 572 个开场，全队确认率按 2,288 人次计算，全员脱险率按 572 场计算。两者不能相加。
- `routes.csv.gz` 提供两批合计。`first` 表示山路战后、急救结算完，`final` 表示本次行动最后能确认的状态。两字母列的第一位是本队，第二位是替补队。S 是确认脱险，D 是确认死亡，U 是未决。例如 SU 是本队确认脱险、对照未决的人次。SD 与 DS 才涉及脱险和确认死亡之间的直接转换。示例中问号也表示未决。旧题原始字母按各自的图例解释。
- `NetPP` 按已确认脱险人数之差除以原始人次分母，单位为百分点。下界再扣掉替补队未决的人数，上界再加本队未决的人数。结果只表示后续仍可能改变多少，抽样误差需另行核对。未决者既不从分母删除，也不作为死亡。
- `stopped` 是没有出发去税站的队伍，`held` 是已经有人出发时的留守席位，`went` 是真正到站的人。三列之和还原整队。留在山路的安全状态依据山路已清场，不能靠留守这个标签直接获得。`sharedSafeNet` 只看双方都去了税站的相同席位，`sharedStopNet` 看两边都没去的席位，`onlyOneWentNet` 是只有一边去了的差。三者必须还原 `finalNet`。
- `seats.csv.gz` 的每行按批号内 0–285 号开场排列。将十六进制 `data` 逐字节还原，字段顺序见 `audit.json`。四人状态用低四位表示，座次取自 `openings.csv`。巡逻队用 Yaris、Tilda、Ezkaar 三位，原驻军按庭院三人、室内四人和指挥官排列。每人只占一个位置。原有 `offsite` 停表标签也可能表示战场上没有能行动的队员，不能据此推断所有人撤出。

## 哪些改动实际参与了计算

[常规组](secure_day.py)启用命流武者疾风连击替换一击治疗的方式，沿用已验证的 `flurry` 条件。没有足够的功力、附赠动作、触及或适用目标，就按其他实际选项继续。战后仍可以付主动作治疗。保留[原本的多种打法](roles.md#民团救援)供比较。命流武者另测卷轴时，各同伴均按本职和实际法表确认资格。

[继续战斗](secure_station.py)从原版本因指挥官死亡而停止的回合末继续。保留本轮已经发生的行动、先攻、后续增援、受伤与余量，不让队员提前得知内室结局。没有假定指挥官自动复活，也没有给未验收的救援补结盟。该次目的是核对结盟失败后的人员状态。第一遍检查全部记录，第二遍只重放可能进入这段续战的开场。早先的 `earlier` 和 `continuation` 按同一份卡比较是否继续。`final` 另包含十一项身份的新动作。

[新增子职动作](secure_features.py)只按完整身份和相应职业等级开放。[覆盖表](../../docs/work-notes/secure-20261219/coverage.csv)比较源卡的原始概率，`clauses.csv` 固定每张卡，比较启用与关闭后的差。`use.csv` 区分山路和税站的实际事件。有事件不代表事件独自改变了最后结果。调查员目前只在移动后不能稳定瞄准、尚有附赠动作且能观察目标时尝试战术洞悉。四象武者先用元素同调，常规组允许停在十五尺。永亡宗每次握生死单付功力。[另测的策略](secure_focus.py)还包含主动接近、保留三点或六点功力的条件。没有为进入下一场而额外补满资源。

[旧题对照](secure_history.py)核对 1B、1E、2A、2D、4A、4D。菌洞须核实火蛇是否继续追击及实际脱险或回程。山门和海湾分别查到达安全侧和出洞记录。街道需到南侧安全区且有关战斗结束，冰冠看该房间的威胁实际解除，工坊看真实到达安全位置。只有退路可用的证明不能代替亲自撤出。表中保留原有等级、队伍、坐标和窗口，不把旧样本并入本次同级轮换。

## 何时考虑撤离

[紧急传送](secure_portal.py)对照使用第二组开场的十三本职、命流武者与普通替补。它是从山路接到税站的单独试验，不能当作全名册已经采取过的行动。通常走过山路才进入站内撤离对照。没有到站的人也留在分母里。一个开场的多条走法不重复计作多个遭遇。

- `stay` 和 `keepStay` 都不在站内传送，后者将准备传送术者的七环位保留到有紧急需要时。保留从山路第一场战斗就开始，不能事后把早先的七环施法退回来。`stationary` 只看当时站位，`step` 可以先在能看见的范围内找集合点再按原地图逐格走。路上仍可能遭到借机攻击，位置、行动和付款均须重验。
- `read` 只使用委托方提供的返程卷轴，`both` 允许使用本人已准备的传送术或手上已确认可读的卷轴。`keep` 和 `keepBoth` 另预留最高环位。已明确约定要带走原有同行者。未取得明确同意的版本另见 `decline` 和 `known`。对照只核对实际到场、在同一撤离约定中的队员。不能把山路留守人员、尸体、民兵或未确认位置的人塞进乘客名单。
- 传送目的地须为同位面且已知。与目的地有关联的物件、对当地很熟悉、只见过一次分别适用不同的传送结果表。后两种见 `familiar` 和 `once`。落偏、抵达相似地点、传送失误和反制不能混同。失误的每一轮伤害分别结算。到达另一个地方时不能自动保证当地安全。准确回到指定区域后还要按原先攻完成死亡豁免和急救。
- 判定卷轴保留言语成分时，敌人仍须看见施法、在反制距离内并有反应和资源。`quiet`、`quietFirst`、`keepQuiet` 等采用免成分读法。施法被打断不消耗卷轴。`retry` 验证若现场仍允许，重新支付动作再试一次。施法前先看能否支付本轮实际来源，只有真正施放才扣对应资源。
- 触发条件分别测试有一人倒下（`first`）、至少两人倒下（`both`）、倒下一人且合计至少三人处于半血或更低，或已经倒下两人（`hurt`）、至少一人倒下且场上只剩一名有正生命值的原队员（`last`）。倒下按失去生命值的可见表现，包含已经死亡的现场队员。实际施法仍不能把尸体当作愿意同行的生物。
- [新开场](secure_hold.py)的 `medical` 在两人倒下时尝试撤离。一人倒下时，还需要至少一名有正生命值的在场队员已降到半血或更低，并且按当前距离、位置、可见情况、准备与资源，没有找到可以接应这名伤者的现场治疗手段。查看能力和已有储备只用于决策，不代替治疗是否真正发生的结算。`keepMedical` 保留七环位，`quietMedical` 另测卷轴免成分。
- `travel.csv.gz` 按队列出实际次数和同场替补净增。859211、859223 两批用于探索条件，915211、915229 两批用于复核。`overlap.csv` 逐人比较同一开场的两种做法。`beforeOnly` 和 `afterOnly` 表示只有其中一种完成结盟，`gainedWhenNeither` 是两种做法都未结盟时新增的脱险人次，`traded` 只数失去一次结盟且当场脱险人数增加的开场。没有把所有分差硬解释成同一场里的等价交换。

校验入口调用项目已有的量距核对程序。固定五尺为主。同一量法中出现可复现的严重矛盾时，隔离该量法的整批数据，以通过独立校验的交替五／十尺继续。若后者也失败则先查共用实现。早期单一地图或连续坐标的记录保留原标签。
