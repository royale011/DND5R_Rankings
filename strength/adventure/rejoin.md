# 2E　急救、黑门协作与出发前的准备

[读结果](../../docs/work-notes/2026-12-24-rejoin.md) · [交互对照](../../docs/weight-preview/rejoin.html) · [证据清单](../../docs/work-notes/rejoin-20261224/evidence.json) · [上轮](soul.md)

## 核验和复算

下列命令在有固定规则资料的项目根目录运行。前三条读取已提交的逐场证据和页面，检查总表、个人选择与负例。最后一条检查四套评审入口和展开版。

```bash
python -B -m strength.adventure.rejoin_report
python -B -m strength.rejoin_choices
python -B -m unittest discover -s tests -p 'test_adventure_rejoin.py' -v
python -B tools/build_review_skill_bundles.py --check
```

需要从开局重放时，先新建同步目录外的工作目录。例子使用八个物理核。同一版本中断后，可使用上次的工作目录。每场都检查请求、程序与执行脚本的指纹。结果目录要新建。

```bash
work=$(mktemp -d /tmp/5r-rejoin-XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
play="$work/native"
for run in rejoin rejoin_pause rejoin_coach rejoin_first rejoin_repeat rejoin_boost rejoin_field rejoin_reserve
do
  python -B -m strength.adventure."$run" "$play" 8 || break
done
python -B -m strength.adventure.rejoin_gala "$play/street"
python -B -m strength.adventure.rejoin_report "$play" "$work/report"
python -B -m strength.adventure.rejoin_report "$work/report"
python -B -m strength.rejoin_choices "$work/check.html"
cmp docs/weight-preview/rejoin.html "$work/check.html"
```

## 从同一个开局开始

从[上次三人时也保留法术位的联络组](../../docs/work-notes/stone-watch-20261224/evidence.json)取人、场景和既有的 128 个开局。每批九级、十级各 32 个，按两把尺重放。沿用[原题](doomvault_approach.md)两门合计 90%、交付给后队 10%。本轮只报确认到哪一步，不用未决开局补一个总分。后队两人要得到权限、带着可用钥印、走同一条新开的连接，确实抵达对侧。节点失效和依然可以传送能够同时成立。

| 运行组 | 原生记录 | 重点 |
| --- | ---: | --- |
| [joining](rejoin.py) | 278 | 全部 256 个量距与开局组合。白门另两种走法共 8 条，6 场实验室不转交的对照共 12 条，第 12 场省略一次警戒遭遇的具名对照 2 条 |
| [breathing](rejoin_pause.py) | 36 | 六处实验室停点，两套量距，法师施法、等待时休息、两者并用 |
| [coach](rejoin_coach.py) | 24 | 同一批实验室，缺施法支援才考虑协助，另查法师能否自己补位 |
| [cooperate](rejoin_first.py) | 256 | 从 128 个开局重放。先试一次在场协助，再考虑解除魔法 |
| [again](rejoin_repeat.py) | 10 | 已经得到协助，仍有第二次尝试的五场。没有第二次尝试的保留原结果 |
| [boost](rejoin_boost.py) | 1,024 | 二环和四环各有两套受益人，分别重放整批 |
| [field](rejoin_field.py) | 24 | 收弓、留守人员、施救、返程预警。三处能在门前说明方法的现场另试魔契师协助，另列，不并入援助术的主对照 |
| [reserve](rejoin_reserve.py) | 360 | 每四个编号取一个，另列四个诊断开局。五种准备、两套量距 |

合计 2,012 条会话。方案共享开局，不能用会话数代替独立样本量。[统计](rejoin_stats.py)中 `before` 为上轮停点，`continue` 为接续，`first` 和 `again` 依次对应先协助一次、重试重新协助。`rank2-rogue` 表示给法师、牧师和魔契师施放二环援助术，后缀是**没有**受益的席位。`-raw` 保留补查手部、缺席者和返程之前的结果。只有符合同一触发条件的现场可以接入新处理，不能按是否成功挑选。[介入明细](../../docs/work-notes/rejoin-20261224/decisions.csv)里的 `field-help` 保持独立。所有列名、条件、来源和逐场记录均由[生成与反查程序](rejoin_report.py)核验。

## 人物能看到什么

