# 2026-11-27 资源与清单更新

按资源更新约定拉取五个当前模块，按本次操作起点核对提交差异。更新前以临时副本保存两份清单及子模块中 88 个既有未跟踪文件的内容。更新后逐项对照，88 个文件的 SHA-256 均与操作前相同。

| 子模块 | 更新前 | 本次核实的本地提交 |
|---|---|---|
| DND5e_chm | 79071b604 | aa85d1685 |
| 5etools-src | b90615835 | 2512db75e（v2.41.3） |
| 5etools-cn | 5cc0bbe2c | 5cc0bbe2c，已向远端直接核实指定分支 cn2.0 |
| 5etools-homebrew | f8ea6a68f | bfa899639 |
| 5etools-unearthed-arcana | 2b69467cd | 7c93aee12 |
| DND2014_legacy | 3a1195102 | 3a1195102，按项目规则冻结 |

## 清单变动

公开清单 **510 → 516**，现有 15 项构筑、156 项官方、134 项 UA（含映射）、211 项合作及第三方。新增 11 个键，全部为未评。退下 5 个有继任文本的旧键。存留键的勾选与量尺版本全部一致。已勾选总数 58 → 57，差额来自 XGE 版剑客。

- 《魔兽世界》按 WotC 公布的 9 个正式子职入表。野蛮人两道途、牧师两个领域、武僧秘酿武者、圣武士两誓言、游侠恶魔猎手、游荡者剑客。对照英文书第一章，死亡骑士和恶魔猎手分别按圣武士和游侠登记，评审需考虑相应的底盘替换。13 个魔兽职业映射及重复的 5etools 副本没有额外占用评审席位。牧师的 Discipline Domain 和 Shadow Domain 各派生一个神圣奇术映射。[WotC 出版说明](https://www.dndbeyond.com/posts/2205-everything-you-need-to-know-about-d-d-world-of) · [全部九个子职](https://www.dndbeyond.com/posts/2254-ready-your-champion-all-9-world-of-warcraft)
- XGE 的先祖守卫道途、醉拳宗和剑客均有英文数据的 `reprintedAs`。2025 UA 的精魂守卫道途和 Warrior of Intoxication 分别有本次正式继任者。三个 XGE 键中仅剑客已勾选，为 `overall-v1.0`；两项 UA 旧键均为未评。WoW 新版从待评开始。本次 UA 模块的英文职业／子职实体没有新增键。
- 更新了《艾伯伦边境》六个子职及商业领域神圣奇术映射的中文名。CHM 新标题为魔晶道途、魔杖学院、商业领域、寻血猎犬、克星术法、石之主宰宗主。魔战士的奥术序会、森灵结社同步采用现行 CHM 标题和路径。英文已能定位 `Magus2024`，原有七行继续使用项目来源键「魔战士2024」。
- 清单生成器用 `WoW` 的出版日期 2026-11-17 和官方 2024 世代分类。旧名对齐可防止新版正式出版后，外部清单重新吸入改名前的重复条目。两个不同出版商的既有 Shadow Domain 和各自的神圣奇术记录仍按独立来源保留。
- 外部自制清单 **574 → 621**，新增 47、移除 0，存留行内容及状态逐行一致。43 项来自英文专门目录，4 项来自中文 raw。按既有范围扫描 `class/`、`subclass/` 与已验证的中文索引；整库 `adventure/book/collection` 内嵌对象留给定向任务。

## 验证

执行了 `git submodule update --remote DND5e_chm 5etools-src 5etools-cn 5etools-homebrew 5etools-unearthed-arcana`，核查各子模块的实际起止提交、类与子类 JSON、生成索引、CHM 增量和父库 `git diff --submodule=log`。第一次生成使用的 Git SDK Python 无法加载 SSL。改用安装在本机的 CPython 3.12 后，中文索引及条目读取成功，最终生成器无网络警告。已按旧键逐项验证勾选、量尺、替代项、新增项、表头计数及 15 个构筑行。清单专项测试通过 13 项。[清单生成器](../../tools/rebuild_official_review_checklist.py) · [专项测试](../../tests/test_review_checklist_versions.py)

最终用同一命令再次生成，两份清单的文件哈希完全一致。根目录 `tests/` 的 56 项测试全部通过。
