# 2E　缚魂对照与庭院选择

[结果和判断](../../docs/work-notes/2026-12-24-soul.md) · [离线切换](../../docs/weight-preview/soul.html) · [上一轮](legion.md)

## 复核项目中的证据

在有固定规则资料和此前记录的项目根目录运行。前三个命令重建输入，检查原生回放和汇总表。页面命令不带参数时核对已跟踪的页面。

```bash
python -B -m strength.adventure.soul_report
python -B -m strength.adventure.soul_scope
python -B -m strength.adventure.soul_days
python -B -m strength.adventure.soul_reopen
python -B -m strength.soul_choices
python -B -m unittest discover -s tests -p 'test_adventure_soul.py' -v
```

## 从原开局重建

可重建文件留在同步目录外。下面用八个物理核举例。同一版本中断后保留逐场文件，重跑相同命令。报告指定的目标目录要新建。重建时记录、来源和表格都要核对。压缩格式跨版本时，可在解压后逐条比较。

```bash
work=$(mktemp -d /tmp/5r-soul-XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
play="$work/native"
python -B -m strength.adventure.soul_snapshot "$play" 8
python -B -m strength.adventure.soul_journey "$play" 8
python -B -m strength.adventure.soul_site "$play" 8
python -B -m strength.adventure.soul_ferry "$play" 8
python -B -m strength.adventure.soul_finish "$play" 8
python -B -m strength.adventure.soul_finish "$play" 8 support
python -B -m strength.adventure.soul_report "$play" "$work/calls"
python -B -m strength.adventure.soul_court "$play" 8
python -B -m strength.adventure.soul_troll "$play" 8
python -B -m strength.adventure.soul_scope "$play" "$work/court"
python -B -m strength.adventure.soul_gates "$play" 8
python -B -m strength.adventure.soul_reserve "$play" 8
python -B -m strength.adventure.soul_reserve "$play" 8 last
python -B -m strength.adventure.soul_days "$play" "$work/days" "$work/court"
python -B -m strength.adventure.soul_watch "$play" 8
python -B -m strength.adventure.soul_watch "$play" 8 strict
python -B -m strength.adventure.soul_reopen "$play" "$work/watch" "$work/days"
```

## 哪一部分可以用来回答什么

### 原先的四次求援

[清单和来源指纹](../../docs/work-notes/soul-20261224/evidence.json)包含 152 条原生回放。[原现场](soul_snapshot.py)按上一轮 `vigil` 中已经联系上 Syranna、允许醒来后救人的条件选取四组。对照的人员和费用在接通时冻结，后续生命和法术位另存。核对施法材料包、法术书、实际取得的施法权限、角色状态、门口权限、钥印实际持有人和已经观察到的环境。护送、查找说明与在场缚魂是分别接续的条件，不能把几个独立分支相加。

- [运送与查找](soul_journey.py)共 16 条。用先前登记的 32 区位置、30 尺的实验室通道、10 尺的门边段。先当面询问。法师暂放学者套组时 12 秒、两手举起一次主动作、每轮 5 尺。行动发生在回合内，最后一次走到门口后再选择能否通过。法师从联络石往返、搜索房间、查看书桌、取走还生仪式说明另有实际记录。书桌给的区域情报与取得书面说明分别核对。没有把藏在同一房间的魔法书、所有法术卷轴和其他房间情报一并发给玩家。
- [负重测算](soul_convoy.py)用已冻结的体重和[通用行装](burden.md)。以百分之一磅计算，牧师装备按背包、护甲、武器、衣物、钱币和原程序发给本人的额外材料包计。没拿在手上的装备也可能仍在场。法师本人另带法术书。钥印按 1 磅占位，另查半磅、2 磅、4 磅。卸下中甲付一分钟，另算放置行李、解装备、往返、交接和空手。备选路线的秒数是依次做事的保守预算。原队拖举的实际时刻看[执行回执](../../docs/work-notes/soul-20261224/receipts.csv)。所有留存物停止随持有人移动。
- [另测事前备料](../../docs/work-notes/soul-20261224/transport.csv)时，假设有 10 金币熏香、能安全完成一次 70 分钟的仪式施法、无现有魔宠阻碍、可给山羊固定负载，并允许它作为持钥生物使用黑门。负载包含毯子、绳子、衣物和钥印。游荡者的巧手熟练和敏捷足以打两个 DC 10 的结，仍付动作。使用已取得的仪式书权限，不借用链契快捷施法。此项与普通替补的搬运都是按状态核算的行动预算，不是四场都临时生成了魔宠或持有熏香。未把两名持钥人的分别传送视作同一次合抬。
- [门房接应](soul_ferry.py)共 16 条。在确能举起并传走遗体的对照下，另设门房可完成缚魂、本人接受、仍可在门房和地城间通行。原作没给外援的施法时长。回执只记录队伍的操作，不能直接当成完整耗时。单钥印比较先走和预备移动。后者检查牧师本人可见的开门事件、反应机会、开门者当时还在原侧和五尺穿越费用。双钥印要先约定、取到巨魔的钥印、接应者亲自到场并维持通道。抵达 33 区时按新的事件记录一次可选掷表。以前一批征兆后还需一轮接近为对照，核实门是否已关闭。未模拟被留在 33 区以后怎样打完这一场，也未预设门房传送圈会把人直接送到石台。
- [在场缚魂](soul_site.py)共 20 条。额外假定反抗军在原地提供帮助。回到可行动状态时用 1 点生命，保留原消耗，重置死亡豁免，保留阵亡、倒地和需要起身的事实。仅有一场魔契师稳定昏迷。分别保留未等、花位治疗、实际等自然恢复、两种短休分配。短休要求当下有人能看守、无正在交战的敌人、法师拿着法术书，且仅在留守兵营的条件下检验。在原有一次奥术回想结算中改变恢复顺序，不额外发放法术位。补员、时间、生命骰和两种警戒分别保留。