- 以本地 `adventure/adventure-tftyp-dit.json` 的章节 1 为准。5.4.4 是黑门，5.6 和 5.7 是休息、警戒与随机遭遇。9.5 是实验室，9.6 是庭院。这里的小数点依次表示进入 `entries` 的下标。石台、Kelson 分别在 9.5.1.5 和 9.5.1.7。完整指针与内容指纹在证据清单内。旧开局和执行包不改写。
- [伤员](rejoin_world.js.inc)需要在同一位置、能够看到、可以行动且有空手。用一个动作急救并判断状况，只对还在做死亡豁免的人掷 DC 10 感知（医药）。已稳定和已死亡者不会因检定改变。倒地者自己的豁免、起身、物品掉落、施法位与敌方行动继续走原时钟。自然苏醒只给 1 点生命。Kelson 在法伊亚离开、抽魂停止后才开始计时。早已倒地的队员用原有的稳定时刻。全队都不能行动时不把稳定当成脱险。
- [白门](rejoin_door.js.inc)保留各人的实际行动机会。取回钥印后还要开门，第二次物件交互占用动作。先压制巨魔与先退过门分别走到可确认的后果。法师倒地或者没有钥印，都不能让队伍直接通过。
- 在安全条件下[看守同伴](rejoin_care.js.inc)，第一次看见伤者醒来才更新信息。实际等待不自动恢复法术位。实验室内额外的一小时短休要求有清醒同伴能守、没有眼前敌人、已停止抽魂，且在原作的下一次警戒之前做得完。消耗生命骰和奥术回想沿用实际执行器，并另加题卡警戒。出现新威胁、视线中断或条件不同要另核。
- 原书只建议在警戒升高时考虑随机遭遇。常规对照到首次新警戒即保留现场，另用独立的 `alert-1` 记录候选遭遇种类，不把抽到的组合当成胜负。查书中断保留已花时间，不获得未读完的情报。另查九级第 12 场若这里没有接敌，返程仍以一级警戒核对巡逻。专门对照的编号只选取回放，不会交给玩家策略做决定。
- [协助](rejoin_coach.py)限定于已付费说明、确实掌握两条黑门知识、奥秘熟练、同在门边、没有眼前敌人。协助者只能核对步骤，不能代替持钥人触碰力场。已知同伴有帮助的前提下，再花一个动作。重复协助重新付费，优势不叠加。持钥人承担检定与反噬。魔契师无法出手时，不会默认仍有优势。严格限制只有解除魔法可以提供优势的对照见 `continue`。
- [受救者亲自主持](rejoin_ritual.py)沿用此前四份求援，给原队和换下每一席的队伍各自安排人手。用实际恢复状态和治疗成本，穷举可同时占据的位置和角色，分开主持、摆放、协助检定及神导术。条件不够的现场仍在分母中。另有一项持续操作的条件是为了看双手和时机是否重要，原作没有要求增加这项工作。
- [预先施放援助术](rejoin_boost.js.inc)从门房的队伍集合开始。按 2024 版第 239 页核对实际准备、材料包、可用手、法术位和动作。只接受一次施法，实际生命与上限同时增加 5 或 15 点。所有记录止于持续时间内。另测[降环](rejoin_reserve.py)时保留原有救倒地同伴的优先次序，只增加面对可见威胁、伤者还在行动、二环位空了、一环位至少还有两个的分支。四个诊断编号只用于抽取输入，没有用于选择治疗对象。
- [博物馆](rejoin_gala.py)直接读取 1C 既有 2,016 条人员接触的记录。人员、甲和动作完成时刻按原状态，另从重新构建的一级队伍核对职业、魅力和熟练。原作 6.4.4 对守卫有效，6.4.8 给出可藏匿的位置。条件成功率不回填交付。六秒按本题一次动作换算，恰在闭馆结束保留边界。
- [逐项核验](rejoin_check.py)包括原有 89 场的支出与结果、其余 39 场介入前的地点、伤亡、钥印及敌我行动，法术位、最大生命、单次协助、独立的门别和尝试次数骰序、实际过门和汇合。输出两种量距，沿用[同一批次的回退条件](grid_policy.py)。以同一规则下的计算冲突判定，原案例缺少巡逻、施法或视线资料时单列缺口。不会按成绩挑尺。

### 范围

这是任务条件和策略的试算。没有重新发布排名。敌人的法术、未建模的追击、主动改换备法、跨区救援、其他队伍与完整行动顺序仍有缺口。没有给遇到新敌人、没人能行动或脱离视线的人补上假想结局。本场的外援对照也不能代替其他冒险日的原作条件。
