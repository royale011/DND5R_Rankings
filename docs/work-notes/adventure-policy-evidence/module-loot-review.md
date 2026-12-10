# 模组法术文本供给源审（2026-12-10）

初版补完既有 44 个词法候选、13 个 bare-scroll 区块的逐条分类，并核对所选章节的物品表引用与模组/章节开场资源，得到 71 条记录和 318 个源对象指纹。2026-12-11 有限补核 3A 普通资源与地图后，现为 **73 条供给或排除记录、23 个开场/阶段说明、328 个源对象指纹**，覆盖 20 题的 23 个来源分支。它们只是供给证据与候选，没有给角色发放物品，没有计算取得频率、成功率或评分。

项目基线为 `2c653b1855ae749b25608cd1ff5315df86d1d25c`；公开源 gitlink 为 `59e39dfbedd660ddaa044eed05972fe52c1b1f0c`。没有读取或修改私人 homebrew，没有修改人物物种、正式评级、权重、DPR、共享执行器或既有发行包。既有 `module_loot_index.py` 保留；新增 `module_loot_review.py` 是其后的源审校验层。

## 可复核记录

[module-loot-reviewed.json](module-loot-reviewed.json) 是完整记录。每条同时保存位置、阶段关系、印本文字说明的取得条件、数量/重复关系、未绑定事项和源指纹。`sourceRefs` 以文件路径和 JSON Pointer 定位，分别核 document SHA 与规范化对象 SHA。原候选的 `lexicalCoverage` 全部保留；重扫所有 bare-scroll 文本得到 18 处，其中原清单的 13 处全部覆盖，另外 5 处属于已审内容的交叉提及，不新增库存。

`objects.physicalCount` 是印本描述的物件池数量，不是人物已取得数量。重复描述通过 `quantityAccountedBy` 指向同一物件池；别人的使用、任务邀请和奖励承诺不创建第二份物件。全部记录保持 `acquired: null`、`executionBound: false`、`rankingEligible: false`。原文举出的搜索、开锁、俘虏交易等方法保留，但没有把这些例子改成排他的许可清单，也没有凭房间/Boss 名称强加“必须先杀死”。

| 范围 | 已审结果与阶段边界 |
|---|---|
| 1E | Foundry 42 的 Web/Spider Climb 两卷；49 的四卷及可选额外添加。都不是 Mountain Door 开场装备。49 的过去召唤行为不再生成卷轴。 |
| 2A | Goldenfields 的 Zira 人情卷轴与 Triboar 后 Darathra/Everlund 的六卷分开；五条随机表奖励/藏品路径按城镇、旅行、交付区分。 |
| 2B | Kavoda 接受护送时献出 Magic Weapon 卷轴，不能改成护送完成才发。Ignus 已用 Arcane Lock 不当现存卷轴。 |
| 2E | 十个区块逐条列出；固定 NPC 库存、随机 Red Wizard 库存与可选回程卷轴分开。Tome of the Stilled Tongue 的空白页不是完整 Wizard 法术表；Lahnis 的特殊仪式也不是普通法术卷。 |
| 3A | 九个词法区块全在后续 Frost/Fire。Hill 的开场普通供给、四张用途不同的地图与军令另列；见下文有限补核。单卷七个 cleric 法术保留为一件；三环/四环 Cure Wounds 保留升环，不拆件、不自动改印本。 |
| 3C / 4B | Thrul 的每 PC 一卷 True Seeing 是 Veiled Tower 任务帮助，不能自动前置给 Pirates。NPC 通讯施卷与卧室库存可能涉及同一实例，仍留时点缺口。Scarlet Spellbook 没有给出已有法术清单。F14 改装 Disintegrate、后续屏障使用与奖励提议不重复计数。 |
| 4D | Room 2 解谜后显现的一本书只计一次；24 的夺书历史不证明现存库存，二十剂 Time Stop 药液是另一类资源；33 的九本只覆盖原 PHB 的 Wizard 1–9 环表，扩展需 DM 实际添加。前 22 层未重建。 |
| 4E-19 | Y5 两卷 Glyph of Warding 保留俘虏换命路线；F3 尸体上一卷 Seeming，不要求先杀在别处也可能出现的 Kas。其他级分支不自动继承这些物品。 |

