# 进龙巢后还差哪一步

[现场判断和结果](../../docs/work-notes/2026-12-17-recognition.md) · [原始回放与汇总](../../docs/work-notes/adventure-policy-evidence/recognition-20261217/) · [上一轮的起点](rendezvous.md)

## 比较口径

沿用 10 级 2D 的火场、冒险日时钟和两种四人队。量距在开场前固定，另一把尺把同样的开场从头再跑。每种队伍、量距、角色和准备方式各有原样本、复核样本各 64 场。两个批次只换开场，不能据此断言结论能推广到另一张地图。职业分、权重和生存权重均未改动。

[辨认条件](recognition_rule.mjs)只接收这名观察者能看到的物品、已获得的描述和样品。宝石露在外面但须仔细比对时，用一个主要动作，不另造难度。明确可一眼认出时，验过实物、说明和当场视线才免去比对。发现隐藏物另行搜索。当前没有测埋藏深度、翻动金堆的噪声、物品鉴定或临时改变陈设。引用旧记录时，旧名 search 表示花动作比对可见物，不能据此说已做了察觉检定。

## 固定诗人队

[开场核对](recognition_sources.py)优先读取已修正接应位置的回放，覆盖实际发生干预的开场，再保留此前的常规组、未进入冲突者和诗人自行侦察的替补。先逐条对上上一轮的交付结果，再确定哪些队伍抵达了 B13。每把尺有 512 条本职或子职路线和 128 条替补路线。两把尺合计 519 次抵达，均以到场为准，不按是否存活、拿到或送回筛选。未抵达者全部留在分母，后续伤亡与法术位留空。

[新回放](recognition_trials.py)保留法师之手加花动作比对的已验原记录，补上法师之手加直接认出、步行加花动作、步行加直接认出。三组新回放逐条核对原先的队伍、前半天和传送，忽略程序版本字段。手是否能取物、何时把宝石送到身边和是否被看到分别核查。向导在隐形期间步行也须处理盲视、声音、实际通路、互动和返程。

[复核](recognition_audit.py)区分龙看见法师之手抓到宝石和只察觉有人走出掩体。[再入检查](recognition_guard.py)按目击、行动顺序和实际持有者处理。龙还没动、两人就撤回时，龙不会自动看见全掩护内的人。对方退去后龙守住来人的方向，也可能亲自拿起宝石，两种情况须分别举证。替补诗人撤回后只剩一个足够高的法术位时，不凭空补出一趟往返。

- fixed.csv 按独立开场记录四种任务流程。firstAction 是比对完毕后的首次取物尝试时刻。finish 是这条分支的结算时刻。down、dead 为到过 B13 的队伍在结算时生命值为零、死亡的人次，两者可能重叠。fourth、fifth 是诗人剩余的四环、五环法术位。
- pairs.csv 按开场把同一位替补与四条角色路线分别配对。fixed-groups.csv 按 64 场汇总。替补一共只跑过每把尺 128 个独立开场，不能把四次配对说成四份独立样本。
- 两名队友都能接手时，用全队实际交付差。对同一条路线的两种辨认裁定不做加权。未检查的策略不能按失败推算职业强弱。

## 混合队

[送件复核](recognition_report.py)从上轮修正过大型追击者通行问题的回放开始，复核进入 B13 前的 82 次停止，再对抵达的 650 条分别实跑以下两条。对照都花动作核对宝石。两项改动各自与旧爪取比较，不假设两项叠加。

1. [爪取并按已受伤害判断](recognition_damage.mjs)。记录这轮行动结束到队友或敌人行动完毕之间，自己的生命值与临时生命值合计减少了多少。与原来只统计孢子的记录取较大值，不能把同一轮孢子加两次。依旧等临时生命耗尽才考虑再次变形。只剩一次时，既往最重的一轮已足以使自己倒下才动用。仅改变再次变形的决定，求援与掉头条件维持原样。
2. [落地恢复人形](recognition_hands.py)。出发时为返程留一次荒野形态。花移动降落，花附赠动作变回人形，实际拿起并收好。不能在同一回合里再花第二个附赠动作变回猫头鹰。以当时的形态应对期间的攻击，重获临时生命值时不能叠加。握在手里倒下时可能掉落。已经收好的宝石可以留在失去行动能力的携带者身上，仍要带到目的地装回才得交付。没有假定所有物品都能用爪子操作。

[动作与资源核查](recognition_carry.py)重算每次动作、相邻格、飞行、形态、吐息、豁免、血量、保管与装回。hands.csv 保留混合队的四条职业路线，hands-groups.csv 按 64 场汇总。owl_ 开头的是旧爪取，aware_ 是补入实际伤害后的爪取，未加前缀的取物字段是恢复人形。gained、lost 按同一开场相对旧爪取单列。handsOverAware、awareOverHands 只对比两条新路线。shapeUses 包括本次出发后所有变形。相同辨认要求下向导和护卫的原结果在[替补对照](../../docs/work-notes/adventure-policy-evidence/courier-20261217/paired.csv)。本次没有给替补添加队中不存在的手段。

## 重建

核验已提交的记录需要仓库及固定版本的规则数据。第一条命令校验历次来源、各次请求和答复、数据块、逐场与汇总。无需访问运行机器或重新启动节点程序。

```bash
python -B -m strength.adventure.recognition_report
node --test-reporter=tap tests/adventure-recognition.test.mjs
```

要重新实跑，先按[接应与交付](rendezvous.md)和[海湾侦察](tabletop.md)生成 corner、clearance 和 bard 三个程序目录，分别用同名小写变量给出绝对路径。work 是仓库和同步目录以外的新目录。每次最多使用机器可用的物理核心数，程序对已有分片重新校验，不能接续已封存的目录。

```bash
python -B -m strength.adventure.recognition_trials "$corner" "$bard" "$work/trial" --workers 8
python -B -m strength.adventure.recognition_hands "$clearance" "$work/hands" --workers 8
python -B -m strength.adventure.recognition_hands "$clearance" "$work/damage" --damage --workers 8
python -B -m strength.adventure.recognition_report --generate "$work" "$work/publish"
diff -qr "$work/publish" docs/work-notes/adventure-policy-evidence/recognition-20261217
```
