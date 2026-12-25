# 3A 的两处路口与两趟搜索

[本次结论](../../docs/work-notes/2026-12-23-steading.md) · [选择路线](../../docs/weight-preview/steading.html) · [上一次的分组先攻](town-departure.md) · [保管与交接](steading_guide.md) · [输入与代码校验值](../../docs/work-notes/steading-20261223/evidence.json)

[西侧的后续重放](../../docs/work-notes/2026-12-25-pantry.md)沿原文第二座楼梯从 18A 抵达地牢。查看[程序](pantry_trial.py)和[交付核验](pantry_report.py)。

## 从哪里继续

保留[上一版](formation_march.py)的十一级队伍、两队敌人、站位、先攻、拦截线、营地接应者和唯一地图。旧程序封存。各次重放都从准备阶段开始，沿用同一个角色实例到观察结束。小队与敌人各自作决定。裁判另存真实位置、身体遮挡、掷骰和物品保管情况。

[来源目录](road_sources.py)固定了 40 段规则与官模资料，人物卡和原来的 D33 限制另由父版本核验。两处路口与出征日程是项目的情境。原作中赞助人的好地图只保证标明据点位置。本次的简短问路、共同语言、户外遮蔽物、接应方案和侦察日程要随本题一起说明。

1. [向导和简报](road_camp.mjs)在第 3,624 秒核对位置、语言、说话能力和是否愿意帮忙。选择询问时，用已经留在简报前的六秒问一句并指路。按照本组条件，四人会通用语，营地向导能用通用语答复。语言不通另测。这次向导只说当地地形。任何初始情报都没有写出哪队敌人走哪条路。每个被派往另一处的人都要实际听到或从地图看到路口。位置与实力不合适时不自动改派。
2. [两次出征](road_trials.py)沿用第 3,630 秒开始的实际时钟。第 4,530 秒是调岗组的决策点。第 10,230 秒是另约的调查与接应节点，有充分前线消息时法师可能先出发。第 14,430 秒是项目观察截止。**能够拦截、真正阻止通过、已经找到线索和交回线索分开记录。**
3. [目击与地形](road_ground.mjs)只在移动结束时，按之前已倒下的遗体确定脚下支撑。用同一身体轮廓计算观察者、目标与中间阻挡。原有移动支出不变。模型里倒下的巨人体高一尺，遮挡宽六尺。仍用原来的地面坐标判定路线、占位和移动。这是解决当地轮廓互相穿透的有限修正。若题目还需判定跨高度的触及、坠落或攀爬，要另做对应检查。[提前停步](road_rim.py)按可见障碍与当前移动余额测算，禁止读取尚未发现的占位。
4. [分队会合](road_meet.mjs)只用双方共同走过或已获得的路线。第二路的接替者按约定时间返回营地，再去正路。不能让全图最短路带人穿过未侦察的狼院。[询问牧师](road_signal.mjs)在两人的实际回合中进行。牧师转达亲眼看见队友倒下的地点。接替者走到五尺内并用动作检查。旧遮挡下能否直接确认死者是一个接手机制的条件对照。它不证明新路线会发生相同的死亡。
5. [检查没有发现时](road_limits.py)，门没推开可以按当时危险和剩余时间再试。在安全遮蔽物后知道自己没藏好，允许花动作继续尝试，第一次藏好就前进。搜查暗门、检查地面和研究木桶各人各做一次。没有发现暗门或容器，这次搜索便沿原路返回。未察觉翻板时，使用法师之手的人照样可以站在门内先看室内陈设，不能据此获得翻板位置。另走铁楔路线的人要有实际的翻板线索。
6. [两人合作](road_pair.mjs)由游荡者先出发。必须实际抵达、找到墙上的门、亲自查过翻板和木桶，再退回营地当面说明。后来的施法者须自行通过守卫、看清室内情况、处理物品。已打开的门保持打开，调查幻象的成功只属于本人。游荡者传完话再花五尺移动让出营地到达处。未离开接应位置的旧对照中，接收者没有读到地图，不能凭已持图记分。这里还没有重放临时改换交付地点。
7. [时钟](road_time.mjs)在队伍有人位于某层时累计该层的实际暴露时长，同层多人不多算，后续再入仍承接该层前次时间。按每满一小时检查一次。保留从全局整点起算的对照。游荡者在战后两手都占用时，需要在自己的回合中实际收起刺剑再去开门。
8. [专注对照](road_focus.py)允许魔契师在实地查看木桶前以神导术替换脆弱诅咒。原来已付的法术位不退。[同骰复核](road_matched.py)只在这次准备确实多占一回合时，保留原本首次调查会用到的 d20。检定仍在下一回合。占用原有的骰序位置，以免移动神导术的 d4 和其他事件。两种取骰方式另列。完成核验后才比较同一个调查动作，角色不能预见骰面。
9. [接触对照](road_probe.py)要求队友已传达看到的异常，施法者在眼前看到破桶但没有独立看穿。核实距离、视线、效果路径、手、成分与实际施法。尝试拨动破损处时，假定能观察到魔法手穿过影像。法师之手下一个回合才能开盖，还需再花动作取图。这个额外裁定不允许直接透视物品，未作为主评前提。

