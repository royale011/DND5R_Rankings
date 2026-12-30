# 从开门到装回两颗宝石

> 后续的[地图复核](dens.md)发现秘法眼接近入口的最后一段会擦过石柱。新试验已改道，重放 979 条记录。这里保留初版数据供复算。

> [接触后的续跑](perch.md)已保留宝石落地、交战和实际撤离。下文的接触次数是继续重放的起点，不能当成任务失败次数。

[本次结论和原书依据](../../docs/work-notes/2026-12-15-treasury.md) · [上游西门程序](cove-watch.md) · [方格距离与回退](grid.md)

## 从同一开场换条件

第一批沿用西门试验的 32 个开场，第二批预先固定另 32 个。保留两种量距、法师和普通替补、两队各自的护卫、诗人和向导。这里的队伍只有固定诗人队这一种组成。使用旧席位编号时，诗人为 `warlock`，向导为 `rogue`，护卫为 `cleric`，评测位为 `wizard`。演员身份、法术、动作和资源按实际人物核验。

| 怎样复核 | 重放行数 | 查看哪份证据 |
| --- | ---: | --- |
| 原先的西门路段保留到达后对照，两个量尺都隔离 | 4,000 | [原线](../../docs/work-notes/adventure-policy-evidence/treasury-reference-20261215/summary.json) |
| 改走木板下方，核对 B1、B2 和 B6 的声音、光照及行动 | 4,000 | [逐回合](../../docs/work-notes/adventure-policy-evidence/treasury-20261215/turns.csv) |
| 提前一英里施法，检查实际路程和持续时间 | 512 | [行程](../../docs/work-notes/adventure-policy-evidence/treasury-trail-20261215/travel.csv) |
| 从向导走过的西门指路，实际施法观察、传话和移动 | 768 | [施法](../../docs/work-notes/adventure-policy-evidence/treasury-eyes-20261215/cases.csv) |
| 只在实到的 44 和 45 场中，分别比较十种现场条件 | 890 | [取物和回村](../../docs/work-notes/adventure-policy-evidence/treasury-delivery-20261215/cases.csv) |
| 额外向东挪一格，检查开始接触的动作 | 89 | [同一开场](../../docs/work-notes/adventure-policy-evidence/treasury-boundary-20261215/pairs.csv) |

[查看条件](treasury_trials.py)在开门信号处判断是否需要重放。某一量尺触发时，两种都重放。无触发时沿用同一开场，不另算一次试验。`stay` 留守，`walk` 步行绕桶，`dash` 疾走绕桶，`low` 疾走翻低桶，`clear` 不计桶，`step` 步行翻低桶，`late` 晚一轮，`hold` 向导选择等候，`pair` 与 `wide` 分别按翻桶和绕桶另派人守出口。只有听到两次动静的本人能动身。守卫到门口后尚须有动作、可用感官和成功检定。向导只能看到当前位置允许看到的阻挡者。看[寻路](treasury_floor.mjs)、[查探](treasury_response.mjs)与[独立复算](treasury_audit.py)。

[眼的轨迹](treasury_track.mjs)先经过洞口再开始累加，记录到北端后回落 5 尺。走过的外段不能在传话时多加一次。闭门、看到眼后反应未定、遗漏一步和洞口施法分别保留。录像里看得见某一步，不能替角色填上漏记的数据。落点核验包括实际地图坐标。不能用地点名相同替代位置一致。

[带回两颗](treasury_carry.py)沿用实到的队员和资源。核验原先行动不变，只允许诗人多花一次当面认物的动作，后续动作编号相应顺延。`old` 为旧识别条件，`entry` 为落地时暴露，`pace` 和 `inner` 分别是有遮挡时向导步行和诗人施法。`walk` 和 `hand` 把遮挡限于入口，另用 `lip` 和 `back` 调整黑龙在岩台上的位置。入口以东相邻一格是向导的落点。半途触发接触就停在实际位置。护卫和向导各带一颗离开、分别安装。原作的返程按平安无事处理，测试沿用瘴霾尚在、黑龙存活、单程 8,400 秒的条件。

[独立检查](treasury_account.py)核对起点、实际占格、回合内连续移动、感知、施法、持有人、截止时间和安装动作。公布的后段只保存新增记录。重建之后，完整记录须和原始批次的摘要逐一相等。[相邻格复核](treasury_boundary.py)沿用同一执行程序，只改黑龙横坐标。位置按公开玩家图的 5 尺方格人工选取，另用原图区域边界检查是否仍在 B13。区域边界不能证明某格有全掩护或宝石一定在这里。

## 复算

在仓库根目录按[西门复算](cove-watch.md#表格与复算)准备好同步目录外的 `$lab/door`。使用已初始化的原版和中文规则资源。直接运行以下命令可核验公开证据，不需要旧机器上的临时仓库。

```sh
python -B -m unittest discover -s tests -p test_adventure_treasury.py -v
node --test-reporter=tap tests/adventure-treasury.test.mjs
```

完整重跑可按下列顺序执行。示例用 8 个物理核心。每次选择新目录，不覆盖已封存的记录。

```sh
set -eu
run=$(mktemp -d /tmp/dnd5r-treasury.XXXXXXXX)
base=docs/work-notes/adventure-policy-evidence
python -B -m strength.adventure.treasury_trials "$lab/door" "$run/old" --workers 8
python -B -m strength.adventure.treasury_report --generate "$run/old" "$run/reference" --reference
diff -qr "$run/reference" "$base/treasury-reference-20261215"
python -B -m strength.adventure.treasury_basin "$lab/door" "$run/basin" --workers 8
python -B -m strength.adventure.treasury_report --generate "$run/basin" "$run/current"
diff -qr "$run/current" "$base/treasury-20261215"
python -B -m strength.adventure.treasury_trail "$lab/door" "$run/voice" --workers 8
python -B -m strength.adventure.treasury_voice --generate "$run/voice" "$run/trail"
diff -qr "$run/trail" "$base/treasury-trail-20261215"
python -B -m strength.adventure.treasury_survey "$lab/door" "$run/eyes" --workers 8
python -B -m strength.adventure.treasury_eyes_report --generate "$run/eyes" "$run/observed"
diff -qr "$run/observed" "$base/treasury-eyes-20261215"
python -B -m strength.adventure.treasury_carry "$run/eyes" "$run/carry" --workers 8
python -B -m strength.adventure.treasury_delivery --generate "$run/carry" "$run/gems"
diff -qr "$run/gems" "$base/treasury-delivery-20261215"
python -B -m strength.adventure.treasury_boundary --run "$run/carry" "$run/edge" --workers 8
python -B -m strength.adventure.treasury_boundary --generate "$run/edge" "$run/check"
diff -qr "$run/check" "$base/treasury-boundary-20261215"
```

一条完整行程曾超过执行器的输出上限 24 字节。[无损传输](treasury_transport.py)在工作进程内压缩并核验完整性。截断、拼接、错组和少行都不能通过。原先两种量距共用的错误路线和龙巢坐标曾让门口事件与实地通路脱节。重放只接受新连接的实际坐标、独立核准的移动轨迹和一致的持有记录。
