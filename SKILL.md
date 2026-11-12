---
name: translate-academic-pdf
description: Replace English prose in text-based academic PDFs with terminology-consistent Chinese while preserving the original page size, columns, figures, tables, equations, citations, and visual structure. Use when the requested deliverable is a Chinese academic PDF in the source layout, not a separate reflowed translation. Do not use as OCR for scanned image-only PDFs without first preparing a searchable source.
---

# 论文保版中文翻译

将英文论文完整翻译为可搜索、可复制的中文 PDF，保留原文的页数、页面尺寸、分栏、公式和图表位置。BabelDOC 负责解析和排版，当前 Agent 负责翻译、审校和页面检查。

## 运行环境

脚本和参考文件的路径均相对于本技能目录。使用目录内的 `.venv/bin/python`（Python 3.12）；依赖缺失时，将 `requirements.txt` 和 `requirements-babeldoc.txt` 安装到该环境。当前 BabelDOC 版本固定为 0.7.1。

## 翻译方式

默认采用 `capture → 当前 Agent 翻译与审校 → reviewed`，无需另配翻译 API。

用户明确选择外部服务时，才使用 `openai`、`bing` 等网络后端，并遵循已有的服务与数据发送授权；未获授权时先询问。`--allow-network-translation` 仅记录授权，不能代替授权。任务篇幅大或缺少 API Key 时，继续默认路径，不因此改用其他服务。外部服务的输出同样需要审校，质量不由后端名称决定。

## 工作流程

1. **准备原文。** 获取用户指定版本的 PDF，保留原文件，另设输出路径。确认正文可提取；扫描件或特殊版式按 [质量排查指南](references/quality-guide.md) 处理。继续已有任务时，复用同一原文、捕获片段、术语表和已保存译文。
2. **理解上下文。** 阅读标题、摘要、章节、图注及缩写定义，建立论文术语表。按 [翻译质量规范](references/translation-quality.md) 判断需要翻译与应原样保留的内容。
3. **捕获片段。** 使用 `scripts/translate_inplace_babeldoc.py --backend capture` 保存有序片段。索引用于回填，不代表原文页序；片段被拆开或顺序不便阅读时，结合原文核对上下文。保留这份快照，避免重新捕获后误用旧译文索引。
4. **分批翻译并审校。** 选择适合当前上下文的批量，逐项处理片段，对照原文检查含义、遗漏、术语和公式占位符。每批保存后更新剩余片段，直接继续下一批。阶段进度通过过程消息汇报，保存进度本身不作为结束任务的理由。
5. **核对覆盖。** 将审阅后的结果合并为 `reviews.json`，逐项确认捕获片段均已翻译或有理由保留。参考文献、作者名、公式、数字和标识符等保留项经确认后也写入结果，不把缺少译文的片段默认为保留项。
6. **复核术语译名。** 全文翻译完成后，结合原文定义、方法和全文语境，重新检查核心术语的译名是否准确、符合领域用法。初始术语表也纳入复核。对存疑或容易混淆的译名查证可靠来源，必要时保留英文原词。修订后同步更新术语表和所有相关译文，记录关键调整及依据；具体要求见 [翻译质量规范](references/translation-quality.md)。
7. **生成 PDF。** 使用同一片段快照及 `--backend reviewed` 回填译文，传入术语表并检查质量报告。需要修改措辞时更新对应索引的译文，保留其余已完成结果后重新排版。
8. **检查成品。** 对照原文检查译文与渲染页面，修复遗漏、遮挡、过小字号、错栏和图表损坏。用户要求逐页检查时，以可读分辨率查看每一页；页面缩略图总览用于导航，不能代替逐页核对。修改后复查受影响页面。

### 回填数据

`reviews.json` 是 JSON 对象：键为捕获片段从零开始的十进制索引字符串，值为非空的审阅后译文；经确认的保留项使用原文。每个捕获索引都要有对应值。公式占位符的标识和出现次数须与源片段一致。

批次译文与进度保存在任务目录，记录所用原文及片段快照、已处理索引、剩余事项和页面检查进度。恢复时核对已有文件，继续未完成工作。

### 命令示例

在技能目录执行，先将 `JOB_DIR` 设为本次任务目录；输入文件名按实际调整：

```bash
.venv/bin/python scripts/translate_inplace_babeldoc.py "$JOB_DIR/paper.pdf" \
  --output "$JOB_DIR/layout_probe.pdf" \
  --backend capture \
  --segments-output "$JOB_DIR/paper.segments.json"

# 当前 Agent 翻译、审校并保存完整的 reviews.json 后执行：
.venv/bin/python scripts/translate_inplace_babeldoc.py "$JOB_DIR/paper.pdf" \
  --output "$JOB_DIR/paper_zh.pdf" \
  --backend reviewed \
  --segments-input "$JOB_DIR/paper.segments.json" \
  --reviews "$JOB_DIR/reviews.json" \
  --glossary "$JOB_DIR/glossary.json"
```

## 版式与内容保护

- 中文可在原段落区域内调整换行和字号，不能覆盖相邻正文、标题、公式或图表。保留原页数、尺寸、图像、矢量图、注释和元数据。
- 使用排版引擎重建文字与图形。不要用整页栅格化或大范围涂白替换文字；文字与图形可能共享 PDF 对象，删除文字时可能连带删除图形。
- 保留公式、变量、数值、单位、引用、作者名、URL、邮箱及可识别的模型和数据集名称。参考文献默认原样保留，用户另有要求时再处理。
- 按论文语境统一术语，精确保留引擎提供的占位符，不对含义不明确的单词做全文机械替换。
- 图内文字仅在可独立替换且不损伤图形时翻译。自动排版仍有局部冲突时，参考 [版式方法说明](references/layout-preserving-methods.md)，使用 `--literal-overlays` 或小范围的 `--manual-text-patches`，并检查相应页面。像素图内文字无法可靠替换时，记录具体位置和限制。
- 保留译文缓存和有效成品，失败重试不覆盖已验证文件。`cache` 后端用于复用已审阅译文，缺失条目时补齐；允许缺失的诊断输出不能作为成品。

## 完成与交付

整篇翻译、全文术语复核及所需内容与版式检查完成后，提供中文 PDF 路径、检查结果及具体残留限制。交付前确认片段覆盖完整、页数和尺寸匹配，且没有遗漏正文、占位符残留、术语错误或版面冲突。质量报告通过后仍需完成页面检查。

每批完成后继续推进，直至交付。若缺失输入、工具故障或实际运行限制使任务无法继续，保存可恢复的进度，说明阻塞、已尝试的处理和恢复入口；不要将预计耗时或任务长度当作阻塞，也不要把未完成任务说成正在后台继续。