## 词法检索之外的供给

**3A 的普通开场资源有直接依据。** 赞助人提供所需标准荒野／地城探索装备，每名队员一匹最好可得的马，有向导可提供帮助，另给当前 Steading 精确位置图；角色已到附近隐蔽营洞，携数周补给。品名和数量未列全，不等于没有装备，也不自动涵盖昂贵／消耗施法材料、金币或任意魔法品。马种、装备、向导身份／是否随行／实际知识仍需确定。营洞的相对安全要求防止明显踪迹与被跟踪，不自动完成休息或刷新资源。

2026-12-11 补核区分四张图：开场 Steading 位置图、Upper 10 兽皮地区袭击图、Upper 10A 封口骨管中的本层平面图、Dungeon 33 幻象后防水桶中的 Frost Rift 位置图。Upper 10 的 DC20 是发现隐藏门，不能搬给壁上地图；10A 随意查看木堆可作 DC15 检定，实际搜索木堆则直接发现骨管。军令签名与本层平面图不自动提供下一据点坐标。新增两条普通地图记录，完善既有 `bare:6` 和 3A 开场说明，共增加 10 个唯一源对象指纹；没有重复计数原图或发放物件。

用户确认的新 3A 以可靠的下一据点定位线索结算 10%，本例目标为 Frost Rift；原书只负责证明图的内容，项目解释及实际收件条件见[现行任务复核](../2026-12-09-adventure-task-review.md#3a-定位线索的有限修订2026-12-11)。Dungeon 33 的图可作为候选，实际接近、幻象、陷阱、保管、可读性和交回仍未由目录执行。黑链正文给的是按条件送往裂谷，不因此获得返营权限。其他可靠定位记录或真正知情向导也须有独立依据及真实传达，开场“向导可帮忙”不能替代这份知识。

**3A Hill 的地下 23 区确实有随机供给。** 三人搜索三十分钟后，按 CR5–10 宝藏表掷骰；当地腐尸虫与每十分钟增援风险仍是实际探索条件。因此“九个卷轴词法块都在后续章节”不能推成 Hill 无卷轴候选。数据保留宝藏表到 A/B/C/D/F/G/H 的条件引用，没有把每个结果都变成卷轴。

Fire King 的 Chest 3 使用 A×4、B×2、C×2、D×1、E×1，**非 potion 或 scroll 的结果丢弃且不重掷**。旧 DMG Table B 可出 Robe of Useful Items，其额外补丁可产生 1–3 环卷轴；这是一条二次条件来源。长袍在此宝箱会先被筛掉，不能再从它生成补丁卷轴。旧 DMG 与 XDMG 的长袍正文分开，旧版没有自动获得新版明确写出的选择权。

SKT 的 Sirac、Thunderhale 船舱、Lifferlas/Quinn、Zi Liang/Cauldar、Othovir/Margaster 五条路径均有实际表引用。Sirac 可每 PC 抽 B 或由每玩家从 B 选择；SKT 引言也允许 DM 从指定表挑合适物品。随机方案与 DM 选择方案都保留，不把任一方案当自然人群频率。船舱私人宝箱不因租船而归队伍所有；Othovir 自己不知道藏品内容，不能据裁判库存替人物预知选法。

**ICC 引言有实际市场，不能用本章无卷轴词法命中代替它。** Light’s Hammer 的 Scott 有 1d6 件 Relics、Goodman 有 1d8 件 Implements、Malfus 有 1d6 件 Arcana 随机物品出售。XDMG 表的卷轴、保护卷、泰坦召唤卷、魔法书、能力训练手册与长袍间接来源分别列出。原文没有在这些句子中给出稀有度分布或刷新频率；没有假设无限购物或每日补满。还须确定具体库存、价格/声望折扣、预算、接触与付款。NPC 施法服务不等于取得相应卷轴。开场 Ashen Band 与将原戒指带回 Ormus 升级也分开记录。

**ToFW 有两套明确资源窗口。** 3 级创建人物时，正常起始装备之外有每人 250 GP 非魔法装备预算和一件 DM 核准的 uncommon；恢复化身后每玩家选择原 DMG 中一件 legendary、两件 very rare、或四件 rare/更低，三选一且需 DM 核准。这不是各选项累加，更不能在释放化身前预支。

ToFW 的人物身份选择、17 级成长与记忆恢复、返回的魔法装备是分列效果。原文允许选择既有或新建化身；这不授权本项目改变固定物种，也不把当前低级法术书改成完整高阶书目。原文同样没有规定该书必定丢失。人物升级取得哪些法术、实体书原有页内容、实际保管与抄录，仍需分别核对职业规则和实例账。引言死亡换化身的同调继承、尸体不消失以及消耗资源的 DM 裁量，只适用于其明确的 Glitch 范围，不自动外推为所有物品复制、瞬移或资源补满。

Golden Vault 另有两项普通物品选择奖励：1C 在限时成功交付后次日给全队一件 uncommon；2B 确认自动机关闭后次日给全队一件 rare。这些可包含依法可选的卷轴，但不是开场赠品，也不是每人一件。独立选集故事之间没有自动继承关系。

## 未解决的规则与历史

原文的多法术单卷、升环卷、Dead in Thay “一/二环”示例却列 Daylight、一般 Red Wizard 库存是否叠加特定 NPC 宝物、NPC 已用卷是否来自列示房间存货，均明确留待绑定。未用 `reprintedAs` 自动切换到 XPHB/XDMG，也未以 NPC 具有施法能力推造一本可夺取的法术书。

WDMM 前 22 层、其他连续战役前章战利品、Moonstar 兑换资格、献祭物、已经抄录或用掉的卷轴没有完整重建；字段是 `not-reconstructed`，不是零库存。Obaya 是购买玩家物品的买家，不足以证明她向玩家出售卷轴。未匹配到文字的题卡也不据此生成“无物品”结论。

`publicationMetadata` 的日期来自本次固定源库的冒险索引；`reviewedOn` 保留初版亲读日期，`reviewAmendments` 另记 3A 有限补核的日期与范围；`communitySampleDate` 为空。本轮没有社区配置样本或通常获取频率证据，不把出版日期、讨论热度和实际可用书目混为一层。

下一步接线应先冻结每条题卡的实际战役历史/独立开场条件，再按取得路径生成有身份、位置、持有者和付款记录的物件实例。随机表可保存掷骰，DM/玩家选择可保存选择收据；仍未知的内容留空。之后才核卷轴可读资格、使用/复制的销毁与成本、入书后的准备规则。本文记录不能直接充当这些执行收据。

## 验证

在 `/tmp/native-module-loot-review/cold-root` 建立精简独立 Git 元数据，项目 HEAD 精确指向基线，只物化这次需要的 21 个已提交公开源文件；文件为既有已核临时公开快照的只读硬链接，不链接用户主树源文件。校验器保留目录越界与 Git blob 一致性检查。

CPU affinity `[12]`，OPENBLAS/OMP/MKL/NUMEXPR 均为 `1`。实际执行 `python tests/test_module_loot_review.py -v`，**17 项通过**；随后实际运行生产校验器成功生成 receipt，总计 1.493 秒。检查包括冷源全量指纹、44/18 发现覆盖、漏条拒绝、改指纹拒绝、重复物件/循环别名拒绝、证据不得升级成库存或概率、单卷七法术/升环、Hill 与后续区域、开场与任务后选择、恢复人物不等于改写法术书、以及来源越界拒绝。

2026-12-11 在独立 `/tmp/native-steading-criteria/repo`、基线 `77ffa266c84c13d46e57561c24dbb107e340f36b` 和同一公开源提交上，用 CPU13／线程池 1 重验：**19 项目录检查通过**，生产校验覆盖 73 条记录、23 个开场说明、328 个源对象及 21 个源文件。另亲核初审与独审的坐标、指纹及 Upper 10 补充，未重写原始源。重新执行 `module-scroll-table-check.py` 后，仅输出的 `catalogueSha256` 随目录改变；条件分布、概率、表来源、生产器指纹及其他结果字段全部逐项相同。这不是新增获取概率模型。

集成后可运行：

```bash
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python tests/test_module_loot_review.py -v
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python strength/adventure/module_loot_review.py --out /tmp/module-loot-review-receipt.json
```

这些检查验证源审产物和边界，不是完整战役执行、物品市场模拟或成功率试验。
