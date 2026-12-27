# 冒险日新版执行基础

这里保存 P1／P2 改造的可运行代码。现行榜单、权重和旧执行包保持原版；本目录尚不能代替全部冒险日、岗位和受控题的正式复算。[工作记录](../../docs/work-notes/2026-12-09-adventure-policy-completeness.md)说明进度，[逐题复核](../../docs/work-notes/2026-12-09-adventure-task-review.md)列出仍需迁移的实际目标。

### 从一个问题开始复查

[本职记录能否复用](../../docs/work-notes/2026-12-27-parent.md)包含新子职计算预算和三个局部试验。`python -B -m strength.adventure.parent_review` 核验两批同伴与直接重算的对应关系。

[单个子职要算多久](../../docs/work-notes/2026-12-27-light.md)提供[本地试算页](../../docs/work-notes/light-20261227/estimate.html)。[轻量程序](light_review.py)分别验证少记快照后的事件序列和完整程序的逐事件记录，[逐题比较](day_overlap.csv)只用于选题复核。没有修改正式评分入口。

[双机全量估算](../../docs/work-notes/2026-12-27-capacity.md)按两批各 286 组同伴核对参评席和普通替补。运行 `python -B -m strength.adventure.capacity_report` 复核计数与估算。[3A 状态复用](road_reuse.py)另从原程序逐事件核查。估时不改变权重。

新版多条件入口为 [matched_days](matched_days.py)。执行器先按实际开局产生证据，3A 用 `both_roads` 把两条路绑定到揭晓前的同一状态，再用 `measure` 或带配法的 `collect`，最后交给同模块的 `combine` 或 `with_other_domains`。历史 [day_ranges](day_ranges.py) 与 [local_mix](local_mix.py) 继续复现原来的版本。

[3A 同路和分路](../../docs/work-notes/2026-12-27-sorties.md)依次核对 [giant_versions](giant_versions.py)、[giant_posts](giant_posts.py)、[giant_choices](giant_choices.py)、[giant_reserve](giant_reserve.py) 和 [giant_equal](giant_equal.py)。[1E 已经活着撤出的人](../../docs/work-notes/2026-12-27-gate.md)依次查 [gate_versions](gate_versions.py)、[gate_recovery](gate_recovery.py)、[gate_witness](gate_witness.py) 和 [gate_choice](gate_choice.py)。[精确合并和性能验证](../../docs/work-notes/2026-12-27-scaling.md)限于已核实的步骤。

[哪些法术能带进题目](../../docs/work-notes/2026-12-27-openings.md)用 [current_openings](current_openings.py) 和 [chapter_menu](chapter_menu.py) 查成长、份额和实际章节。[六级取琴和证人](../../docs/work-notes/2026-12-27-mandolin.md)由 [celestial_six](celestial_six.py)、[axe_return](axe_return.py)、[hearing_preparation](hearing_preparation.py) 分开核实。

[旧模组换版](../../docs/work-notes/2026-12-27-monsters.md)用 [monster_editions](monster_editions.py) 核查旧名、官方替代表和程序依赖。[edition_changes](edition_changes.py) 对两支队伍按实际条件分别重放后的结果做比较。

[十级救龙](../../docs/work-notes/2026-12-27-pangil.md)先用 [pangil_window](pangil_window.py) 查原文、早期线索和射程，再用 [pangil_clash](pangil_clash.py) 重放龙和猎人的行动。[pangil_exit](pangil_exit.py) 继续脱险，保留后续未明与替代份额，交战结束不自动取得报告分。

[十二级议员的条件和交书](../../docs/work-notes/2026-12-27-nightsea.md)用 [nightsea_terms](nightsea_terms.py) 分开核对角色实际知道的请求、许诺意图、原件和副本。常规与能力对照不共用一份承诺。

[同一请求被拒绝以后](../../docs/work-notes/2026-12-27-requests.md)由 [second_request](second_request.py) 从 4B 旧包派生新版，另用 [foundry_answer](foundry_answer.py) 区分战斗中第一次迟疑与失败后的再次尝试。[直接接触](../../docs/work-notes/2026-12-27-reach.md)对应 [foundry_reach](foundry_reach.py)，只核实主动分离的时机和当时能用的资源。

[到母亲住处的线索](../../docs/work-notes/2026-12-27-vecindad.md)由 [foundry_trail](foundry_trail.py) 检查。取得地址、接受委托、追到工场各有时点。两队都按[共同目标与实际送回](../../docs/work-notes/2026-12-27-homecoming.md)比较。由 [foundry_home](foundry_home.py) 和 [foundry_aftercare](foundry_aftercare.py) 接续室内急救、报信、指路和伤员安置。

[交涉后能否送回](../../docs/work-notes/2026-12-27-peace.md)分别用 [foundry_parley](foundry_parley.py) 枚举全名册的初步机会，用 [foundry_release](foundry_release.py) 接续两支四人队的分离与实战。

[四级的双委托](../../docs/work-notes/2026-12-27-hollow.md)用 [foundry_landing](foundry_landing.py) 验收。由 [foundry_duel](foundry_duel.py) 核实单次分离窗口，[foundry_reprise](foundry_reprise.py) 继承既有交锋，[foundry_handoff](foundry_handoff.py) 核对实际接收与剩余时间。[两种生命值](../../docs/work-notes/2026-12-27-foundry.md)不混用。

[清场后能不能继续](../../docs/work-notes/2026-12-27-aid.md)用 [lily_backup_report](lily_backup_report.py) 看预留、伤势和及时救起，用 [lily_convergence](lily_convergence.py) 检查同一批队友下两种职业的差异。

[厨房里的施法与支出](../../docs/work-notes/2026-12-27-kitchen.md)由 [lily_aim_report](lily_aim_report.py) 核查交点和各队能用的法术、[lily_fuel](lily_fuel.py) 复查首次强化、扣骰和战后差异。

[逐卡复核](../../docs/work-notes/2026-12-27-shares.md)由 [lily_deal](lily_deal.py) 为每份出发配法安排相同的队友、[lily_shares](lily_shares.py) 按原份额合回。与原抽样和独立开局分开比较。

[正门能不能直接砍](../../docs/work-notes/2026-12-27-breach.md)由 [lily_breach](lily_breach.py) 按实际攻击和剩余时间重放，[lily_woodwork](lily_woodwork.py) 逐行核对。主动等候只在 [refresh_window](refresh_window.mjs) 核实安全、同意与后续时间后交给现场短休程序。

[掷骰前能知道什么](../../docs/work-notes/2026-12-27-foreknowledge.md)用 [lily_foresight](lily_foresight.py) 分别核对真值、告知的点数、视野和次数，用 [lily_breaks](lily_breaks.py) 重放晨间留有空档、主动等待与错过接触时机。两组仅供复核。

[神殿接应](../../docs/work-notes/2026-12-27-exit.md)由 [lily_crossing](lily_crossing.py) 复算正门、[lily_effects](lily_effects.py) 复核实际施法者与恢复时机、[lily_roof_review](lily_roof_review.py) 核实其他出口。条件重放分支各自收费，不合并不同策略的成功部分。

[四人差额与开门分工](../../docs/work-notes/2026-12-27-choices.md)先查 [lily_anonymous](lily_anonymous.py) 的观察条件，再核 [lily_roles](lily_roles.py) 的角色次数、[lily_help_check](lily_help_check.py) 的额外支援与 [lily_lock_chance](lily_lock_chance.py) 的门口骰面。[lily_pairs](lily_pairs.py) 按同一批开局拆开双方进塔与单方进塔，供[离线试算](../../docs/weight-preview/lily.html)核对。

[塔楼的警报、抵达和后续](../../docs/work-notes/2026-12-27-tower.md)从 [lily_paths](lily_paths.py) 核对两套量距，从 [lily_timing](lily_timing.py) 看哪些伤势和职业次数跨阶段保留。[lily_relief](lily_relief.py) 和 [lily_warning](lily_warning.py) 分别比较目标与救援条件。

[五级疗养院的回访与进门](../../docs/work-notes/2026-12-27-ilmar.md)用 [lily_consent](lily_consent.py) 核实当前可得到的支持与信息，用 [lily_entry_rates](lily_entry_rates.py) 核实有掩护与自行开锁后的结果。此前的 [lily_meeting](lily_meeting.py) 保留作对照。

[从全部参评路线核对起始选择](../../docs/work-notes/2026-12-26-opening-cards.md)，查看普通位、契约位、已有法术与不同等级的任务。

[18 级守杖与追踪](sanctum.md)分别检查交手、脱身、问话和抵达。若有一队没有破封考验，19 级另起共同条件，不回填战役结果。

