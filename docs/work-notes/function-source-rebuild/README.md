# 功能域重建验收

本次检查回答两个问题。一份新检出能否从印本重新得到固定人物、实际付款和场景结果？资料更新后，一项晚取得的能力能否在队友和替补仍按原条件行动时改变最终分项？[功能域的操作说明](../../../strength/function/README.md)给出了复跑命令和输入分类。

## 空目录实测

每个案例在独立空目录起算。程序禁止读封存数库、发布指针、旧角色包、旧评分和私设。以另一个读数步骤打开不可变父版及获准更正，直接比较确认种子下的原始达成率。[验收结果](verification.json)保留 3,504 个数值比较的范围及最大误差。每个算例实际打开哪些源文件，见[按算例列出的 1,371 个源文件及 SHA-256](opened-source-files.json.gz)。其中包含按出版许可筛选时读取的元数据；出现在文件清单中不表示该书所有投稿均入榜。

| 受评席 | 环境与条件 | 实际比较量 |
|---|---|---:|
| 3 级奇械师 | 标准，两队五日、17 岗、两组确认和三席独立题 | 942 |
| 5 级丰收领域神圣奇术 | 标准，同上；另对全队禁用银光锐语，重做完整五日和岗位 | 1,458 |
| 9 级烹饪学院 | 标准，两队五日、17 岗、两组确认和三席独立题 | 942 |
| 10 级 316 军阀 | 标准，冒险日与一个有分支的岗位，含两队和对照 | 54 |
| 6 级中土 Captain／Chieftain | 中土，冒险日与岗位 | 54 |
| 7 级驯兽师／拼接师 | 狩猎，冒险日与岗位 | 54 |

上述 3,504 个完成率的最大绝对差为 `8.89e-16` 以下。三个完整角色的两支队伍再分别导出 109 条任务计分项，合计 654 条未加权席位百分点。最大差为 `6.76e-14 pp` 以下，并且每支队伍都保留相同的 90% 功能权重。七套行动程序的 51–64 个源文件按各自清单核对。这里的完整角色重建是抽验；本轮没有从空库再次投完全部 559 个身份。

```sh
python -m strength.function.cold_prove work/function-independent data/strength/local/v2.41.4-strength-b79e12fca8d74aa8 --overlay work/funded --output work/function-proof --threads 2
```

可将第二个路径换成包含这两项更正的完整新发行，并去掉 `--overlay`。若下一版题目或印本确有变化，原数不同是有意义的结果；需检视具体人物、任务和成本，再决定发布范围。

## 丰收领域与烹饪学院

官方本职、普通替补或固定诗人选择银光锐语时，可以保存原来的已准备名单，供禁用法术后恢复。若随后在固定构筑上增加别的已准备法术，只改眼前可见的法表，会在下一次恢复旧准备时丢失新能力。这次同时核对书架允许、纸面选入、实际入场与付款。资源域的 [原生角色全查](../../../data/strength/corrections/source-preparation-audit/raw-source-scan.json.gz)、[糕点师逐级检查](../../../data/strength/corrections/source-preparation-audit/chef-entry-scan.json.gz) 和 [官方神圣新星政策检查](../../../data/strength/corrections/source-preparation-audit/official-nova-entry-check.json.gz)保留了问题边界。

具名构筑另走自己的角色入口。[15 稿、16 条路线的检查](../../../data/strength/corrections/source-preparation-audit/named-entry-check.json)覆盖 320 个实际等级，未发现持有银光锐语或因二次恢复而丢失其他已付资源的情况。

| 核对 | 丰收领域神圣奇术 | 烹饪学院 |
|---|---|---|
| 真实变化 | 5–20 级。生长季占三分之一，实际用一个普通准备位换入 Summer Winds 的占六分之一。现在银光开、关两种世界都保留这次交换。 | 6–20 级。三种专精各占三分之一。原先有整角色十二分之一的侦察/糕点师组合，在进场时丢失六级已取得的额外法术。 |
| 公开原始凭证 | [第二版中央凭证](../../../data/strength/corrections/harvest-20261204-v2/harvest-current-ready.json)，SHA-256 `de7e23f17d56d9f3e5255fdd2618ce5c8af1f6700b5477f2aaab2aa7de998976`；[关术独立题](../../../data/strength/corrections/harvest-20261204/scc-off/off-ready.json)，SHA-256 `7d0f0f61982370f87929e419e8768f7a3409ffa7b5bd3bc44ba882d940d56564`。 | [学院两种法术世界、两队的凭证](../../../data/strength/corrections/cuisine-20261204/cuisine-current-ready.json)，SHA-256 `9faa5f4a53f7ded6d1a64c27bb0c8eb42dce8b72cc95e131af35ee8278bc3f52`。 |
| 中央实测 | 320 个冒险日确认有 166 个原始结果变化，其中 88 个改变主要达成率；1,472 个岗位确认有 134 个变化。全部 704 个独立面板同值。 | 300 个冒险日确认有 200 个原始结果变化，其中 103 个改变主要达成率；1,380 个岗位确认有 28 个变化。原独立能力题早已用实选法术。 |
| 禁银光 | 校验四个准备窗、四种装备与全部实际等级；16 级份额在两个世界合计 512 次入场核对。另存三席 6,816 个独立值。 | 成套重投 300 个冒险日确认及 1,380 个岗位确认。199 个日程原始结果、106 个主要达成率及 29 个岗位确认变化。普通替补与固定诗人相对于同一禁令下的对照均逐项相同。 |

两份原始证据共同绑定父版发行 `v2.41.4-strength-b79e12fca8d74aa8`。[联合更新清单](../../../data/strength/corrections/function-paid-spells-20261204.json)的 SHA-256 为 `2367bc84c4768e9d07ff905d7d25c293d7eb3e091b1ec3ebd3897a8e150e6247`，新功能库为 `e67ed5534d9224401746282a8d1c1ffee177602436bca7e86729811e88d91fa3`。两人 T2–T4 的两个环境共 12 个评分坐标需重新合成。两个身份的 16 个阶段/环境资格起点都仍为 55。13 个基础职业、其他正式子职和 15 份独立构筑的资格与伤害分量没有因这两项实购变化而改变。[第一版丰收材料](../../../data/strength/corrections/harvest-20261204/harvest-current-ready.json)保留用于核对发现过程。

## 场景变动实例

[哨兵加固](road-scenario.json)沿用 T1 官道伏击的地图、救人时限、两辆车、可用行动与确认种子，只把该题地精的 HP 调到 24、AC 调到 16。3 级奇械师混编队的两次交付由 69.8608%、70.9045% 降至 64.7705%、66.1316%。固定诗人队由 90.8752%、90.9790% 降至 89.2151%、89.4653%。这些是整队任务成功率。条件变动不替换正式环境。

```sh
python -m strength.function.cold work/road Artificer 3 --task day.0 --scenario docs/work-notes/function-source-rebuild/road-scenario.json
```

正规化后的角色、两队参照、完整动作候选以及两台计算机上现有的约 52.82 GB 完整档案全部保留。新工作区不需要预先复制它们才能生成上述场景。