### 解除缚魂

[仪式](soul_ritual.py)与[中途换人](soul_compare.py)各自保留解析结果。固定在取得说明、已缚魂且可以行动的条件。替补取得同一席位所需的地点和队伍已经知道的事实，原职业的法术、熟练、装备和特殊恢复不转给替补。若更换牧师席，受救者也换成无职业的普通人。门前的实际交付和进入本现场的把握不纳入此处净增。

每个角色的普通三环位逐个核销。先选当下把握较高的合格施法者，同等时用较低环位。已有法术支援才计神导术。协助者必须有奥秘熟练、在现场、与主持人不同且能在最后时刻出手。主持仪式时不同时施放其他法术。每个检定用准确分数计算优势、加值和神导术的 d4，另用失败面的分布交叉检查。当前场地按同伴能在石台旁协助处理，不允许协助、不能由本人主持和高环替代另试，不把对照平均。

[整段接续](soul_finish.py)共 96 条。原队把每一种可能的首次成功时点和各次失败后就停的结果分别送入同一个执行程序。人物不会预知代表骰面。原生会话以成功和失败的代表面结算具体后续，再按[实际概率](soul_outcomes.py)回填。此处可合并是因为仪式条文只看是否成功，失败幅度不改变结果。每次占用二十分钟、消耗一枚三环位。成功者才清空目标全部生命骰。核对现场行动、治疗、口供、必要的继续查书、两道黑门的检定和后队收据。这里只展开仪式，后续骰序按原开局固定。一次倒地和同一时刻的门口伤亡记录只统计一次。[累计反向记录](../../docs/work-notes/soul-20261224/history.csv)沿用前一轮 2A 的记录，新增条件不与历史分母混算。

### 回到更早的庭院

[庭院证据](../../docs/work-notes/sightline-20261224/evidence.json)保留 640 条落点和量距对照、626 条重新接敌及目标选择对照。新落点只在法师能看见两名以上目标、队友安全且还有合用的法术位时提供。以[庭院的旧站位](court.md)为局部投影，另检验 (25, 0, 0)、(50, 10, 0)。使用已知射界，没把这两个坐标当成出版地图精确的空格。原有的三层石碑保留高度，新的火球术距离检查采用[通用量距](grid_geometry.mjs)三轴算法，再按每层位移独立复核。原有其他战斗和移动依前版按有费用的连接段处理。

[选择目标](soul_troll.py)只记角色亲眼看到巨魔的伤口愈合。若随后看见它已经重伤，在考虑新增落点之前可优先用火。暂时清场后在急救中重新遭袭，继续继承敌我双方状态。未发生此事的原对照可原样复用。两种量距都以整个样本为单位复核，没有按任务结果逐场换尺。

[完整交付核验](../../docs/work-notes/passage-20261224/evidence.json)先把四种策略中抵达黑门前的队伍分别实际接回任务。原版没有列到的塞尔巡逻队也按同一套骰面取编制。之后针对两名或更多可见敌人的新落点，测两种保留最后一个三环或四环位的做法。只对实际出现这项选择的回放重跑，逐项核对决定前的行动。既有落点的施法、五环位和其他职业的打法不随此项调整。余下地点的敌人只用已接入的动作，部分敌人缺少完整施法和追击。表中没有通行收据的开局仍然待核，未当作确定失败。

[联络期间的重新接战](../../docs/work-notes/stone-watch-20261224/evidence.json)在上述两种留位条件下分别用全部 128 个开局和两种量距重放。观察者必须可以看见实际到场的敌人。一旦到达下一次动作机会，重新看同伴是否倒地、治疗能否及时发生、还能否继续交战。法师正在付费的联系不会替同伴花掉回合。没有实际看见新威胁的开局要逐项核对原停点与消耗，不能只核对人数。报告的 `hold` 和 `always` 分别对应只面对两人时保留和面对三人时也保留。

### 故障与重建

初次核对发现，救援后的生命与法术位被读进求援时的一份人物摘要。已在接通时冻结原摘要，另外保存后续状态，重新生成受影响的运行。带两段战斗的个别记录超过 64 KiB，按未完成处理，使用独立进程调整本组输出上限后补齐。没有改通用执行器的默认值。留位组核验清单曾指向父版本，已由空目录重建确认子版本。发现在两人目标处保留法术位之后，后面仍可能出现三人目标，包括九级第 310002 场。两种阈值按各自有机会改变行动的完整范围重放，不只补第一次选择时就能看到的差异。

本轮 152 条求援与仪式记录、1,266 条庭院观察、850 条门口及留位接续、512 条联络石接应，共 2,780 条原生记录。它们共享 128 个初始开局。原始运行包仅在本机外部缓存保留，精简的逐场证据、规则指针和清单随项目保存。