[当期目标和分项](mission_registry.py)逐一匹配试排的等级、任务、出发条件和适用的验收规则。新评测先读[核验说明](review-scope.md)。取件、离场、交付是不同事件。查看[真实用绳和回援](../../docs/weight-preview/ropes.html)及[十三等级两题的未决范围](../../docs/weight-preview/road.html#sameKit)。

[十三级出发至再次抵达](companions.md)复算 548 席山路记录、93 对跨题比较、11 个子职的战斗选择及第二次接近税站的条件。[逐席核对](../../docs/weight-preview/road.html)

[从相同记录查子职是否实际行动](arsenal.md)包括 33 席装备、军阀的指挥、兽心、四象与古贤的试算。[尸妖进门后](bedside.md)接回 2E 的识别、攻击、死亡豁免和重新救援。

[一次救援在哪里结束](rescue-episode.md)按现场证据核对失能、在途接应、安全等候和护送终点。[从山路到税站](../../docs/work-notes/2026-12-26-rescue-episode.md)实际重放天界坐骑的支援，列出本队和替补的变化。

[山路的完整复核入口](road-checks.md)汇总配法与舍入、专长和准备、召唤时钟、装备与弹药、落地治疗、再次出发与自主接应。先看[获救与最终生死的区别](../../docs/work-notes/2026-12-25-last-help.md)。

[什么时候算救下了人](rescue-window.md)核对山路的首次脱险、护送到村和火场分工。[配法、装备和出手条件](field-kits.md)核查护甲、法术、负重以及相同开局是否真的抽到了同一种成长。[配合守卫后还能回来吗](return-to-gala.md)核验返场的时间、装备和交付。

[中途成果如何计分](stages.md)核对山路获救、回防阵亡和后来结盟。[切换验收时点](../../docs/weight-preview/volunteers.html)

[给新评测选对目标](review-scope.md)把原生题目和历史对照分开，核对 53 个试排题位和 55 个既有目标。[同队换人](volunteers.md)复算矿洞、税站和巨像的分工、资源与实际交付。[试算页](../../docs/weight-preview/volunteers.html)

[清洁通道与答话](gallery.md)核对 1C 的员工接触、诗人激励和替补队的分工。[复盘](../../docs/work-notes/2026-12-25-gallery.md) · [对照页](../../docs/weight-preview/gallery.html)

[伤员安置与折返](refuge.md)记录 2E 原队照料、驱散和持钥接替。新角色独立给出战役延续的增量。[现场复盘](../../docs/work-notes/2026-12-25-refuge.md) · [对照页](../../docs/weight-preview/refuge.html)

[毒云如何改变反制和救人？](cloud.md)检查 2E 的视线、同轮多次施法、独立死亡豁免与换人过门。[复盘](../../docs/work-notes/2026-12-25-cloud.md) · [逐步回放](../../docs/weight-preview/cloud.html)

[瓦尔会不会牺牲尸妖？](friendly.md)复核 2E 的火球覆盖、队友牵制和三项子职能力。[复盘](../../docs/work-notes/2026-12-25-friendly.md) · [交互比较](../../docs/weight-preview/friendly.html)

[知道瓦尔能施法，是否也知道可以提前解除？](connection.md)比较提前干预和等候反制，验算巡逻、受伤后重新稳定、幸存者接手和黑门检定。[复盘](../../docs/work-notes/2026-12-25-connection.md) · [交互比较](../../docs/weight-preview/connection.html)

[2E 何时知道放逐受阻](vault_adjudication.md)从出发前、进兵营和试放后三个时点比较其他手段，追踪护盾术、升警与补救。[工作笔记](../../docs/work-notes/2026-12-25-vault.md) · [交互比较](../../docs/weight-preview/vault.html)

[后援、短休和持续防护](doomvault_time.md)复算 2E 援助术、防死结界、放逐术以及交付以后的补员和取钥。[判断](../../docs/work-notes/2026-12-24-horizon.md) · [切换条件](../../docs/weight-preview/horizon.html)

[2E 的急救和黑门协作](rejoin.md)从 128 个开局比较等待、提前防护、同伴协助和法术位支出，另查 1C 实际在场的交涉人。[工作笔记](../../docs/work-notes/2026-12-24-rejoin.md) · [交互对照](../../docs/weight-preview/rejoin.html)

[2E 缚魂与庭院](soul.md)从四次真实联络复算遗体移动和解除能力，再从原 128 个开局核实早期决策、火球术落点和联络期间的威胁。[结果](../../docs/work-notes/2026-12-24-soul.md) · [离线对照](../../docs/weight-preview/soul.html)

[2E 返程、换人和外援](legion.md)分别验证原先过门的队伍、第二次操作的条件概率、其余开局的伤员和联络记录。[离线对照](../../docs/weight-preview/legion.html)

[1C 闭馆前交甲](bayvisit.md)核查临时保管、当面交接、人员到访与准备时间。[离线对照](../../docs/weight-preview/bayvisit.html)

[从观察线回查宝石厅](outrun.md)核对余量、擒抱、绳上落地和守卫通行条件。采用 V13 专条的全程结果见 [gala_report.py](gala_report.py) 和[离线页](../../docs/weight-preview/outrun.html)。

[守卫沿已知退路搜索](reacquire.md)重放 1C 翻出天窗后的视线、疾走、力竭和街上支援，并分开比较前方街巷长度和岔路。[结果](../../docs/work-notes/2026-12-24-trail.md) · [离线对照](../../docs/weight-preview/reacquire.html)

[1C 的追捕与押送](watchhouse.md)从相同入口接续到交付或看守处，比较先挣脱与治疗、守卫何时可以动武，以及转过屋檐和街角能否摆脱追兵。[工作笔记](../../docs/work-notes/2026-12-24-watchhouse.md) · [离线对照](../../docs/weight-preview/watchhouse.html)

[踩点与支援](support.md)核实能否走近、是否挤掉短休或专注、什么时候实际用掉支援，以及首次被擒后的补救。包括 1A、1C、2D 和 3A。[工作笔记](../../docs/work-notes/2026-12-24-support.md) · [离线比较](../../docs/weight-preview/support.html)

[1C 支援、增援和午夜结算](night.md)检查同一次失败的剩余动作、第一次可用的支援和真正接触的守卫，重放到真卵交接及全员去向。[读数和边界](../../docs/work-notes/2026-12-24-night.md) · [离线切换](../../docs/weight-preview/egress.html#night)

[1C 法师换席与跨题核对](ruling.md)区分抓持、飞行、动作、短休和实际交付。用同一批开局比较是谁提供了这条选择，再核对 1A、2E、3A 的付款和触发条件。[结果](../../docs/work-notes/2026-12-24-rulings.md) · [离线对照](../../docs/weight-preview/egress.html#wizard)

[1C 阁楼与真实交付](museum-egress.md)核对原图、备妥的物品、抓取、移动、拦截与收件。V13 另设的外窗只作对照。[本轮结果](../../docs/work-notes/2026-12-24-egress.md) · [离线对照](../../docs/weight-preview/egress.html)

[1C 守卫怎么认出人](museum-signal.md)核实南北两道暗门、目击、传话、实际追赶、回合预算和交接。展台旁的外窗后来确定只作独立对照。[同场结果](../../docs/work-notes/2026-12-24-signal.md) · [切换条件](../../docs/weight-preview/signal.html)

[重返分区与守卫响应](patrol.md)核对 2E 的可选遭遇和 1C 的强制增援、移动与守卫拦截。旧的清洁通道直达街道只作简化对照。[同场结果](../../docs/work-notes/2026-12-24-patrol.md) · [切换补员和行动条件](../../docs/weight-preview/patrol.html)

[庭院周围的房间](court.md)说明玩家能看到什么、守卫如何应援以及查书时的补员。复核 1C 闭馆后守卫换厅的时刻。[新结果](../../docs/work-notes/2026-12-23-court.md) · [切换条件](../../docs/weight-preview/court.html)

[2E 敌人会留下谈条件吗](truce.md)核对主动离开、相信承诺、换人说服、推迟施压和返回庭院查书。[同场结果](../../docs/work-notes/2026-12-23-parley.md) · [切换开局条件](../../docs/weight-preview/parley.html)

[谁能接手并把事情做完](handoff.md)核对 3A 的真桶、1C 的展品、2E 的钥印。按当时可见情况继续交锋、抢救和谈判，分别保留收件和伤亡。[按修正后的通行条件查看结果](../../docs/work-notes/2026-12-23-handoff.md)

[向导、守路与搜索分工](steading-roads.md)核对路口情报、倒地后的遮挡、亲自搜查和队友接手。保留个人辨认与试探幻象的独立条件。[查看同场交付和耗时](../../docs/weight-preview/steading.html)

[等到苏醒还得走出去](town-departure.md)从同一份战斗记录继续走到南侧，分开核实已送达、能行动与最终生还。另附 1E、3A、3E 分组先攻和后续交付的复算步骤。[查看结果](../../docs/work-notes/2026-12-23-town-departure.md)

[Triboar 的追击与撤离](triboar-duty.md)核实沿路接敌、移动与施法、居民抵达、守军伤亡和原队能否自行撤回。并对比 1B 烟雾龙兽的分批先攻。[切换条件与路线](../../docs/weight-preview/triboar.html)

[开口求助和后续行动](care-request.md)按现场情报验证额外合作、实际持有与救援时机。另查城镇范围法术的落点、专注、选敌与居民后续撤离。[比较四组重放](../../docs/weight-preview/aid-choices.html)

[岔路口再出发](den-reentry.md)沿用 1A 真实旅程的交付、休整、伤亡和守军，核验首领的目击、守卫的传话、地精住处的答复以及队伍是否继续。[逐次查看](../../docs/weight-preview/den-reentry.html)

[撤退与接应](mouth.md)核对先头暴露后的命令、传到各人的时间、让路和离井。另查地精能否追上，队伍能否从岔路口再出发。[比较信号与两队净增](../../docs/weight-preview/mouth.html)

[井口侦察](niche.md)核对 H8 的听觉、隐蔽观察、被发现时的先攻、照明、换领队和警告。另查已召来的魔宠与本次能否施法。[对照两种视角](../../docs/weight-preview/niche.html)

[赶在伤员回合前施救](turns.md)比较 1A 的法师队、替补队、首领洞重试和货车签收。另列 1B、2A 的拖带、灭火和改救平民。[换等级与队伍](../../docs/weight-preview/turns.html)

[什么时候值得动用法术位](slots.md)比较 1A 的岩架救急、1B 的死亡爆炸和 2A 的升环。城镇行动从能实际挖掘的位置继续，旧路线的移动结果留档。[切换出手时点](../../docs/weight-preview/slots.html)

[看到岗哨以后再决定](scout.md)区分侦察和被迫接敌，比较三人先打、会合以后再打和跨遭遇保留法术位，另查普通替补短休时谁在扣生命骰。[切换侦察条件](../../docs/weight-preview/scout.html)

[回村后能不能再出发](town.md)核对官道落败和获胜两种情况、实际装备与资金、普通替补花生命骰以及使用奥术回想的时点。[选择如何整备](../../docs/weight-preview/town.html)

[从第一场伏击算到回村](returns.md)接上 1A 西路和岗哨的后续，比较法师何时使用魔法飞弹，另列官道获胜和全队脱险。[查看三个用法](../../docs/weight-preview/returns.html)

[怎样计算分段重复](branches.md)给出整日权重、预演、独立确认和未决检查的入口。1A 分开核对首次接敌、西路、首领洞与折返时的行军决定。[切换节点和预算](../../docs/weight-preview/branches.html)

[守军能否及时制止战狼](custody.md)从最后一人倒下时看实际行动，复核溪道口的拖行和占格。另看独立开局与局部重掷各能回答什么。[切换分工与抽样](../../docs/weight-preview/custody.html)

[守卫为什么在这时查岗](duty.md)核对值勤动机、接报、伤员转移、撤离和第二次进洞的实际支出，区分确认死亡、尚未脱险与亲自返村。[查看各组证据](../../docs/weight-preview/duty.html)

[谁送货，谁去救人](fork.md)按同一批官道开局查看分工、退回路口、短休时机和守军巡查，复核每名队员最后的去向。[对照交付与伤亡](../../docs/weight-preview/fork.html)

[两轮内能来几名地精](responder.md)检查 1A 调离岗位、接敌、回报、放水和送回。把一级与二级、交付与伤亡分开看。[切换调度与量距](../../docs/weight-preview/responder.html)

[犬舍与调查者](kennel.md)从 1A 的逃兵出发，核查私人关系、共同先攻、挣链时机、撤开和调查人数。[切换反应](../../docs/weight-preview/kennel.html)

[行前准备、短休和接敌](advance.md)从 1A 的问话与小路出发，核查备光、法师护甲、收起光源和安抚狼群。另列已经准备却没赶上或必须放弃其他用途的情况。[切换法术位和时机](../../docs/weight-preview/advance.html)

[1A 岗哨和追击](picket.md)比较相同开局的首轮还击、伤员分工与追击。单独核对行动时点、打火钢遮光和第一道解链。[切换条件](../../docs/weight-preview/picket.html)

[1A 洞口接敌或会合](approach.md)检查赶车者何时真正赶到、能否等待、岗哨迫使先行队作出反应时要付多少资源。限时比较使用修正后的实际行军名单。[切换观察时刻](../../docs/weight-preview/approach.html)

[分头送货与救人](convoy.md)复查谁能离队、三人组的能力还够不够、签收后最早何时能赶回来。按同一批开场追踪原四人及同三人的实际变化。[选择走法和开场](../../docs/weight-preview/convoy.html)

[1A 的题内等份和单人交货](priorities.md)复算四批开局，核对 1B 的战术选择、3B 分队领取物资与各题所占份额。单人赶车只验证货物交付，三人组的救援仍待重放。[按比例查看](../../docs/weight-preview/priorities.html)

[路口情报和休整](junction.md)是 1A 的前置试测。按共同目标顺序、自主决策、能力范围分开核对。相关路线采用分地点的生命骰。上一轮的送货、官道和井道表保留当时的取骰条件，不能直接混用。[切换开场](../../docs/weight-preview/junction.html)

[一车实际送达](wagon.md)是 1A 的主目标候选。按巴森签收和希尔达回村分别结算，保留原项目两车过路对照。[切换任务顺序、警戒和镇内遭遇](../../docs/weight-preview/wagon.html)

[官道生擒与岗哨](captive.md)列出 1A 两种击昏裁定、同类共用先攻、逃兵报信和剩余法术位的复算办法。[两队对照](../../docs/weight-preview/captive.html)只列已重放的组合。

[井口下方五尺](well.md)提供修复官道与 H6 之后的完整复算步骤。[试算页](../../docs/weight-preview/well.html)分开看战果、坠落、井底施救和最后一格法术位。以前共用连续坐标的 1A 只留作排错。

[给下一位留位置](lane.md)复查可见敌人、先后顺序、移动与反应支付，核对守卫抢位、巨像的陷阱和十三级两批队友。[试算页](../../docs/weight-preview/lane.html)保留配对结果与未决。

[井口等候与护送](shaft.md)提供 1A 逐人进场、反应施法、真实负重和普通替补的复算步骤。[试算表](../../docs/weight-preview/shaft.html)按开场、队列和量距切换。

[叶米克为什么肯再谈](crag.md)提供 1A 第一次停战、战败后再谈和送回的复算命令。[切换路线和赎金](../../docs/weight-preview/crag.html)。

[敌人能否阻止同伴接手](bell.md)提供 4E、1B 与另外十个选择点的重放和验收步骤。[查看钟琴、菌洞和交涉](../../docs/weight-preview/bell.html)。

[敌方情报与同距决策](attention.md)提供 4E、4D 与 3E 的复算流程。[比较接手前后和四席替补](../../docs/weight-preview/attention.html)。

[预判抗性与队伍伤亡](veor.md)按第 11 章的指定目标条件确认结局，严格抵抗独立列出。[比较打法和同距选择](../../docs/weight-preview/chime.html)可查配对得失与生存代价。

[放逐钟琴、传奇抗性与剧情结局](chime.md)先重放严格抵抗，再按第 11 章文字核对目标。[同场试算](../../docs/weight-preview/chime.html)列出卡斯与维克那的不同结果。

[跨段与跨级交接](continuity.md)按实际前段、合理整备处、仍待核实分别处理。提供 4C 逐个骰面与 4E 组队通行、升级和击昏的[对照页](../../docs/weight-preview/continuity.html)。

[日初到决战的资源](daystart.md)接续 4D 前段、判断休息是否生效，另用 1B 验证跨夜交接。[查看各队还剩什么](../../docs/weight-preview/daystart.html)

[常规治疗和工坊追击](cordon.md)从上轮等待、失去屏障的时刻继续，查明谁能何时行动和实际花费。[切换资源与接应分工](../../docs/weight-preview/cordon.html)

[能不能安全等人醒来](afterguard.md)核对稳定时点、体质豁免、现场看护、委托时限和长休回访。另有工坊屏障中断前后的对照。[查两支队伍的结果](../../docs/weight-preview/afterguard.html)

[撤离后怎样继续](sortie.md)核对守军回合、原队落地急救、第二次传送与实体交付。另看[建卡提示和工具选择](../../docs/work-notes/2026-12-20-sortie.md)与[试算页](../../docs/weight-preview/sortie.html)。

[巡逻队能否帮忙传话](interpret.md)区分语言、发话与答复、施法者见闻、实际撤离及税站后续。查看[实测与判断](../../docs/work-notes/2026-12-20-interpreter.md)和[同场比较](../../docs/weight-preview/interpreter.html)。

[再等一轮还有退路吗](lifeline.md)核对已见伤势、行动先后、替补、预备与民兵的决定。查看[工作记录](../../docs/work-notes/2026-12-20-lifeline.md)和[十三级撤离与交涉对照](../../docs/weight-preview/lifeline.html)。

[在山路上先撤，谁能回来](relief.md)把救人、接手和撤离放回原任务。查看[试算结论](../../docs/work-notes/2026-12-19-relief.md)、[逐题核对表](../../docs/work-notes/relief-20261219/scope.csv)和[不同职业与替补的同场对照](../../docs/weight-preview/relief.html)。

[接应者自己的退路](egress.md)核实救人后还剩多少移动、是否要承受借机攻击、谁先用绳索。查看[结果与边界](../../docs/work-notes/2026-12-19-egress.md)或[切换行动先后](../../docs/weight-preview/index.html#egress)。

[分路前怎样判断队友赶不赶得上](rally.md)先查当时拿到的情报、动作和接应位置，再重放信号、治疗和撤回。查看[逐人结果](../../docs/work-notes/2026-12-19-rally.md)或[切换接应办法](../../docs/weight-preview/index.html#rally)。

[巨像的现场救援和交付](reclaim.md)核对遗体能否先移到爆区外、复活后如何脱险和取件失败后的重试。查看[同场结果](../../docs/work-notes/2026-12-19-recovery.md)或[切换分工与休整](../../docs/weight-preview/index.html#recovery)。

[默认值和常规配法范围](choices.md)按打法与重要选择分配份额，逐级核对完整路线。查看[旧题与两项官模比较](../../docs/work-notes/2026-12-19-choices.md)或[切换交付条件](../../docs/weight-preview/index.html#choices)。

[来得及救治吗](timely.md)核对已经观察到的行动顺序、接近伤员的代价、实际支付与伤员下回合。[同场结果](../../docs/work-notes/2026-12-19-timely.md)还比较了巨像传送与竖井撤离，以及本人和队友各自的升级选择。

[确认脱险与撤离时机](secure.md)按原队四个席位追踪所在地点、失能、死亡、后续危险和真实接应。[本轮观察](../../docs/work-notes/2026-12-19-secure.md)比较命流武者、十一种子职、指挥官阵亡后的续战和有无返程卷轴。

[贯穿任务的行动与代价](roles.md)按每名获救者和每件交付物核对成果，另记后续死亡和未决结局。[重放结果](../../docs/work-notes/2026-12-19-roles.md)包括税站、兰德罗和矿区交涉。

[救援、分路和 286 组轮换](relay_trials.md)从清场当轮追踪到税站交付，另核生命骰、兼职的魔契位、同一开场影响和两个子职的实际触发。[全名册与保留项](../../docs/work-notes/2026-12-19-relay.md)解释为什么不能直接以结盟次数排名。

[队友轮换、接战与山路连续复算](watch_trials.md)从原开场卡延续到结盟，另测巡逻民兵掩护或持续协防。[对照与待定条件](../../docs/work-notes/2026-12-19-lookout.md)说明样本范围和当前限制。

[税站全程交锋复算](fort_trials.md)按现场事件起算，分别记录清场、开门和结盟。[结果与队伍对照](../../docs/work-notes/2026-12-19-fort.md)包含对中间净增和最终结盟方向不一致的复查。

[第 18 号税务站复算](station_trials.md)核对共用先攻、控制、攻门时钟和守军的后续行动。[观察与判断](../../docs/work-notes/2026-12-19-station.md)保留两种时钟和四种目标判断，未改正式权重。

[先攻、隐蔽介入和民兵急救](trail_trials.md)重放首轮并分别核查伤员恢复与结盟人数。[效果和限制](../../docs/work-notes/2026-12-19-trail.md)包括同一次攻击下公开介入和暂不暴露对队友的影响。

[民团山路的第一轮](militia_replay.md)核查敌方可见信息、换人、友军误伤、按先攻介入和付费解控。[结果与边界](../../docs/work-notes/2026-12-19-enemy-decisions.md)区分回合内行动和过后恢复。

[现行试排与十三等级重放](chapter_replay.md)核对山路首轮、三段转场、取件和竖井撤离。[评测记录](../../docs/work-notes/2026-12-19-ironrot.md)包含决策和未解决的条件。

[现行选题入口](current_bank.py)和[十三等级复算](tier_three.md)取代旧的候选试排。新一轮使用[最新清单](../../docs/work-notes/ironrot-bank-20261219/allocation.csv)。[判断依据](../../docs/work-notes/2026-12-19-tier-three.md)区分可修正、局部待核与转为历史复盘。

[矿工证言和旧城出口](inquiry.md)从开场卡复算时间线、等候成本、联络卷轴和受限移动。参见[七级与十三级对照](../../docs/work-notes/2026-12-18-inquiry.md)。

[复算王子和学者的交谈](adventure_followups.md#复算王子和学者的交谈)从公开开场卡重建技能，区分角色已知的线索、取证条件与当面采信。见[两支队伍的变化](../../docs/work-notes/2026-12-18-social.md)。

[全员失能后怎么办，以及新增题目如何复算](adventure_followups.md)包含火蛇对照、冰原行程、甲板交箱和证据采信。这里保留原有开场，新的结果不进入公开排名。

[1B 如何救人和撤离](fungi_retreat.md)从原作清障完成的位置继续，支持按队员查看生还与未脱险人数。[重放结果](../../docs/work-notes/2026-12-18-seagrow-rescue.md)含普通替补、两种法师准备、条件变化和按场次复查的方法。

新任务和重评请从[现行任务条件](current_contracts.mjs)读取题目。历史签收包仍用[原条件](card_contracts.mjs)复现。两者在 1B 的补给时限上有区别。实际动作由[菌洞结算](fungi_goals.mjs)核实。参见[出发前的选择与复算](departure/README.md)和[实测结论](../../docs/work-notes/2026-12-18-seagrow.md)。

[按等级试排题量](../../docs/work-notes/2026-12-18-day-bank.md)核查同级题、来源集中度和不同队伍的净增，附《封冻恶疾》的施法、交涉和冰水开箱对照。[试排程序](day_bank.py)拒绝缺项、重复结果和候选题直接出分。它不接入公开榜。

[构筑与物资](portfolios.md)核实九篇参评构筑、三种纯职战斗大师打法和三种诗人选法。按同一投入、同一开场核对物资、施法时点、替补和后续收益。新版任务的覆盖范围单独验收。

[退路、装备与分工](shelter.md)从同一时点重放最后一步和备选路线。新增外围处置、无画像时的三种选择、武器破柱和战斗风格对照。4D 退路按最新核准口径查看，正式发布仍使用原版本。

[工坊里，谁能摆脱追兵](pursuit.md)从首次攻击目标或实际交战的较早时刻起算。按大型铁魔像、北路追击者和队友接应重放。上一批的转角安全结论已停用。

[外围、暗门和分路撤出](outpost.md)从第 8 室开始连续核对，分别记录实际越线、确认安全、追击缺口和会合支出。含首轮火球与开门时机对照。

[两支队伍分别改变了什么](coordination.md)核对历次反向变化。工坊另查何时动手、能否联系到队友、灵巧动作、暗门和实际地图上的退路。

[施法、目标和先攻](spell-notice.md)区分反制时能看到的迹象、可以推断的意图和已经确认的消息。工坊另查两室行动时机与普通替补，冰冠重放救龙与祈愿术。

[负重与同伴移动](burden.md)核对普通装备和成长分支，在山门、街道和工坊重放被替换的位置，另查护盾术何时把救援机会留给其他人。

[五个本职的生还试算](life-trial.md)分开核实本人和队友，比较工坊里的攻击目标、负重、搬运、动手时机及三种试算权重。

[哪些失败可以再试](retry.md)列出二十道题的机会类型和七道题的现场核对。海湾保留全体开场和替补，工坊分别记录任务、退路证明与实际伤亡。

[看见宝堆以后怎么办](placement.md)核对格心、已付的查看动作、月光飞步、返程的站位与同伴接手。另有时限内躲藏和哨兵看清爪中物的对照。

[进门前要不要等一轮](threshold.md)核实先攻、经过的时间、回避期限、可以提前看到的范围与移动后实际遭遇的攻击。

[进龙巢后还差哪一步](recognition.md)区分一眼认出、花动作核对和搜索。追踪受伤、再次变形、保管和两颗宝石的实际交付。

[队友何时脱险，混合队如何取物](rendezvous.md)重放修正遮挡后的接应、第二颗宝石的实物交接和不同辨认条件，分开记录进入、拿到、带回与安装。

[侦察者在洞内受伤后](cavern.md)，可以再变形、撤回或求援。这里能逐场核对变形次数、步数、呼救传到哪里和两颗是否装回。

[六种团风](tabletop.md)比较岸上接到的消息、出动时机、留给后续任务的资源、伤亡和两队实际确认的结果。这组旧对照只看固定五尺。

[岸上接应](signal.md)可以核对一个求援信号究竟给了谁哪些信息，为什么两队去同一处会合，找人和交付的结果仍有差异。

- [从看到动物到来得及拦截](lookout.md)复算两队的主动观察、守卫分工、报警时机和提前调整步速的收益。

- [实测路线与守卫反应](bearing.md)核对逐段位移、交接、空中失能、守卫是否干预和受伤后的补救。

- [看见入口与带回方位](wing.md)按真实选法核对不同侦察者的往返、传话、接手返程与补救。

- [B12 伏击、侦察与步行回程](dens.md)把收到的情报、可用的落点、实际交付和队员去向分开复查。
- [争夺黑翼手中的宝石](grasp.md)列出一次即兴行动的裁定对照、预备反应、实际分工和获救情况。
- [黑龙看见了什么，队员还能否折返](vigil.md)核对两地时钟、守宝与重返、施法准备和承担同一种风险时的换人差额。
- [龙巢接触后的争夺和撤出](perch.md)核对 510 次接触、留守与接应、共同情报对照、两套传奇动作骰序和空手退回后的状态。
- [守卫查探、秘法眼与双宝石交付](treasury.md)更正西门前段，复核行动、知情人和黑龙占格。
- [海湾西门](cove-watch.md)核对向导出发前的资源、守卫的注意力、黑龙区域效果、第一枚宝石和实际回程。
- [海湾两条入口和 B12 伏击区](../../docs/work-notes/2026-12-15-cove-routes.md)说明旧通路停用范围。以前的龙巢记录限于已到达后的分工比较。
- [分批撤离和第二次接应](shuttle.md)核对信号、预备施法、可知的行动顺序和两地各自的伤亡与交付。
- [伤员同行、入口急救和财物交接](shore.md)核对原承诺能否继续适用。先比两种乘客顺序，再试能否让清醒队员交出物品。
- [海湾接应与分项结算](backup.md)复查失联后的信号、超时、主动进场、实际净增和未接入的侦察路线。
- [这次尝试的任务结果](attempt.md)逐项核对离队者、盟友、先前花掉的资源和仍在生效的能力。含冰冠、海湾、三类反例与全部题卡的旧记录筛查。
- [冰冠两室连续重放](joined.md)采用正常紧追时进门见到 111 HP 的绿龙。继续结清此前支出、借机攻击、救援、转交和清场后续。另有战前防护、法术赶路、目标选择与本次尝试何时结束的对照。
- [冰冠的交接、追赶和各次检定](receipt.md)给出 4A 新版交付判断和进门前的实测。另有 3C、3D、4C 和 4E 十七级的逐次对照。4A 交付以此处为准，之前的固定分工只供复查。
- [法师还有下一次机会吗](rescue_window.md)在冰冠分别重放等待、抢先、复生和清场后交接，查明战前施法的真实代价。工坊另查画像与同室转告。4A 使用祈愿术的时机以本轮试验为准。
- [什么时候值得多试一次](frontier.md)按常规、保守和进取三种做法复核 4D、2A、4A。任务、生还和实际代价分开看。2A 接近多格目标时的量距以这里的记录为准。4A 的晶体交付见上面的追赶与交接记录。
- [玩家怎么选，评测怎么记](agency.md)用独立的取骰和换人试验检查分差来源，列出哪些能复算、哪些只完成初查。新一轮沿用这里的常规做法。
- [没走的退路怎样计分](passage.md)查 4D 的能力证据、行动冲突、游荡者偷袭、两室骰序、事先约好动手时间和实际生还。
- [撤离决定前后的重放](exit.md)核对施法、剩余移动、伤亡与后续支出，把同一路线能兼得的成果和必须另选的机会分开。
- [队伍生还的独立报告](aftermath.md)分别查看 2A、4D、4A 的行动、伤亡、换人净增，以及旧程序分身份的观察记录。
- [队伍生还与救援能力](survival.md)将换人、停用法术、调整接应计划分别配对。覆盖检查保留未决范围，未写回正式成绩。
- [海湾会合与折返](split.md)按同一时钟续算两路队员，分别核对交付、救援、伤亡和未决的海盗威胁。
- [海湾争夺和战后交付](contest.md)在接触后运行先攻、战斗、取物、撤离和救治。击杀黑龙引发海盗团解散，另记该项与替补相比的得失。

- [海湾远处取物](reach.md)从合法戏法选择复算到交付。对照向导连续步行、逐路标停步和尝试法师之手，另查守卫发现动静后谁能先撤回。

- [方格量距和回退](grid.md)给出新方格试跑的统一规则。2D 已从路程、侦察和施法核对到第一次接触、返程与安装。旧运行包留作原样复算。

- [2D 什么时候算赶上，怎样核对返程](harbor.md)说明交付条件和原对照。两枚都在入夜前离开海湾，回村后实际装回才计分。另查混合队和固定诗人队的分工与接触。

- [谁能把秘法眼看到的落点告诉队友](course.md)按每次实际移动记位移，检查双方的准备、转述、付款与交付，另测入夜时限。

- [原队和替补都能叫来人，这一项怎么算](aid.md)复核失败后仍会发生的援助、资源余量和后续交付，分开保留两人都成功和两人都还无法判断的结果。

- [什么样的救援能计入队伍表现](recovery.md)区分原队折返、预先约定的援助和外人自行施救，另验酒馆两组帮手的实际触发。

- [出发前准备什么，遇到守卫谁能接手](expedition.md)从相同开场比较一般采购、现场补给、守军调动与不同接应办法。

- [山门受阻后，改道与跨日重试](stone_tooth.md)从原队的撤退位置接续，复核真实支付、已取得的目标和分时进度。

- [谁知道这一次失败了](feedback.md)按本人掌握的情况决定能否重试，比较潜入与队友接应。1E 的门线修正与回放见[山门入口](mountain_entry.md)。

- [本人知道失败后怎么办](feedback.md)按当时看得见的结果重试，分别核对隐藏、两道锁和同伴接应。

- [2D 现行救援目标](respite.md)以实际救出和后果为准。旧版第三轮末塌顶保留作压力对照。

- [换人、分工和余力](horizon.md)分别复算同级检定、法师的准备选择、海湾实跑与救援时限。

- [九个法师子职的法术书与普通准备](school_books.md)追查已选法术、学派赠送与重复占用的名额。

- [1E 进入守备区](mountain_entry.md)核对不同入场路线、让路与同伴响应。
- [谁来做，什么时候改用备用办法](decisions.md)说明搜索预算、玩家经验和两种队伍如何分别核对。
- [任务交付与同级候选](mission_checks.md)核对五道日程、实地侦察和换备。另有[7、8 级逐人对照](../../docs/work-notes/adventure-policy-evidence/missions-20261213/people.csv)。

- [新版队友与任务分工](companion_roles.md)按谁能完成目标选择主要读数，另行复核原日程的队伍差异。

- [官模检定与分工](field_challenges.md)用同一批构筑比较换人、现场分工、失败后果和资源使用。

[全员送件与来源复查](../../docs/work-notes/2026-12-12-adventure-coverage.md)区分全体角色都能参加的共同任务和已验证专用能力的场景。[执行说明](coverage.md)列出逐级入书、专长与祈唤核对、候选选择和实测命令。

另见[前期重评](../../docs/work-notes/2026-12-12-adventure-reassessment.md)。[复算说明](reassessment.md)列出怎样配对同一人物的前后结果、怎样分别查行动和交付，以及哪些缺口仍会影响正式成绩。

| 想查什么 | 先看哪里 |
|---|---|
| 角色的选法能否追溯，为什么有些准备法术在法术书里找不到 | [人物卡的七栏](sheet_lineage.md)与[三个法师子职的反例](book_exceptions.md) |
| 为什么同一人改变策略后能赶上关站时间 | [送回签件](matched_party.md)与[收到报告后的准备](spell_day.md) |
| 角色怎么知道该用几环解除魔法 | [选槽与实际判定](reassessment.md#解除魔法的选择) |
| 角色事先知道多少，休息后为什么能换或不能换 | [十级换备比较](preparation_study.md)和[夜间警报、履约与救人](parley.md) |
| 为什么十级后还有人不断换入低环法术 | [诗人从九级到二十级的三条成长记录](bard_study.md) |
| 子职有没有多给位置，同名法术有没有重复占位 | [十二个 XPHB 子职](subclass_grants.md)、[鬼才奇械师](maverick.md)和[短休换备](maverick_rest.md) |
| 补充书里的法术能不能选 | [逐印本核准职业法表](source_extensions.md) |
| 拿到药水、施放治疗、伤员撤出各算到哪一步 | [伤员的实际回合](fieldcare.md)和[物品的取得与消耗](adventure_loot.md) |
| 队员能否赶在对手前面，祝福术是否来得及 | [先攻和豁免岗位](fieldorder.md) |
| 所有题都通过或都没通过，要先查什么 | [受控题逐项对照](controlled.md)和[实测结果](../../docs/work-notes/2026-12-09-adventure-task-review.md#怎样读新的对照) |

## 来源和角色状态

通常准备、逐级学习、真实情报后的合法换备与物品来源按[本轮校准记录](../../docs/work-notes/2026-12-10-loadout-and-item-calibration.md)分别核查。社区推荐和名额上限都不是实际携带率；准备灵活性最终通过连续执行测量，不预设职业加减分。

`inputs.py` 从当前规则源文生成完整词表输入，保留原有付费构筑选择。`source_access.py` 将职业法表、实际习得、法术书、普通准备、始终准备、秘法与免费次数分别登记。`card_evidence.py` 跟踪实际生成过程中的替换，例如侦察法师用 Silvery Barbs 替换 Feather Fall 的入书与准备位置；不靠模板相似程度猜测。

来源记录包含文件指纹和数据位置。生产器曾经给过某个权限，并不代表该权限符合规则。塑能专家按 AU 原文记为始终准备，额外法术不自动入书或免费施放；有完整记录和规则证明的准备空位可在合法窗口补入。无法查明的位置不凭数量差释放。

`native_edition.py` 复制并固定新的运行包，使用真正的 `Actor` 扣资源。当前已验证普通法术位、法术书仪式、固定秘法、神圣干预与祈愿路径；声明了一个途径或持有一条来源记录，都不能免掉准备、组件与实际付款检查。高等神圣干预另存跨长休冷却，不能通过重建角色刷新。尚未绑定的来源保留缺口。

```bash
git submodule update --init --recursive
python -m strength.adventure.source_access Wizard 9 --output /tmp/wizard-access.json
python -m strength.adventure.native_edition --work /tmp/adventure-native --pick Cleric:17:0:0:0:0
```

`pick` 的六段分别是身份、等级、准备窗口输入、装备输入、构筑组及组内选项。窗口输入是生成器参数，不是已经取得情报或完成休息的证明。

`party_edition.py` 与 `party_source.mjs` 可将已核实的法师、邪术师、牧师、游荡者，以及吟游诗人、德鲁伊、术士、圣武士、游侠和 EFA 奇械师基础构筑接成同一个持续队伍。各人保留自己的权限和消耗，共用一个休息与情报状态；共享物料仍由实际库存服务检查。吟游诗人和术士不会因休息任意更换习得法术；圣武士与游侠一次长休至多替换一项。奇械师需持有适用工具，昂贵或消耗材料另行支付。当前只验证了部分施法事务，缺少任务效果或规则适配时，来源完整性声明仍为未完成。

`wizard_growth.py` 另提供初始法术书选择：逐级核实起始六道及其后的正常升级名额、取得时的环阶、职业法表和准备上限。它保留原构筑的属性、专长、装备与群组占比，并给新选择独立的来源指纹。`party_edition.py --growth-choices FILE` 只接受“所选 pick → growth／prepared”的选择记录，经原始构筑验证后重建；不能提交任意改好的角色，也不能在休息时改写成长历史。当前范围为 1–17 级基础法师，抄录、子职与高等级特殊选择仍待适配。

`pact_tome.py` 与 `pact_tome.mjs` 接入早期基础魔契师的书契选择、真实休息造书和独立准备来源。二级未记录的祈唤仍为缺口；明确的新初始选择另存记录。`casting_inventory.mjs` 持有施法物件的唯一保管、手部与材料状态，禁止与Session再登记一套同名物件。书离身、替换或创作者死亡会撤销相应权限，零HP未死另行判断；法器不免除昂贵/消耗材料。当前验证到取得、生命周期和普通/仪式付款，具体法术效果、其他来源及题卡交付接口仍需适配。

`source_inheritance.py` 将解析后的继承记录与实际原始条目分开保存。父记录、复制操作及每个继承字段都有真实位置；不会给合并出来的对象编造 JSON 坐标。当前登记中的 547 个非映射身份均能定位，包含 71 个继承记录；这项检查只证明来源定位，不能代替取得权限或效果验证。

`party_edition.py --cantrip-choices FILE` 可声明完整的初始职业戏法选择，按实际职业法表和等级名额核实，并与法师入书分支保留各自来源。零环施法仍检查动作、成分与当前授权，不消耗法术位不等于免费动作。额外来源不退还已付选择；EFA 的修复术由奇械魔法独立授予，不能塞进并不存在的职业法表位置。这个构建入口只处理初始选择。已有完整戏法记录的法师与 EFA 奇械师，可在真实长休回执的窗口内通过 `replaceCantrip` 更换一项；同次普通准备可以先后进行，初始成长记录不改写。当前替换池只绑定已核实的 XPHB 印本，其他印本与具体效果另行适配。

`party_edition.py` 也接入了 XPHB 基础战士、野蛮人和武僧的真实选择与资源。`martial_resources.mjs` 中，Second Wind 使用本人当前回合的附赠动作和原生次数，按实际骰子恢复生命；合法短休恢复一次，长休补满，不要求先降到半血。狂暴、气与动作如潮已保存来源、取得等级、现有计数和恢复规则，具体使用效果仍逐项适配。未提供可信回合调度时，不凭初始附赠动作可用就自行施展。

`subclass_casting.py` 已接入四个精确的 XPHB 子职身份：塑能师、生命领域、邪魔宗主与诡术师。实际本职、子职取得等级和授予施法的特性分别核对，角色仍保留原子职标记。诡术师按自己的智力、三分之一法术位和升级选法规则施法，不因此取得法师法术书或每日换备；固定的法师之手与尚未记录的自选戏法分开。当前只绑定已经核准的施法事务，其他子职效果与更多来源继续适配。

## 连续执行和策略

`session.mjs` 管理共用时钟、动作占用、支付时点、实体位置与交接。`information.mjs` 管理谁实际知道什么，以及信息是否送达另一名成员。`rest.mjs` 核实休息时间、中断、恢复和准备窗口。不同组件使用同一角色账本，不各自补一份法术位。

同一个世界中的情报处理器应复用 `createInformationState` 返回的状态；重新建立处理器不会清空既有知识和施法限制。实际长休由 `RestAuthority` 出具回执，经 `acceptRecovery` 验证后才重置相应的占卜次数。探知的二十四小时重试限制和死者交谈的十天限制继续保留。技术事件编号留在审计记录中，不向角色泄露其他成员的私下活动。

`capabilities.mjs` 和 `preparation.mjs` 从有来源的能力与当前权限发现候选。`policy.mjs` 仅根据可观察状态和显式预测模型搜索后续行动。搜索预算、截断与预测值会留在结果中；预测效用不是任务成绩。

`live_pilot.py` 可构建一个牧师 5／游荡者 5 的完整回归任务：调查、报告、长休换备、付款、询问死者、开门、取物、返回并交给收件人。它验证了这条执行链，不能代表所有职业、资源或冒险日。

```bash
adventure_bundle=$(python -m strength.adventure.live_pilot --work /tmp/adventure-dispatch)
node "$adventure_bundle/adventure/live_pilot.mjs" '{"seed":3,"controller":"search"}'
```

`transport.mjs` 按不同乘员记录 Plane Shift 的实际移动，不强制最后返程，也没有第三次或第四次使用的收益截断。现有独立运输测试仍是机制回归，不是 4C 的新版成绩。

`ambush_edition.py` 执行 1A 的限定官道与人质链。两车有各自的行程，逃兵与人质状态跨段保留；稳定、治疗、负重与实际返村逐项结算。采用 PaBTSO 人数和行为，初段已清通、借用装备和车辆安排分别标明为项目条件。获救不等于已返村，0 HP 也不等于死亡；未绑定的交涉、劫掠与路线继续报告缺口。

官道策略允许其他可行动成员接手调查、发车与行程，并按本人可用资源选择真实急救或治愈真言。击昏解除不自动起身或拿回武器；死亡、其他失能、后续败北与未实现的搬运继续保留。同一旧状态续跑证明原本因指定操作者倒地而停住的路线可以继续，未将开发样例换算成成功率。已有疗伤术另按真实触及、主动作与法术位执行；一级、二级牧师可以提出下一合法窗口的具体治疗意图，再由时钟开启本人回合并重报价。查看候选不会刷新状态或余额，同回合双槽限制继续生效。

`museum_edition.py` 构建四名 Tier 1 游荡者的博物馆路线，逐人调查、传话、藏身、休息、取物和交接。调包、警报锁门、通风道、破窗、逐人追赶和拘押沿用同一时间线；钥匙、石块和卵不会因“成功”标记自动换到别人手里。接应人改地点或没有按时出现时，按实际位置核收件。倒地者继续掷原生死亡豁免，稳定后的恢复仍需真实的 1d4 小时。“藏在馆内”“被押走”“把卵交付”分别结算；未绑定的战斗或死亡后续不输出已核准成绩。

`evacuation_edition.py` 构建真实牧师资源驱动的跨位面接力。决策只根据已知目的地、本人剩余资源和实际听到的接收结果安排往返。普通施法需要对应方向的音叉，高等干预使用其自身规则；每次仍由原生 Actor 付款。接收处拒收、人数超限、缺返程音叉或时间耗尽都各自结算。该回归仅覆盖运输／接收片段，未模拟 4C 的前后队战斗。

```bash
museum_bundle=$(python -m strength.adventure.museum_edition --work /tmp/adventure-museum)
node "$museum_bundle/museum.mjs" --condition diverted --seed 924
evacuation_bundle=$(python -m strength.adventure.evacuation_edition --work /tmp/adventure-evacuation)
node "$evacuation_bundle/evacuation.mjs" --forks outward-only --receiver open
```

`battle_edition.py` 在复制的执行包中把原生战斗变成可停顿的分步执行，保留先攻、随机流、敌人与角色对象。同步运行与分步运行已有真实源文队伍对照。当前共用时钟桥接只接受经过核实的全队战斗；同一场地里已有花本人主动作进行调查的操作：其他成员照常战斗，操作者当轮不再攻击，失能时不能继续工作。规则记录固定到 Study 的实际来源；队伍拆岗、额外动作、召唤物与场地几何未绑定时仍会拒绝计分。

`turn_authority.mjs` 为采用六秒探索窗口的场景提供本人回合调度。场景在同一 Session 上安排实际起点，原生回合方法才刷新相应机会；查看或报价不推进时间。战斗中的实际本人回合也进入同一记录，回到探索后不会再免费刷新一次。普通短距离移动继续使用自己的实际时长。主动作、附赠动作、休息和截止分别检查，连续开锁与战后施法已有真实角色验证；未绑定的回合型持续效果仍留下缺口。

`objectives.mjs` 从同一 Session 的实际移动、保管、付款、行动和世界状态读取结果；`card_contracts.mjs` 保留二十题的原有子项占比。承诺、角色声明和传闻不能代替履约；仪式进度要求逐名 NPC 的实际动作，二十级终局保留联合胜负，三个半位面的进度不另加分。尚未绑定或未观察的条件报告不完整。这一层验证结算语义，不代表已迁移全部原生场景。

`obstacle_edition.py` 将敲击术、穿墙术与塑石术接到真实角色的权限、组件和法术位。候选来自本人可用资源与已观察的障碍，隐藏材质改变实际效果而不提前改变菜单或报价。敲击术分别处理普通锁、卡住／门闩及秘法锁压制，穿墙术记录通道尺寸、关闭和实际占位者弹出；打开通路不自动运人或交付。尚未适配的复合物体等交互会阻止计分，不能冒充一次普通失败。

`party_battle_edition.py` 将同一批角色接入原生战斗与 Session 时钟，战前付款、战斗伤害、休息和换备沿用原对象。基础法师可不施放法师护甲，以实际基础 AC 入战；施放后才取得相应防御，结束时间与穿戴记录单独检查。法师、牧师、邪术师和游荡者的基础组合已逐级验证 1–20 级，队伍须处于同一等级。法术位、契约魔法和秘法分别核表，二十级牧师仍需真实干预历史；没有已实现免费路径时，可另核合法的普通法术位付款。未记录的祈唤、祝福打击等选择不会被擅自视为没有；旧战斗近似仍带着缺口保留作开发对照。其他身份、战斗效果和场地继续适配，结果不进入榜单。

`combat_horizon.py` 将模拟观察上限与角色已知期限分开。派生战斗不会仅因接近最后模拟轮而自动减少资源保留；明确的紧急信息、真实截止、当前回合及效果持续仍生效。选择器对敌人精确统计资料的读取尚在拆分，不能把该项修复当作策略信息边界已经全部完成。

`damage_selection.py` 为默认伤害选法提供可知输入：可见目标、当前合法付款候选、实际获得的情报与公开的预测假设。3E已启用其限定观察路线；其他场景缺相应绑定时保留旧策略标记或执行缺口。候选不依赖初始书单缓存，真实换备后仍无效果实现的法术单列待实现。实际伤害继续由原生执行器结算，选定后遇到免疫等情况不退费改选；中性预测不是实测分数或已经优化的整日策略。其他控制、特殊法术和后备攻击的知识/效果边界仍待处理。

`damage_power_word.py` 与 `damage_power_word.mjs` 将律令死亡纳入同一可知决策和真实付款，再按实际HP分支结算当前身体死亡或心灵伤害。目标名字不构成额外禁施；当前源体、防护或反制未绑定时，派生Session保留已经支付的记录并报告执行缺口。当前只验收有限来源和明示策略，未覆盖通用死亡防护、反制或永久击败。

`gate_edition.py` 按一张明确设置的通道图核算异界之门运输：逐人移动、疾走、穿过正面、实际接收与返程各有记录。施法使用真实牧师准备、九环法术位和价值至少 5,000 GP 的钻石；结束专注或失能后不再允许穿门，已到另一侧的人仍可继续走到接收区。样例允许任务开始前八小时准备，再运行独立的二十四小时运输窗口；通道布置、队伍顺序和准备机会都是该回归的条件，不是法术本身的通用人数上限或 4C 完整成绩。

`machines_edition.py` 接通 2B 的限定城镇路线：三批居民分别出发和抵达、地图与钥匙分别保管、警报后钥匙转移、永久停机和真实休息都共用时钟。实际守卫交锋沿用同一批原生角色的伤害与消耗。普通入口需要先通过仓库和内门；有顶通道和独立接近桥是这张测试地图的明确条件，不推广成所有街区都能隔离飞行哨兵。仍活着的受控守卫、分队交锋或未绑定的头目到场保留缺口，不记为已解决或角色失败。此处验证整张卡的目标链，但尚不是全构筑的新版成绩。

`raid_edition.py` 将 1D 的寺庙救援接到同一队伍和时钟。限定路线使用真实一级游荡者的欺瞒检定、愿意合作的牧师、两批村民各自的疾走与抵达，以及到场后实际报告。后路封堵只影响它所在的路口；正门破开也不倒扣已经合法完成的撤离。较慢的第二批仍可能获救，守军已经离开则没有求援成果。说话位置、敌人对佯攻的反应和移动图是公开的项目条件；前门与平民混战、途中拦截和其他职业办法尚待接入。

`relocation_edition.py` 将任意门、回返真言与传送术接到真实角色的权限、付款、乘员和物品保管。目的地知识由实际观察或传话取得，回返真言先付费指定避难所；传送术按熟悉程度掷表，保留连续事故、偏移方向与距离及真实落点。未知落点或未核实的伤害修正属于缺口。采用 XPHB 文本：任意门不另加旧版同伴体型限制，回返真言也不自动附加旧版同神祇地点要求。具体场景另有的地点约束须明列来源。

`ritual_edition.py` 把 3E 的仪式接到真实 NPC 先攻和主动作。原生敌人沿用原 HP、状态、先攻及剩余资源；十个有效轮、至少五名施法者、连续两轮不足清零和之后重启都有实际行动记录。囚区战斗、囚犯交接／撤离和情报送达后的增援拦截共用同队时钟。原篇建议 14–15 级，基准另外核对了整个 T3 的 11–16 级。当前只覆盖明确的囚区至神殿路线、固定敌方动作和有限控制；观察结束时仍可重启的仪式不会被认作永久停止。

`combined_edition.py` 将障碍、短休换备、原生战斗与转移接在同一队伍上。角色实际取得目的地情报后准备穿墙术，开路、作战、取公文，再选择传送或步行交付；接收员真正取得物件才算交付。隐藏材质、截止和接收员缺席分别检查。这条自设路线用于验证机制组合，不属于二十张模组题卡的成绩。

`reaction_rules.py` 在派生战斗包修正直觉闪避：攻击检定命中可触发，不限物理伤害；仍核反应、取得等级、失能和看见攻击者。场景必须为实际受击者与攻击者提供视线依据，未知时保留缺口。`visible_arena.mjs` 只检查已经明确的普通场地条件，不是完整光照与视觉引擎。

`fungi_edition.py` 接通 1B 的限定菌洞路线：真实晶体操作、怪物先攻与孵化、死亡爆炸／热体、逐人撤出、洞内长休中毒、潮汐、次晨赠予和 Tarak 交接沿用同队状态。来源原文的一击晶体与题卡两次普通施工分别说明，普通装备借用与先前护送是本场景的明确条件。倒地后搬运、迟到收礼等尚未绑定时保留缺口。

`fungi_policy.mjs` 从公开现场、本人当前权限和共享物件生成候选。任一实际有能力、到位且握持合格工具/武器的队员都可清障；交接、手部、箭量和每回合互动分别支付。控制器不能读取私有HP或裁判结果；尚未绑定的反应、路径和其他效果继续保留缺口。

菌洞的法师可以把实际握持的本人法术书用作已核Wizard来源法术的法器；同一材料手可完成相应姿势，纯姿势或昂贵/消耗材料另核。普通平地中的盟友空间按XPHB不加困难地形成本，终点占位与未绑定敌对路径分别检查。

`command_effects.mjs` 在1B绑定命令术的立定及空手放下：真实付款后作用于目标下一次本人回合，保留充能、被动与反应，不添加旧版语言限制或示例次数上限。示例策略可在后续合法回合继续花费剩余法术位；其他命令、重叠效果与NPC持物交互尚待适配。

`memory_edition.py` 使用实际牧师验证限定雾事件、恢复与证词传递。普通法术位、十级神圣干预、真实准备和恢复走同一账本；访谈、移动、转述和即时收件另行执行。本人目击与居民的 reportedClaim 分开，恢复不自动产生证词。`information.mjs` 只接受已认证的记忆变更；旧传话回执迟到会产生执行缺口。完整两城区调查与历史听证仍待迁移。

`storm_edition.py` 验证2D的限定救援与两石交付链：三名NPC各自解困和撤离，真实前夜准备、火域降雨、途中短休、取物与安装共用同一人物和时钟。原地图的完整海湾路线及部分效果仍待绑定，条件化通路不会产生整题成绩。感官资格先于被动察觉比较；示例策略保存自己的观察历史，合法多段移动不受固定循环次数截断。

## 验证和迁移边界

`validation.py` 固定运行包、策略与世界条件，分别运行开发组和确认组。只换种子或病例名不算新的结构条件；执行错误或实现缺口也不算角色得零分。每次试验保存原始记录与指纹，按物理核心分配进程。高均值触发复核，不触发自动扣分。

`paired_conditions.py` 提供两组可复查的条件对照。调查组每次耗时一分钟，追踪线索消失的时刻、证人生前所知和交付结果。接力组记录每次过门实际付款和每批接收人数。开发组先跑，确认组逐次核对前一组的输入和结果，最后从原始记录生成不含本机路径的摘要。命令须用新的外部目录。

```bash
work=$(mktemp -d)
dispatch=$(python -m strength.adventure.live_pilot --work "$work/bundles")
shuttle=$(python -m strength.adventure.evacuation_edition --work "$work/bundles")
for stage in development confirmation review; do
  python -m strength.adventure.paired_conditions dispatch "$stage" --edition "$dispatch" --out "$work/results" || exit 1
  python -m strength.adventure.paired_conditions shuttle "$stage" --edition "$shuttle" --out "$work/results" || exit 1
done
```

两组各用自己的执行包。新增入口先在 `validation.check_parameters` 登记实际读取的世界条件与策略参数，并实现 `run` 和 `summarizeRun`。只改种子、标签、搜索预算或未读取的字段不能证明换了题。核对程序能发现文件不一致；它不能证明测试设计者此前从未见过某一条件。

`revision.py` 在隔离版本修复了禁止长休后仍获低难度寻路重试，以及带附加指标的多日结果被固定列宽读错的问题。旧版仍可按原样复算。这些修复不代表旧的四策略控制器和全部场景简化已经替换。

```bash
python -m unittest discover -s tests -p 'test_adventure_*.py'
for test in tests/adventure-*.test.mjs; do node "$test"; done
python tools/build_review_skill_bundles.py --check
```

真实源文测试需要仓库固定提交的规则子模块。完整任务迁移、全部来源的执行适配、跨角色对照和正式成绩发布尚未完成。公开资源的代码留在本目录；私设专属实现和资料应放在不上传的 `homebrews/`。

`source_census.py` 可检查当前输入登记与公开准入目录相交的职业及子职。结果列出来源投影、缺口和解析错误，不产生通过率或成绩；只使用真实出版等级。结果目录须在源码外，并固定所用资源索引与源码指纹。

```bash
python -m strength.adventure.source_census --out /tmp/adventure-sources --workers 12 --index data/strength/local/v2.41.4-strength-1d3c266b34a63cca
```


`mountain_edition.py`运行1E正门至西厅的全员进入与撤出局部链。原NPC逐人传警、移动、关门、断绳和耗用武器库存；同伴到达必须由本人经历或实际观察获知。源门洞、身体占位、掩护、借机攻击和本人回合的闪避共同核验。题卡与原书时间线、借装和地图条件分开，三轮普通撤路不限制更快的合法移动；桥东、其他入口与未绑定资源仍为缺口，局部通过不产生正式排名。

`doomvault_edition.py`与`keyed_gates.mjs`验证2E的限定钥印、门、情报和交付链：源钥持有人付动作，实际接触的两钥复制授权；联络石、门场、原开门者和后续持钥者各自保留状态。九／十级源人物真实支付治疗与解除魔法。默认入口报告守卫战斗缺口，`controlled-fixture`须明列通路、交涉和知识分配条件，不能据此生成整题成绩。源规则与采用的解释保存在运行包中。

`giants_edition.py`执行2A原书十次挖掘加一次拔出的局部链，实际追踪千磅遗物、31名袭击者、特殊NPC与逐人撤离。移动只以可知现场规划，再逐步支付真实地形成本；新见占位不回填事前知识。原书81HP撤退、真实移动和题卡第五轮离场分开。完整火势、地图、搬运、坐骑失控及更多策略仍有缺口，正式分数为null。

`module_loot_index.py`按题卡及明确的分级章节定位卷轴、法术书等原文候选，核子模块和对象指纹。输出用于后续源审，不发放物品、不证明没有其他资源，也不推导获得概率。可用`python -m strength.adventure.module_loot_index --out /tmp/module-loot-index.json`复跑；初期分支、不同城镇与后续章节不能因为同书或同章就合并成开场库存。

[逐来源选法规则目录](loadout_rules/README.md)保存85条核心规则与43条已读扩展，核当版数量、更换事件、额外授予、成长与书目范围。其声明验证器区分非法与尚未支持；大小写不产生第二道法术，未绑定印本不按同名合并。当前通过24项声明回归、17项独立边界及8个原反例，但目录不签发Actor授予、休息回执或施法付款，全部559身份的执行覆盖仍不完整。

`bard_growth.py`为已认证的基础XPHB诗人提供初始逐级选择，沿用`party_edition.py --growth-choices`。每级独立核新增名额及最多一次旧普通位置替换，十级才开放其他三表，新增格也可选低环；最终准备必须等于该历史的最终普通列表。它生成独立的出发前构筑，不修改现有Actor历史或授予休息换备。原属性、费用和独立赠予保留；创生圣言另列始终准备，尚未绑定的付款与效果继续报告。


`module_loot_review.py`复核73条模组供应条件与328个来源指纹；`python -m strength.adventure.module_loot_review --out /tmp/module-loot-review.json`可重跑。开场、后续奖励、随机表与未重建历史分别记录，重复文字不增发物件。源审结果不签发库存或取得概率。

`item_rules.py`和`item_inventory.py`是来源目录及声明账本，始终保留`execution_bound=false`。它们核职业计划、外部奖励、物件保管、同调、充能、失效与制作预算，不替代真实人物、场景、休息或付款。未接入的状态与事件返回缺口，不能据此断定RAW禁止或贡献为零；规则解释和采用的项目条件见[配置校准记录](../../docs/work-notes/2026-12-10-loadout-and-item-calibration.md)。


`wizard_scribing.py/.mjs`接入基础XPHB法师的普通卷轴抄录：实际书／卷轴／金币共用唯一库存和Session，按原IO延续消耗；入书后仍须合法换备，仪式须能读到书。检定读取完成时的实际力竭。源码测试含27项机制边界，初始物品是明列测试条件，不代表市场或模组取得。其他场景检定修正、他人书和中断费用继续保留缺口；[回执](../../docs/work-notes/adventure-policy-evidence/wizard-scroll-execution.json)不用于排名。


`wizard_selection/`保存来源固定的法师联合选法候选与声明验证。1–17级规则、六份十级条件方案、已知供应、信息与换备分别复核；已知提前访问不被一般发行日误挡，未知路径不伪装成规则非法。它不是Actor/IO适配器，不赋予施法权，也没有携带率或默认方案权重；见[候选与限制](wizard_selection/README.md)。


共享`casting_inventory.mjs`还接受经Wizard源规则认证的本人手持法术书作法器。普通材料、昂贵／消耗材料与纯姿势成分分别处理；是否写入书中只影响书内阅读路径，不额外限制已认证的本职戏法使用法器。当前grant身份实时核对，书的收起／转交也会使旧票失效；其他独立来源不自动继承这个许可。


`wizard_growth.py`和`wizard_high_features.py/.mjs`支持经过来源认证的基础法师1–20级初始分支及高阶特性：法术精通的真实长休换选、招牌法术的独立次数与恢复，均保留当前书目、普通准备和材料条件。`rmi_source.py`／`rmi_edition.py`运行六级EFA的限定真实造物工作台；它不把声明账本当运行权限，不改旧Card。共享混队回归纳入常规测试；范围、实际回执和缺口见[校准记录](../../docs/work-notes/2026-12-10-loadout-and-item-calibration.md#十八至二十级与共享物品链)。


`bard_selection/`保存三条经原生成器认证的完整诗人成长候选；它不赋人口概率，不提供现场升级或免费重选。`warlock_cunning.py/.mjs`按实际来源绑定秘法回流，`cunning_edition.py`及`cunning_scene.mjs`提供同一人物、真实一分钟和休息回执的机制入口。成员的`cunningHistory`可明确初始使用状况；未给出时保留Unknown，自己的真实长休可以刷新。共同`party_battle`会登记已认证的能力适配器，完整战斗中的持续执行仍另核。

物件目标可用`inventory.evidenceIdentity(id)`与`Session.evidenceIdentities`引用唯一库存里的原实例；仍须把库存绑定到同一Session。该引用不建立Session位置／保管，不证明内容或收件，也不是任意场景代码的全局签发认证。`createCastingInventory`的可选纯`canSpeakAt(actorId)`回调把同钟环境限制同时接到状态投影和V成分付款；它不授予原本没有的发声能力，不替场景实现沉默术。具体测试范围见[当前校准记录](../../docs/work-notes/2026-12-10-loadout-and-item-calibration.md#唯一物件与发声环境)。


`custody_events.install(work, base)`向同源发行加入松持物掉落的规则与私有场景接口；它不创建第二库存。`physicalState`/`unconsciousState`必须来自当前真实状态，装备盾还须证明不依赖握力的固定条件。共同库存的`armorHistory`只覆盖固定初始普通护甲范围，解决其他物件变动误报法师穿甲的问题。见[字段合同](custody_events.md)。

`ammunition.install(work, base)`加入普通箭支按支计的数量付款，沿同Actor/IO/时钟并保留消耗收据。它不替攻击提交主动作，也不执行战后回收；实际场景必须正确处理最后一支箭、无箭候选和真实回收。见[数量接口](ammunition.md)。两机验证仅覆盖各自明列的机制，不升级为整题或正式评分。


`warlock_invocation_choices.py`核对完整的初始祈唤及普通戏法历史，`party_battle_edition.build`现原样转发`invocation_choices`。这与默认/旧低等级路径并存，不提供现场升级或未实现的替换过程；有序同级取得与跨来源准备边界见[接口说明](warlock_invocation_choices.md)。


3D 的开门目标以[当前十四级判据](breach_contract.mjs)和[场景说明](breach.md)为准。有效窗口内实际开门即得该项分，护持、伤害、中断和耗时单列。封口仍区分旅行与地区灾患：安全撤回后真正关闭旅行通路满足原封口子项；查明侵蚀源仍单独计，权重不变。恢复Sleeping Stone、终止地区灾患另列P2变体。当前说明见[逐题复查](../../docs/work-notes/2026-12-09-adventure-task-review.md#3d-按成员登记撤出历史2026-12-11)及`card_contracts.mjs`的`goalMapping`；旧发行题卡的相关措辞不作为新版额外条件。


`allies_edition.py`与`allies_transit.mjs`执行3C的两条限定通行路径：准备好的五名法师实际工作十分钟，或五人已死时每名队员各自按笔记施作。后者检定成败都传送，伤害不同；同一人物、物件和时钟继续。Source/本地位置/中断和未接船线见[片段说明](allies.md)。这不是完整3C或新版成绩。


`plague_edition.py`执行3B的读书、真实夜宿换备、有限物资、两处收件与个体病程/治疗。食物、药品、寿命和消耗留在唯一库存；实际治疗与既有力竭、地区灾源分开。本人窗口中的短动作与移动已接通，未指定施法路线会逐条绑定真实报价，长施法保留实际动作与专注要求。范围和仍未支持的计时组合见[片段说明](plague.md)。默认四人，独立魔莓用例不增加免费助手，仍不产生完整3B或正式分数。

## 巨人据点的出征与定位线索

`steading_edition.py`执行3A的两队真实出征、限定拦截和地图实际交付。角色按当前观察选择，许可、过门、取得和读收分别结算；同策略在另一个出口条件下可以失手。范围、实例条件与未接机制见[片段说明](steading.md)。两机复验只证明所列机制，完整3A及正式分数仍待后续。

## 冰冠的救龙与梦境返回

`icecrown_edition.py`执行4A的限定F2片段：同一四人队伍真实付款治疗，达到满HP当笔解缚，再受伤不会重新束缚；逐人在自己的回合末从梦境返回，技术预算暂停不重建先攻或资源。独立复核覆盖倒地伤害、状态与感知、施法组件、近身昏迷目标和长时续跑。来源、固定地图及未接敌方战术见[范围说明](icecrown.md)；`tools/audit_icecrown.py`提供不依赖私有审查目录的复核入口。完整4A、威胁解除与水晶交付仍待后续，未生成正式分数。

## 后续高阶任务与生命结算

- `evacuation_t5_edition.py`执行4C的限定交易、实际通行与营地接收。言语与手势各有真实通道，不能把报价或许诺当已送达；未模拟全军与两队守备。见[范围说明](evacuation_t5.md)。
- `workshop_edition.py`执行4D的单柱操作、逐灵与两室后态。卸盾须实际动作，敌方反应与主动作分开；新反制机会在效果交付前停止，明确拒用只放行这一次。完整敌回合与撤退仍未接。见[范围说明](workshop.md)。
- `outlook_edition.py`执行4E第18级的失窃后问话、个人听闻、真实休息及门户落足。火把按同一时钟燃尽，后来亲闻不增加第二项秘密；到Outlook不算抵达甲壳脊。见[范围说明](outlook.md)。
- `life_edition.py`是单独选择的正确生命父包，保留原Actor、IO与骰流，核0HP伤害、临时HP、暴击和本人死亡豁免。1D正常默认构建已采用该父包；其余场景继续逐一迁移，本地伤害所有者不能重复结算。见[调用与边界](life.md)。

来源投影在登记书中法术、奥秘及始终准备项前稳定遍历无序集合。同一输入在不同Python哈希种子下的投影一致；有意义的取得／替换顺序保持。上述入口均不产生正式新成绩。

## 延续同一次行动的任务

以下入口在已有计算包之外另建可复查的版本。每一行的链接都列出起点、路线、原书条件、项目设定和未覆盖的环节。等级、路线或队伍不同的结果要分开看。

| 任务 | 这段代码能核对的结果 |
| --- | --- |
| [2B、3E 的伤势与死亡豁免](life.md) | 实际参与停机或仪式的角色在失去意识后怎样受到伤害，谁来结算 |
| [3B 灾源](plague_cavern.md) | 补给有没有交到，调查者有没有脱离，次日是否继续传播，复生时限到了又怎样 |
| [3C 船队](allies_fleet.md) | 会面、租船、送令、两次截停和五人仪式能否赶上各自的窗口 |
| [3D 位面裂口](breach.md) | 是否按时开通、谁确实去了又回来、最后何时关闭同一条通路，另列实际护持 |
| [4A 冰冠](icecrown_finish.md) | 救龙、迎敌、领取生命水晶和交给下一位执行者；另查前室追兵 |
| [4B 履约](parley.md) | 商道实际放行、人质脱离拘押、次日仍有停战令且约定范围安全 |
| [4C 军团](evacuation_column.md) | 一千名主队成员逐人结算，先头和殿后另查；成交时的牺牲与仍欠的债分开 |
| [4D 魔像工坊](workshop_exit.md) | 反制之后的行动和余槽，普通魔像、法师本体与最后一人的退路 |
| [4E 17 级](avernus.md) | 交易和护送独角兽，实际取到第七块碎片 |
| [4E 18 级](outlook_ridge.md) | 听到玛莱娜的秘密，沿路追到甲壳脊；仅抵达岩架不算完成 |

以上仍是限定条件下的执行证据。比如 F1 有敌人穿过房门，不能据此给队伍 F2 的救龙成果。运行与依据见[本轮记录](../../docs/work-notes/2026-12-09-adventure-policy-completeness.md)。

## 比较准备、岗位和物品

- [十级换备对照](preparation_study.md)用三份法师书目、三条诗人成长路线和六名其他施法者，比较同一份请求下是否取得情报、谁收到、是否完成合法休息、换了什么、实际支付了什么。对照不设人群占比。
- [单人岗位](field.md)先冻结准备，再派给某个角色。全136个入口检查身份和题目分派。已经实现的检定、治疗和消耗可单独查，尚不能据此生成136项正式成果。
- [物品](adventure_loot.md)区分发现、拾取、保管、同调和使用。先核模组的开场和后续奖励，无模组时才采用明确的分阶段预算。职业造物另核工具、方案和付款。

## 其余路线与检查方法

- [1A 向导送回村](ambush_transport.md)检查没有担架或搬运者受伤时的替代办法。[1B 菌洞](fungi_gift.md)比较原书清障与题卡工时，另看谁在次晨接到赠礼。
- [2A 骑乘](giants_riders.md)把下坐骑后的回合接回原战斗。[2B 疯狂冠冕](machines_charm.md)给工坊增加一名可受影响的守卫，开关、钥匙和守卫各按自己的位置与时机结算。
- [1C 博物馆巡逻](museum_watch.md)、[1D 圣所后门](raid_retreat.md)、[1E 山堡撤离](mountain_return.md)分别检查接应地点、守军与村民的行动顺序、最后一名同伴能否出来。
- [2C 证据与听证](memory_hearing.md)、[2D 海湾](storm_cove.md)、[2E 地城进路](doomvault_approach.md)分别跟踪真实见闻、两件实物和后队通行。2E 可看尚在变化的分项，截止前不出整题值。
- [3A 亲自取图](steading_guide.md)保留原图与接收人；[3E 营救囚犯](ritual_escape.md)把绞盘、增援、仪式和十名囚犯放到同一时钟。
- 4E 的[19 级](reseal.md)要实际找到卡斯、得知仪式地点，另查米斯卡；[20 级](dismantle.md)默认不知道敌人有多少生命。公开 HP 的桌面另作对照。三个半位面的进度不另外占分。
- [受控题](controlled.md)分开检查独立预算和连续执行；[四个具体岗位](field_supply.md)把给付、接收与准入分开。检查每个分支是否有执行入口，不代表该题的所有办法都已实现。

### 复查报警和交付

运行 `python -m strength.adventure.route_trials 1E --work /tmp/route-1e --first 92321 --count 16`。也能指定 `3A`、`4B`，各用一个全新的输出目录。程序先固定当前包和策略指纹，再以同一组种子对照不同布置。3A 的每条路线耗时较长，单次核查可用 `--count 1`。两阶段保留原始 JSONL，结果中的 `gaps` 表示缺少判据的试验数；出现缺口便不报告整组比例。1E 只看第110秒前原四人是否已撤离，第110秒不是任务失败时刻。

另加 `--crossed` 可运行交叉对照。1E 比较三套增援时间和三种负载。3A 比较分路与同路，以及法师之手和亲手取图。即使拦截失败，到约定时刻也会继续让法师去找地图。4B 先定是否派人查验释放、派谁，再改变本人能获得的简报、夜间休息和次日警戒范围。一次演练只说明当前人物和当前决策的后果。

本轮复算分别用 `--first 786539`，以及 1E 的 `--count 32`、3A 的 `--count 1` 和 4B 的 `--count 16`。重新复查时看 `plan.json` 的题目条件和运行包、`crossed.jsonl` 的实际事件摘要及 `report.json` 的同种子对照。若某条路线有缺口，整组比例为空。此时仍可查各项已经发生的事件。

用 `python -m strength.adventure.field_checks --work /tmp/field-conditions` 复算岗位对照。治疗岗位与先攻／豁免岗位使用各自的队伍和等级，不能把它们串成同一支队伍的一天。

### 按实际等级核对身份和能力来源

在有固定版公开索引的仓库中，给 `source_census` 指定 `--per-identity --levels 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20`。同一个身份的各等级由同一进程重新生成，人物、法术与构筑均按当级重新核对。超过出版上限的等级另列。复查时，另起目录按不带 `--per-identity` 的方式选同一些身份和等级。用 `python -m strength.adventure.census_report <全等级结果目录> --independent <单例结果目录>` 检查输入、逐例指纹及汇总。旧报告、最新普查和实测效果分开保留。