## 各阶段的记录

[逐场](../../docs/work-notes/steading-20261223/cases.csv)和[分组](../../docs/work-notes/steading-20261223/routes.csv)保留每种条件的分母。`read` 表示接应者读到原图，`returned` 表示该搜索者已经空手回营，`undelivered` 表示实际拿到但仍没送到。`unresolved` 为存在执行缺口，`unassigned` 为该版没有完成有效的后续分工或其他未交付状态。未决不能填零。单条已验证路线空手而返也不能据此断言整个冒险日必败。

| 阶段 | 用途 |
| --- | --- |
| `roads` | 64 条问路、地图、未问、语言和当地知识的前段核对，沿用历史搜索结果 |
| `clinic`、`surface`、`rim` | 目击后尝试换角度、修正遮挡、按移动余额停步 |
| `relief`、`search` | 只到会合点、实际取得证词后接手。旧无限次调查只作诊断 |
| `limited` | 修正几何后，48 次法师独自搜索。另三次沿用旧几何查魔契师接手 |
| `scout`、`team`、`clear`、`touch` | 三次特定伤亡下的铁楔、双人接手、实际让路、额外接触 |
| `detail` | 两人分工的旧整点检查，保留巡逻和未腾手的缺口 |
| `field`、`magus` | 两趟实走。游荡者先探，分别由魔契师、法师取图 |
| `focus`、`matched` | 允许改变专注。按当时回合取骰、固定首次调查骰 |
| `probe` | 另准接触验证，保留原专注选择 |

## 复算

在工作树根目录运行。公开证据支持直接核对，不依赖私人文件。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export DND5R_SOURCE_ONLY_ROSTER=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python -B -m strength.adventure.road_report
python -B -m unittest -v test_road_report
node tests/adventure-steading-route.test.mjs
python -B -m strength.steading_choices
```

需要实际再跑时，在同步目录外创建工作目录。按机器物理核心和内存可上调 `n`，每个工作进程使用不同的物理核心。每组已经写好的相同记录会先验明输入与程序，再继续缺少的场次。

```bash
w=$(mktemp -d /tmp/5r-road-XXXXXXXX)
export TMPDIR="$w"
r="$w/native"
n=1
for stage in trials clinic surface relief search limits rim scout team clear detail focus matched; do
  python -B -m "strength.adventure.road_$stage" "$r" "$n"
done
for who in field magus; do
  python -B -m strength.adventure.road_outing "$r" "$n" "$who"
done
for mode in touch probe; do
  python -B -m strength.adventure.road_probe "$r" "$n" "$mode"
done
python -B -m strength.adventure.road_report "$r" "$w/report"
python -B -m strength.adventure.replay_csv docs/work-notes/steading-20261223 "$w/report"
```

NERO-FLOW 同步目录外的 `20261223-steading` 缓存有 `road.tar.zst` 和 `SHA256SUMS`。在缓存目录校验后解压到空的 `$w`，可以从末两条报告命令继续。记录由[当前程序](road_report.py)按来源、程序地址、场景条件、真实骰面、逐次支付和交接复核。原始大批临时文件不需要进公开仓库。
