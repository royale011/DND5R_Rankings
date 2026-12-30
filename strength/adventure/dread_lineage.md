# 惧恶之手：`fix_raw` 法术谱系核对

本补件只处理 `Pugilist/Hand of Dread/Pugilist2024`、3–20 级、同书书架下的两个实际构筑模式（`徒手守位`、`拳套进攻`）。一次轨迹核验不是一次施法，也不是冒险日或任务结算。没有重选构筑、改动生产程序、公开榜单、权重、岗位边界或原模组条件。

## 印本和证据

- 本职和子职取公开 **The Pugilist Class (2024)**，来源 `Pugilist2024`，版本 `1.0.0`。文件 `5etools-homebrew/class/Benjamin Huffman; The Pugilist - 2024.json` 的 SHA-256 为 `fb542982799f7551670cb85ad64cfc56fa793e71b212ce0bc6ff862f5edfb98f`。核对 `/class/0`、`/subclass/1`、子职引用的 `/subclassFeature/8` 及其 `Black Magic` 引用。没有借用 `SterlingVermin` 的旧版同名特性。
- 黑暗魔法（`Black Magic`，`/subclassFeature/6`）：3 级选两个魔契师戏法与一个一环魔契师法术；后者始终准备，免位施展一次后须完成长休方恢复，也能用**已有**法术位施展。特性法术用体质作为施法属性；每获得一个等级可在魔契师法表内同环替换所选法术之一。拳斗士表没有给这两个项目构筑增加法术位；这不是说其他来源永远不能提供法术位。
- 魔鬼交易（`Deal with the Devil`，`/subclassFeature/9`）：6 级选一个选项，完成长休时可更改。`Mask of Many Faces`（`/entries/2`）允许不耗位施展 `Disguise Self`，原段未列次数上限；`Otherworldly Walk`（`/entries/3`）允许不耗位施展迷踪步（`Misty Step`）一次，完成短休或长休恢复。`Cloak of Shadows`（`/entries/1`）也在印本上，但当前两套卡都没选，不补发 `Invisibility`。不把黑暗魔法的体质、长休恢复或始终准备自动套到这三个选项上；也不从单段的沉默推断其他规则没有适用权源。
- 冷生产器用的五道法术，经测试与 `5etools-src/data/spells/spells-xphb.json` 的实际对象逐一相等：`Disguise Self` `/spell/100`、`Eldritch Blast` `/spell/117`、`Hex` `/spell/185`、`Minor Illusion` `/spell/237`、`Misty Step` `/spell/241`。只为黑暗魔法的三项绑定 `sources.json` 中的 `Warlock/XPHB` 法表记录。固定文件哈希与每个引用的指针都进入核验及回执，不拿同名法术或项目说明当印本。

## 实际输入和接受范围

| 真实轨迹 | 项目固定构筑与 `fix_raw` 改动 | 可认证的七栏和独立凭据 |
|---|---|---|
| 3–5 级，任一模式 | `known` 加 `Eldritch Blast`、`Minor Illusion`、`Hex`，`free` 加 `Hex` | 两项 `cantrips`；`Hex` 同时是 `always` 和 `free`，但来自**同一个**一环选择，只有一个独立的长休免位次数。 |
| 6–20 级，`拳套进攻` | 另把 `Misty Step` 放进 `known`、`free` | 另记 `Otherworldly Walk` 选项和短休或长休恢复的独立次数。它不是黑暗魔法的一环选择，不并入通用 `free` 栏。 |
| 6–20 级，`徒手守位` | 另把 `Disguise Self` 放进 `known`、`mastery` | 另记 `Mask of Many Faces` 选项。`mastery` 是项目标签，不是法师法术精通。没有相应七栏位置。 |

这两个模式、具体三道黑暗魔法及两个魔鬼交易选项是**项目夹具**，不代表出版物固定指定这些法术或把模式与选项绑定。原始 `PublishedCard.sheet_data` 的七栏在这些轨迹里均空。核验后只补可表示的三栏；`chosen`、`expanded`、`book`、`onceSlot` 仍空，不构造法表、法术书、法术位、准备名额或空位。两枚 `publication` 标记必须严格为 `true`；`publication` 内原有的 `innateKnown`、`cantrip` 等仍是原样保存的生产字段，不倒推或替写。技能、防御、速度、装备、职业资源、专长和其他独立成本/选择同样不得随此事件变动。特别是 `Dread Hand`、`Grotesque Growth`、`Fountain of Viscera` 不是新增法术，不因获得类似法术的效果就当作会施放它。

## 在人物卡中怎样核对

`sheet_lineage.Witnesses` 观察到真实 `fix_raw` 返回后，先核实原输入与快照，再用下列调用核对变化。

```python
accepted_sheet, audit_receipt = reconcile(trail.path['history'], before, result, trail.sheet)
```

`before` 是 `json.loads(trail.snapshot)`；`result` 是**实际**返回的字典。把新 sheet 和回执留在该条轨迹，不替换或修补 `result`，也不回写任何输入。`beforeWireSha256` 是解码后快照的规范 JSON 指纹；父级仍保存原始步骤的哈希和对象关联。版本、对象、状态或任一实质差异无法核对时抛 `ValueError`，父级应保留原差异并记缺口，不降级到“删去额外字段后通过”。

例如，6 级拳套进攻的 `free` 必须真有 `Hex` 和 `Misty Step`，缺掉迷踪步、添加易容术、改变 AC 或新增普通法术位都不通过。回执保留完整的已核 residual 并列出 `unauthenticatedSheetPositions`：迷踪步的恢复条件不能靠通用 `free` 字段表达，`Disguise Self` 也没有七栏中的 `mastery` 位置。两者的印本与选项**已核**，但仅凭七栏**不认证**其可执行的施法路线。不要把原始 `free` 与七栏作并集就授予这条路线，也不要从 `known` 或 `mastery` 自动导出可用权限。免位不等于免动作、免成分、免专注或当前尚未使用。此补件不验证场景执行、短休/长休是否实际完成、剩余次数、长休换选项、升级时替换或另一个授予来源；这些仍需独立凭据。

## 测试

`python -B -m unittest discover -s tests -p test_adventure_dread_lineage.py -v` 在隔离的 source-only 进程中调用原 `cold_cards.options`。测试记录原程序实际交给核对器的输入，沿用生成器的修正、标注、规范化与最后封包。18 个等级各核两种模式，轮换准备窗口与存货条件。另查无依据的增删、费用或文件指纹变化会被拒绝。情景中的付费和实际效果另测。
