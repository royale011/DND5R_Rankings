# 重建逐级选择，复查送件与换备

这组程序读正式版名册和规则索引，输出独立的试验记录。正式评测和榜单继续使用原发行。[结果和适用范围](../../docs/work-notes/2026-12-12-adventure-coverage.md)另列。

## 先看输出代表什么

| 程序 | 能回答的问题 | 不能从这里推出的结论 |
|---|---|---|
| [named_selection](named_selection.md) | 具名构筑每级取得了什么，哪项选择能追到原稿 | 兼职角色已在所有场景中支付或用过这些资源 |
| [grant_audit 和 grant_terms](grant_audit.md) | 印本正文、选择分支和旧程序的授法有何差异 | 程序已穷举所有旧译名、条件和选项 |
| [known_proof](known_proof.md)、[feat_evidence](feat_evidence.md)、[pact_origins](pact_origins.md) | 旧卡的同名法术有哪些来源可证，哪些仍缺选择史 | 有一条取得途径就能免槽、免材料或额外使用 |
| [wizard_rebuild](wizard_rebuild.py) | 逐级还原三种法师印本，列出每级名额和实际书目 | 书里所有法术都已准备，或该角色可直接用所有专用能力 |
| [wizard_replay](wizard_replay.py) 与 [oath_replay](oath_replay.md) | 亲自行动、交接、传话、休息后实际改变了什么 | 其他子职、其他印本或不同任务有相同成功率 |
| [study_baseline](study_baseline.py) 与 [study_sensitivity](study_sensitivity.py) | 同一张登记单、同一道路上，调查检定和行动方式各起什么作用 | 只走这条路线就是角色的全部能力 |
| [expanded_courier](expanded_courier.py) 与 [party_expansion](party_expansion.md) | 原队伍扩员是否影响已有付费和交付，新增角色能否亲自完成相同任务 | 送件可以替代整日参照席、完整战斗、其他恢复或特殊动作 |

## 法师的实际选择

使用 [wizard_course](wizard_course.py) 先确定不依赖场景的成长计划，再用 [book_history](book_history.py) 逐级独立核验。保留混合卡和侦察卡，以及是否投入出版物选项的原始构筑权重。起始六道法术，以后每级两道。侦察卡在 2 级取得 Silvery Barbs，使用原定的羽落术位置。在原有的投入分支上，从 3 级起至多为出版选项留一个研究名额，9 级起至多两个。这个上限来自原构筑策略，不是法师规则。

每笔投入只能替换当级新取得的一道法术。优先保留原准备顺序和原定的高等级法术精通、招牌法术。已取得的保留在书中，不再根据下一道题、下一级的偏好或之后能买到的卷轴改写。第一次入书前核对法术版本、适用法表、环阶和当级名额。没有可核依据的候选留在拒绝记录。飞弹魔法使免费入书、有限次数的免槽施放和普通准备分开记录。发明学派的随机表不提供常备法术。塑能专家另查原来的专长投入。

`selection(identity, level, decision, related=False, window=0, stock=0)` 返回一条实际选择、历史选项地址和新版开场。`decision` 是原生成器合并相同成品前的分支序号。两条不同投入史可以指向同一个旧选项。验证时须逐项对回历史权重，不能用支数直接代表玩家采用率。书目复查覆盖 3 至 20 级，并逐级追到 1、2 级的本职选择。收货站只接普通专长配置的三个子职、两张卡、两种投入条件，在四个等级各与一个本职法师对照。执行权限只开放经过核准的场景法术。这里不模拟新卷轴抄录、自由替换专长或子职的全部免槽用途。

## 重放步骤

在有完整公开资料的仓库根目录使用 Bash。以下示例用八个物理核，实际可按机器调整。每次选择新的外部工作目录。索引由当前固定公开发行的规则分片恢复，不能混入之前评测的开场缓存。

```bash
work=$(mktemp -d)
index="$work/rules"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1
export DND5R_SOURCE_ONLY_ROSTER=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
mkdir "$work/qa"
python -B -c 'from pathlib import Path; import sys; from strength.release import hydrate; hydrate(patterns=("resource-manifest.json","resource-index.sqlite3","public-scope.csv"), destination=Path(sys.argv[1]), deep=True)' "$index"
python -m strength.adventure.source_census --index "$index" --out "$work/sources" --levels {1..20} --per-identity --workers 8 --lineage
python -m strength.adventure.known_batch --census "$work/sources" --index "$index" --work "$work/known" --workers 8
for kind in feat pact; do
  python -m strength.adventure.grant_survey --census "$work/sources" --kind "$kind" --work "$work/$kind"
done
python -m strength.adventure.origin_rollup --census "$work/sources" --known "$work/known" --feat "$work/feat" --pact "$work/pact" --out "$work/origins.json"
python -m strength.adventure.grant_audit --out "$work/grant-audit.json"
python -m strength.adventure.grant_terms --out "$work/grant-terms.json"
python -m strength.adventure.named_selection --out "$work/named.json"
python -m strength.adventure.wizard_rebuild --work "$work/books"
```

旧名册里的专长和祈唤旁证按完整原输入、身份、等级、组、组内位置和原卡指纹配对。同一个选项中的同一道法术只数一次。若程序更正了取得位置或原始选择，另发新记录，不能直接用新卡去填旧表。普查时按身份逐个进程执行。神圣奇术的生效规则来自项目采用的中文标题，另查对应领域原件与 UA 原件；不把标题当作 JSON Pointer，也不直接授予牧师的全部准备。

```bash
for lv in 3 7 11 17; do
  python -m strength.adventure.study_baseline --level "$lv" --index "$index" --census "$work/sources" --work "$work/study-final-$lv"
  python -m strength.adventure.expanded_courier --level "$lv" --study "$work/study-final-$lv" --work "$work/extra-$lv"
  PYTHONHASHSEED=0 python -m strength.adventure.wizard_replay --level "$lv" --work "$work/w-relay-$lv"
done
python -m strength.adventure.oath_replay --work "$work/oath" --replay > "$work/qa/oath-demo.log"
python -m strength.adventure.study_sensitivity --root "$work" --out "$work/sensitivity.json"
python -m strength.adventure.coverage_report --root "$work" --out "$work/coverage"
```

完整的行动与来源记录留在外部运行目录。公开表保留选择位置、计数、结果和可比较的指纹。重新核对时先看人物和规则输入，再看实物、法术位、检定和接收者。增加测试或改变程序文件会改变运行包指纹，不能只比最终次数。

## 送件对照怎样算

每个普通身份用开场窗口、通常装备、第一组的第一份选择。具名构筑按原稿分支分别进场。两个支援席都固定。三次对照都要由本人耗一张纸、作智力（调查）检定、请保管员交出被认出的原件、走完 300 尺并在关站前交给镇上接收者。走路组用原来的旅行流程。疾走组每轮单独结算，选择疾走就花本轮主动作，额外距离按当时速度计算。余下路程用正常移动能走完时不再花动作。路上没有战斗、追逐或困难地形。角色的其他本领没有在这个共同任务中开放。

同一人的三组检定使用同一初始骰序，并核对每次掷骰和总值。单骰有 `m` 个失败面时，普通检定成功概率为 `1 − m/20`，优势为 `1 − (m/20)²`。先应用保底，再加调整值。检定成功后还须核签收时间。普通移动时四个交接相关动作共 24 秒，另加 `6 × ceil(300 / 速度)` 秒。这个公式只复核当前布置的事件结果。再次换地图、允许在其他行动时移动或加入打断时，需要重新核对实际动作。
