---
name: create-homebrewery-subclass
description: 将 D&D 5E／5.5E 子职草稿排成 Homebrewery V3 Markdown，供 Homebrewery／NaturalCrit 生成 PDF。用于整理子职源文件（尤其 homebrews），保留原有规则、特性和机制。
---

# 子职的 Homebrewery 排版

<a id="workflow"></a>

## 工作流程

1. 先读子职源稿。用户指定的文件或语言版本是正文依据，译文和旧稿只作参考。
2. 除非用户明确要求改规则，否则保留全部机制、法术与特性名称、限制、恢复时机、动作、射程及取得等级顺序。
3. 转成 Homebrewery V3 Markdown：
   - 子职标题用 `#`，主要章节用 `##`，特性标题用 `###`，特性选项或子效果用 `####`。
   - 原文有副标题或格言时，在标题下用斜体或指定样式保留。
   - 法术表和同类内容转成 Markdown 表格。
   - 旁注使用 `{{note ... }}`，放在用户指定的位置。
   - 只有有助于 PDF 阅读顺序时才用 `\column` 或 `\page`；短稿不强加分页装饰。
4. 回读成稿，确认参考译文、旧稿或草拟文字没有混入正式输出。

<a id="homebrewery-v3-patterns"></a>

## Homebrewery V3 示例

以下样式来自项目示例 `homebrews/homebrewery example/pdf example.md`：

```markdown
# Subclass Title

{{text-align:center,font-style:italic
Subtitle or motto
}}

## Tenets of the Oath

**Tenet Name.** Tenet text.

{{note
##### Sidebar Title

Sidebar text.
}}

| Paladin Level | Spells |
|:---:|:---|
| 3 | *Feather Fall*, *Guiding Bolt* |

\column

### Level 3: Feature Name

Feature text.

#### Sub-Benefit Name
Sub-benefit text.
```

大括号块以 `{{class-or-style` 开始，以独占一行的 `}}` 结束。简单 D&D 规则表优先使用普通 Markdown 表格；只有 V3 样式块无法表达所需布局时才使用原始 HTML。

<a id="quality-bar"></a>

## 校验要求

- Markdown 源文件本身也要易读，不能只顾 PDF 外观。
- 未经用户要求，不编造插画、图片、署名、页码或脚注。
- 正式来源为英文且要求英文输出时，全篇保持英文。
- 编辑后核对标题顺序、表格行数、旁注位置，并确认每个源文特性标题都保留。
