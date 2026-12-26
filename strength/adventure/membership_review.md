# 可选的职业法表核对

在 `source_access.project(..., public, witnesses)` 的 `public` 位置传入 `membership_review.ReviewedSources(catalog)`。原入口仍用 `AccessSources`。`list_member(rec, cls, class_source, model_entry)` 成功时仍返回 `(名单条目出处, 说明)`，失败时仍为 `(None, None)`。这里的 `rec` 必须是**当前已选印本**，不是按名字查询的请求；`model_entry` 沿用 `spell_data().get(name)`，仅在人物书架上有的法术通常为 `None`。

- `membership_pins.json` 锁定项目准入表、20 个具体出版来源的镜像指纹及官方诊断依据，不是一张新法表。许可匹配到具体来源、授权书与文件；再比对出版标识、完整法术对象，读取该印本 `classes` 内职业名与职业来源都相符的唯一条目。变体须有同印本 `definedInSource`。不同书、旧职业、子职、同名对象与生成器合并的职业名均不能补证。
- `explain(...)` 返回可序列化的 `classification`、`reason`、`sources`。`inherited` 与 `supplementary` 区别核对路径；`replaced` 须有旧印本的重印 UID、新印本对象及 XPHB 替换规则；`ineligible` 只否定所问印本的普通职业表；`unknown` 不等于人物被禁止取得。诊断不是可放进 `inventory` 的权限凭证。
- 实例：实际三级 `Druid/Circle of the Old Ways/CrookedMoon24` 的 `Summer Winds` 对应 `/spell/75/classes/fromClassList/1`；同一角色的 `Ancestral Communion` 已走 `subclassSpells`，不能把它算成新增许可。Heliana 的 `Aura of Impurity` 有该书 Tamer 条目，而 `Acid Rain` 的法师条目标的是 PHB，不据此批准 XPHB 法师。旧 `Summon Draconic Spirit|FTD` 和 `Feeblemind|PHB` 分别明示重印为 `Summon Dragon|XPHB`、`Befuddlement|XPHB`，不将旧名自动换成一项新选择。PHB 魔契师表上的 `Shatter` 也不能填入 XPHB 魔契师的普通法表。

**限制**：不扩大原选择器的书架或印本定位范围；投影外部来源仍需原入口能定位的索引。未锁定的来源、需要组合的 `_copy`、全局模型与人物印本冲突、缺少适用版本依据的条目等仍留缺口。未把所有 UA、自制库、其他特性或任选扩表纳入。入表不等于习得、入书、准备、支付或施放；没有改动权重、岗位、题面和成绩。

**复核**：在仓库根目录运行 `python -B -m unittest discover -s tests -p test_adventure_membership_review.py -v`。测试用真实 `spell_data`、`admitted_files`、`character_spells.db`、`legal_list` 与 `source_access.build/project`；为避免 Git 操作，路径成员查询使用已发布的公开 blob 清单。`/tmp` 小索引仅供定位同一公开法术对象，清单、索引与测试断言都是项目夹具，不是规则。全量核对另见[逐项重评](../../docs/work-notes/2026-12-12-adventure-reassessment.md)。按法术印本、职业印本和查过的法表去重，待核组合从 3,103 组降至 2,752 组。
