# 2E　毒云、反制与分散站位

[读者复盘](../../docs/work-notes/2026-12-25-cloud.md) · [逐次观察](../../docs/weight-preview/cloud.html) · [上一轮](friendly.md) · [本次文件与来源校验值](../../docs/work-notes/cloud-20261225/evidence.json)

## 复核已有记录

在固定版本的规则资料和原有 2E 证据都可用时，从仓库根目录运行。

```bash
python -B -m strength.adventure.cloud_report
python -B -m strength.cloud_choices
python -B -m unittest discover -s tests -p 'test_adventure_cloud.py' -v
python -B tools/build_review_skill_bundles.py --check
```

## 从空目录重跑

可重建文件仅写到同步目录外。可以把下面的 8 换成可用物理核心数，最多 16。先运行第一组，其余各组才有可核实的筛选依据。每组只复用请求、程序、驱动和回执相符的记录。若更改执行器，请使用新的外部目录。

```bash
set -eu
work=$(mktemp -d /tmp/5r-cloud-XXXXXXXX)
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python -B -m strength.adventure.cloud_report --cold "$work/native"
for run in trial return custody flanks aid features
do
  python -B -m strength.adventure.cloud_"$run" "$work/native" 8
done
python -B -m strength.adventure.cloud_report "$work/native" "$work/summary"
python -B -m strength.adventure.cloud_report "$work/summary"
python -B -m strength.cloud_choices "$work/page.html"
cmp "$work/page.html" docs/weight-preview/cloud.html
```

## 怎样分组

保留前一轮九级第 12 场的队伍、短休、备法、库存和警戒。只取 64 次战斗中确实出现借体施法的 32 次。第一批 7 次，后加 25 次。两套量距独立重放。所有结果都从第一间房间开始执行，逐项核对第 14,436 秒前的行动。子职特性只从接管时启用，不能代替从建卡开始的整日比较。

| 程序 | 回放数 | 可回答的问题 |
| --- | ---: | --- |
| [毒云与反制](cloud_trial.py) | 428 | 基础队伍的两处落点各 64 条。中央落点加 3 项能力共 192 条。另 108 条只在达到触发条件时改变行动 |
| [求援与死亡豁免](cloud_return.py) | 112 | 14 次实际起雾的开场，中央死云和东侧火球，原有与独立的死亡豁免，两种量距 |
| [守候与持钥顺序](cloud_custody.py) | 16 | 只重放还有稳定伤员未能出发或有队员被留在门前的情况。旧结果列为对照 |
| [分散与急救](cloud_flanks.py) | 40 | 4 次真的施放五环解除魔法，各 5 种走法与敌方选择，两种量距 |
| [急救成功](cloud_aid.py) | 24 | 上一项中 3 种分工出现急救。保留原有掷骰消耗，仅把这次医疗检定调整到通过的下限 |
| [子职能力与后援交付](cloud_features.py) | 168 | 同一批 14 次，3 项能力、2 种死亡豁免和 2 套量距。若加入能力后没起雾，仍须保留结果 |

合计 788 条原生回放。六组共用五份不同的执行包。所有分组均为条件对照，不相加成独立样本。只在未触发备选决策时复用同一条基准记录。例如有进攻意图却没有下一名能出手的武士时，是否利用刚才看到的位置不影响选择。表内 `run` 列区分实际另跑与直接沿用。四个真实施法样本上追加的急救分支不属于盲测。

## 视线怎样核对

