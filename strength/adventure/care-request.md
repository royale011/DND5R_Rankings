# 治疗支援与城镇范围法术的复算

[实测与取舍](../../docs/work-notes/2026-12-23-care-request.md) · [四组交互对照](../../docs/weight-preview/aid-choices.html) · [主清单](../../docs/work-notes/care-request-20261223/evidence.json) · [居民撤离](../../docs/work-notes/long-road-20261223/evidence.json)

## 1A 的求助

[原章 H6](https://www.dndbeyond.com/sources/dnd/pbtso)给出动机、约定、对方物品。额外援助属于条件重放。对方的意愿与态度没有按团风混合。小队和叶米克可用通用语交流。沿用已接受交易、可以交谈与短暂休整的现场。

- [请求与答复](care_request.mjs)分开判断。给角色的字段仅限能否说话、双方在场、语言、合作目标、已得到的消息、现有紧急救治和本次是否已经问过。没有给出物品信息的路线只提出一般求助。对方能自行选择如何回应。只有裁定者在收到请求以后核实药品和持有人。原有交涉结果固定，新请求使用独立骰序。同一次请求不重试。
- [第一次见面](care_request_first.py)在原约已接受、实际短休结束后检查。初始队伍在地精住处核实是否有人能施放已准备的治疗法术、是否有法术位和实际可用的药水，缺少紧急治疗手段时再求助。现有配置中承担这项施法的是牧师。医疗包可稳定伤势，不能替代即时恢复生命。[返回时](care_request_runs.py)另从原始撤退和岔路口恢复。上次已经确定的说服或拒绝结果先兑现。这一组没有在第一次接触时拿过药，两组不能拼成多领一瓶的履历。
- [六秒窗口](care_request_actions.js.inc)只对应本题约定的短句与明确请求。愿意时不用掷骰，不愿意时不靠高骰强行索取。犹豫时按[影响动作](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary)，地精首领智力 10，默认 DC 15，敌对取劣势，冷淡按通常检定。选择实际能行动且游说加值最高的人。额外请求和续约的检定互不顶替。没有重新取得保证的情况下也能开口，本题不让这次请求自动恢复承诺。
- 允许携带时另用十八秒接近、交接并收好。药水重半磅，按同一实例转移，检查容量、同地、实际持有和余量。第二人按当前队形决定，持火把者先上。队首与队尾是独立对照。只肯当场治疗时，给当前受伤比例最高且能接触的人使用。没有伤员就不消耗。另查知道有药、但没有交付的情形。
- [战斗内](care_request_combat.js.inc)按[治疗药水](https://www.dndbeyond.com/sources/dnd/br-2024/equipment)支付附赠动作，恢复 2d4 + 2。要有空手、能够取物，而且必须在目标五尺内。检查本回合是否已用物品互动、附赠动作或疾走，不能穿过封闭岩角。井内没到井口的人不能替上层施救。井底只取已经抵达的同伴。需要接近时按真实剩余移动、斜格次序与已知借机攻击机会选一条可行路径。取倒地者身上事先约好的药另作宽松对照。治疗不能同时恢复临时生命。
- 井底非战斗施救主条件取同一地点六秒完成，另查需要再用一轮接近的结果。继续结算死亡豁免。目标在给药前死亡或已恢复，付时间，保留药。曾发现初次求助后物品持有链已扣除、摘要却只在第二次到访更新。修复后重新执行，逐笔比对交接、使用和最终库存。[核查](care_request_proof.py)以实际攻击、行动、先后、生命和下一次回合记录判定。没有下个回合的情况单列。
- [跌落判断](care_request_stop.py)只需首轮实际发生过上攀跌落才补跑。两种治疗条件各有 626 条，另有 208 条当场受治者自己跌落的记录。用实际临时生命、羽落术与原生伤害重新验证。若判定没有改变，要求去掉额外观察记录后与前一条一致。`six` 将原来 3 点的放弃线改成 6 点。`shadow` 保留实际伤势和治疗，仅在被治疗者跌落后按去掉实际补血量的条件判断是否继续。它只隔离决定的影响，不能用来推断未治疗时的完整战斗。
- `same` 为原先不问，`decline` 为被拒，`hostile` 为犹豫且敌对，`here` 为只当场治疗，`carry` 为愿意交药，`keep` 为交药但不用，`slow` 为井底多用一轮。折返另有 `indifferent`、`shown`、`front`、`tail`、`early`、`only`、`share`，分别看冷淡、只出示、队首、队尾、半血自用、只救眼前的人和同伴可取药。
- [合回整日](care_request_tables.py)按前次[井口选择](mouth.md)中原队形、原上攀次数、听撤令优先让路的全部出发。第一次求助从 H6 到原来回村或停止处；没有自动接上第二次返程。开局内的四个增援骰面等分，分别对齐两队。没见到叶米克、不需要帮助和未决都保留。折返沿用[另一次观察](den-reentry.md)，每条起点八次后续，按原约是否被确认分别看。三人组中原来就少一人与回来才少一人分开。后者只有四条记录，不能当作三人队通用概率。

## 2A 的施法

依据[原章](https://www.dndbeyond.com/sources/dnd/skt)第 59 页起的袭击、遗物和防守目标，沿用[已修正的挖掘与队伍](turns.md)。五级法师的两项三环法术都在实际准备列表里。保留原法术位、空手、材料包、先攻、地图和行动计划。在原魔法飞弹机会中第一次符合条件时才改用一次范围法术。原行动意图仍可见，真正扣款和效果以角色与世界记录为准。

1. [目标选择](triboar_templates.mjs)只用已看到的角色、活动、坐骑、居民威胁和障碍。按 XDMG 第 44 页，起点选格线交点，覆盖至少半格才影响该格。中心到交点不足五尺的一段向上收至整步计费。固定五尺与交替量距都检查。火球取离地五尺的起点，对站地与骑乘目标各取临近一层格心高度。独立按截面积积分核实。改变走斜格的计价不会把圆形改成正方形。催眠图纹取水平边长三十尺的正放立方体，选侧面中央为起点，不试旋转和全部高度。
2. 法师不会为获得更高成绩去读豁免、剩余生命、挖掘进度和未来结果。在可行模板里避开已经看到的同伴和本题两顶营帐，还要有通往起点的无遮挡路径。命中名单用实际在场对象复核。遇到没有实现的隐蔽友军或建筑干扰时不能照抄本次结论。本地只对现有室外道路负责，未模拟整个城镇和火势蔓延。
3. [火球术与催眠图纹](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions)按实际施法与豁免结算。火球至少有两个可见兽人或魔兽人目标，优先解除对居民的威胁。共用一次伤害骰，先锁定受影响的人、坐骑与逐人豁免，再处理伤害、免疫和落地。催眠图纹优先涉及至少一个火巨人，避开仍有骑乘关系的组合。未尝试同时控制骑手和坐骑。蛛网术已有报价记录，地形锚定、反复进入和着火尚未接入。
4. [效果](triboar_spell.js.inc)发生后，巨人失能会中断寻物专注。法师受伤按原生体质豁免决定能否继续，核验 DC 和实际骰。失能者不能行动或反应，受伤后单独解除。施法者专注中断或时间到则恢复剩余目标。考虑主动唤醒时，能看见巨人错过行动、有机会靠近的火巨人、魔兽人或兽人要花掉自己的动作，不能在远处唤醒。这里主动唤醒只检查已经相邻的合资格同伴。
5. `same` 原打法，`fire` 火球术，`pattern` 催眠图纹后维持原选敌方式，`still` 让敌人不主动唤醒，`team` 小队成员避开自己看见错过行动的目标，`focus` 在施法时指定一个能指认的巨人。[集火](triboar_focus.py)要求看到施法者和目标的同伴收到信号，目标已带走遗物或正退离时回到原判断。没有人凭主持人的骰面知道目标是否已经豁免成功。除敌人不主动唤醒组以外，都保留相同的唤醒机会。
6. [南撤对照](long_road_trials.py)只有在到达原集合点后的回合才可能改变行动。原方案已到南侧后闪避。另一组看见 120 尺内能行动的敌人后，从当时位置设额外向南 120 尺的目的地。遇近战威胁先脱离，否则疾走。没有凭抵达而移除任何居民。按[上一版标准](frontier.md)区分到达和确认脱险，保留有敌人、燃烧和安危未决。死亡原因表中 `cause` 是抵达后的第一次实际受伤来源，不是最后致死来源。
7. [核验](triboar_proof.py)分别重建起点、射程、格子、移动支付、命中名单、先攻时点、集中目标、法术位、伤害骰、友军和专注。固定五尺内部出现可复现距离、移动或形状矛盾，并且交替组全量通过才整批回退。两组都错就隔离。数字反向、未决或两种合法走法的不同后果不能当作距离错误。原始 1A 和 2A 均沿用这一约定。来路情报、保物、居民和队员安危单列，不能用其中一列替代整日得分。

## 从实测包复算

按[侦察](scout.md)、[岔路口](den-reentry.md)、[急救时机](turns.md)恢复各自的目录。下文的 `$u` 是侦察原始目录，`$seed` 是岔路口说明中的 `$j/final`，`$prior` 是岔路口说明中的 `$out`，`$town` 是急救时机说明中的 `$w/town`。各工作目录都放在同步盘外。只用物理核心，每核心一个线程，`$n` 不超过可用核心数或 16。不要用旧工作目录覆盖新输入。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export DND5R_SOURCE_ONLY_ROSTER=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
w=$(mktemp -d /tmp/5r-aid-XXXXXXXX)
python -B -m strength.adventure.care_request_first "$u" "$w/main" "$n"
python -B -m strength.adventure.care_request_runs "$seed" "$prior" "$w/return" "$n"
python -B -m strength.adventure.care_request_check "$u" "$seed" "$prior" "$w/main" first
python -B -m strength.adventure.care_request_check "$u" "$seed" "$prior" "$w/return" later
python -B -m strength.adventure.care_request_stop "$w/main" "$w/cross" "$n"
python -B -m strength.adventure.triboar_trials "$town" "$w/streets" "$n"
python -B -m strength.adventure.triboar_focus "$town" "$w/streets" "$w/focus" "$n"
python -B -m strength.adventure.triboar_proof "$town" "$w/streets"
python -B -m strength.adventure.triboar_proof "$town" "$w/streets" "$w/focus"
python -B -m strength.adventure.care_request_report "$w" "$w/public"
python -B -m strength.adventure.replay_csv docs/work-notes/care-request-20261223 "$w/public"
python -B -m strength.adventure.long_road_trials "$town" "$w/streets" "$w/south" "$n"
python -B -m strength.adventure.long_road_report "$town" "$w/streets" "$w/south" "$w/evac"
python -B -m strength.adventure.replay_csv docs/work-notes/long-road-20261223 "$w/evac"
python -B -m unittest -v test_care_request
node tests/adventure-care-request.test.mjs
python -B -m strength.aid_choices
```

NERO-FLOW 非同步缓存 `20261223-support` 下有 `visits.tar.zst` 和 `south.tar.zst`，共同使用 `SHA256SUMS`。校验后解开到同一新目录，可以跳过五个批量运行入口和南撤的运行入口。仍须运行两次 `care_request_check`、两次 `triboar_proof`、两份报告和两次逐表比较。本轮两套环境都从同一批现场记录开始，不能算两份独立随机样本。
