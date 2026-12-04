---
name: update-dnd-resources
description: 更新 DND 5R 的五个现行资源子模块，核对官方、UA、合作方与合格独立出版物的变更，重建公开评测清单。
---

# 更新规则资源

先保存父库和子模块的实际 HEAD、未提交改动及公开清单已有状态。更新 `DND5e_chm`、`5etools-src`、`5etools-cn`、`5etools-homebrew`、`5etools-unearthed-arcana`。`5etools-cn` 跟踪 `.gitmodules` 中标明的 `main`，`DND2014_legacy` 沿用冻结归档。保留用户已有的文件。

若有运行中的数值版本在读取工作树，先核对实际依赖与源指纹。在独立工作树比较新旧数据，或在已提交边界保存版本，再切换主路径。核对类、子职、法术、物品、生物、模组、索引与翻译的实际对象。凡被评正文或生效引用规则更新，重评前均触发[增量复算](../official-dnd-ranking-review/references/strength-vectors.md#正文更新与重评)。完整检索查漏、安排计算后再判定可复用项，核实无数值变化也记录结论。

公开范围依具体出版身份而定。核实合作方及授权书目，合格出版物可以使用镜像中的本地正文。同名个人稿和其他版本单独辨认。公开之外的个人投稿不作批量检索和评测，日常更新不生成外部作者排名或清单。自家私设在独立的私有范围内评审。

使用 `git submodule update --remote DND5e_chm 5etools-src 5etools-cn 5etools-homebrew 5etools-unearthed-arcana` 更新现行模块，先用 `python tools/rebuild_official_review_checklist.py --discover` 检查新来源，再按实际重新准入、执行上述复算，并用 `python -m strength.reviews.publication --record --checklist` 生成当版已核准清单。复核公开清单的唯一条目数、已有勾选与量尺、真实新增和替代项。汇报更新前后提交、明确的规则或翻译差异、核算范围及验证记录。