- [庭院规则](cloud_field.js.inc)以房间内的局部格子细化同一位置。人物仍在原来的庭院，钥印和物品仍归持有者。进入庭院、离开、阅读和过门继续由原程序管理。没有用新的格子穿门或取得任何物品。
- 沿用上一轮的格线交点、半格覆盖与高度约定。毒云半径 20 尺，原点离地 5 尺，按 2.5 尺的水平截面核实覆盖。西口施法者在局部坐标 (−30, 0)，中央和东侧分别选择 (2.5, 2.5) 与 (17.5, 2.5)。位移按网格向东。没有为原图指定唯一的站位或风向。
- 目标与观察者之间只要视线穿过不透明的雾，就不能看见对方。不能用攻击者还能听到敌人来证明能看到动作。实际施法前，先按武士感官查视线、反应、成分、射程、备法和空手，再检查实际付款。没有让新形成的雾阻断自己的施法窗口。
- 瓦尔维持一份专注。以最先成功施法的武士原有行动时点代表瓦尔的每轮推进，同轮其他武士不推进毒云。传导者被压制或死亡不会凭空解除已经成立的效果。毒云移到交锋范围以东后退出本段追踪，记作离开局部场地。没有声称法术因此结束。到后续查书和返程时，最长持续时间已经过去。
- 云团成形时共用一次 5d8，各人分别作体质豁免。之后每个生物每回合至多一次，分别核对进入、扫入和回合末的条件。现有路径从雾内向外走，没有重新踏入或被云团从外扫入的人。若以后出现新路径，须另加进入和过境验证。本轮不推断那些情况下的结果。
- 同一轮没有任何队员移动时，瓦尔可沿用刚才看到的安全落点。后续施法不读雾内实时坐标。策略没有为所有可能的盲射、追声猜格、主动弃专注、移动施法者或风力驱散寻找最优解。没有看清对手时保留防御和有限等待，不能把看不见当作已经打赢。
- [队伍决策](cloud_response.js.inc)按可用动作、公开观察和事前选定的方向逐步移动，离开浓雾就停。只在离开触及时对手看不见，或仍保持在近战范围内的路线中移动。移动过后不能稳定瞄准。必要时实际接近伤员，再付动作检查或施救。不能立即会合时记录分离。没有免费搬运、复活或补给。

## 验收边界

[独立检查](cloud_check.py)核对可见性、实际借用动作、法术位、伤害、死亡豁免、逐步位移、先后顺序与交付。两套量距分别把所有落点和实际路径送入[整批量距检查](grid_policy.py)。主尺发现内部冲突时隔离整批，只有备用尺完整通过才改用备用尺。两套都矛盾就停下核查。斜走的真实费用不同不会自动触发切换。

[重建报告](cloud_report.py)从[压缩回放](../../docs/work-notes/cloud-20261225/cloud.jsonl.xz)重建[统计表](cloud_tables.py)，原始回执仍记录每名队员的终态。起身和未记录死亡均不等于确认脱险。过门、清除巡逻、求援、全队失能、两名后援实际通行和两座黑门均破坏分列。任何失败、失联和未决路线不授予未完成的成果。分母保留，不能据此推断最终失败概率。

## 第二座门的接手补测

[另 96 条回执](../../docs/work-notes/cloud-gates-20261225/evidence.json)只追踪已到达第二座门但持钥者倒下，钥印可取，且有人能行动的三处条件。每处都有两种死亡豁免与两种量距。[原程序](cloud_brief.py)比较有无提前交代。两个听众各占用 6 秒。出现过门位置冲突时，原记录停在新旧通路重叠，绝不据此说后援不能通过。

[通路复核](cloud_passage.py)保留旧连接时，让后援持钥者先反向穿过，在落地端压下力场，再让同伴通过。开门者死亡即关闭的对照则按原有方式重新开门。两组都要核实当前持钥人、通行权限、交接、真实抵达和钥印仍在手。通过的人不能自动获得破坏黑门所需的信息。

[成功分支](cloud_success.py)在实际交代过的情况下，令游荡者第一枚奥秘骰为 13，代表单次成功的 13 至 20。这一分支证明完成的可行性，不能替换原骰。按[原有的失败后停手规则](sentinel_gate.py)另算三人各自在当前生命下的首次连续尝试，含成功、倒下、仍清醒而停手三种结果。精确值只到第一次停下为止。

在上面的外部目录中复算补充文件。后验比较单独保留，不改最初失败的骰序。三处样本中的交付次数不加进上一节的统计分母。

```bash
for run in brief passage success
do
  python -B -m strength.adventure.cloud_"$run" "$work/native" 8
done
python -B -m strength.adventure.cloud_gate_report "$work/native" "$work/gates"
python -B -m strength.adventure.cloud_gate_report "$work/gates"
python -B -m unittest discover -s tests -p 'test_adventure_cloud_gates.py' -v
```
