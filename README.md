# Translate Academic PDF

用于持续维护和改进论文中文翻译 Skill 的私人仓库。Skill 调用名称保留为 `translate-academic-pdf`：将英文论文制作成保留原版式、中文可搜索的 PDF，并对译文和页面进行检查。

## 来源与引用

本仓库派生自 **Yongjian-Wang6 的 [translate-academic-pdf](https://github.com/Yongjian-Wang6/translate-academic-pdf)**，以该项目为代码和技能规范的上游来源。

- 引入日期：2026-11-11。
- 上游基线：[1cdaf0ab320802fefdd5ecf784e6fbad29dc4ce9](https://github.com/Yongjian-Wang6/translate-academic-pdf/tree/1cdaf0ab320802fefdd5ecf784e6fbad29dc4ce9)。本仓库保留这份基线及其之前的 Git 提交历史。
- 继承内容：`SKILL.md`、PDF 翻译与排版脚本、质量规范、术语及审阅数据示例、图标、测试和 CI 配置。
- 上游作者及许可：YongjianWang，MIT。原始版权声明与许可全文保留在 [LICENSE](LICENSE)；原始引用信息保留在 [references/upstream-citation.cff](references/upstream-citation.cff)。

排版依赖为 **[BabelDOC](https://github.com/funstory-ai/BabelDOC)**，科学 PDF 翻译应用参考为 [PDFMathTranslate-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next)。BabelDOC 使用 **AGPL-3.0**，不随本仓库复制或内嵌；本仓库的 MIT 许可不改变该依赖的许可。

仓库名称与技能调用名称均为 `translate-academic-pdf`。来源追溯以上述链接和 commit 为准。

## 当前工作方式

翻译内容与 PDF 排版分别处理，支持以下路径：

| 路径 | 译文来源 | 用途 |
| --- | --- | --- |
| `capture` → 翻译与复核 → `reviewed`（默认） | 当前 Agent 或人工写入审阅后的 JSON | 提取段落和公式占位符，逐段翻译、审校，再回填原版式 |
| `openai` | 配置的 OpenAI 兼容模型 API | 外部模型生成初稿，再由 Agent 或人工复核 |
| `cache` | 已有本地译文缓存 | 复用已审阅译文进行排版 |
| `bing` / `nllb` | 在线 Bing / 本地翻译模型 | 草稿或备用路径 |

默认由当前 Agent 翻译和审校。用户明确选择外部翻译服务时，才按已有授权调用；任务篇幅大或缺少 API Key 不作为切换服务的理由。使用当前 Agent 翻译无需另配翻译 API；如果 Agent 本身使用云端模型，模型推理仍在其服务端完成。

BabelDOC 负责段落重建、公式保护、字体适配和 PDF 生成。Agent 负责上下文理解、译文与术语复核，以及查看渲染页面。扫描件需要先做 OCR；图片内部不可编辑文字可能需要额外处理。

## 本仓库已作的调整

- 将 BabelDOC 依赖固定为 `0.7.1`，承接本机安装时的兼容性及 PDF 解析修复。
- 补充使用技能目录内 `.venv/bin/python` 的运行约定。
- 补充来源追溯、维护约定及运行数据忽略规则。
- 统一主 Skill 与质量说明的默认路线：由当前 Agent 翻译、审校后回填；外部 API 为用户选择的可选路径。
- 明确每批保存后继续处理剩余片段；交付前核对全部片段，并完成用户要求的页面检查。进度保存和质量报告通过均不单独代表任务完成。
- 增加全文翻译后的术语合理性复核：结合原文定义和全文语境重新审查译名，必要时查证来源；修订后同步术语表与相关译文，并重新生成 PDF、复查受影响页面。

上游脚本当前保持原实现。现有验证包括 23 项上游单元测试及一页自建样稿的 `capture → reviewed → PDF` 检查；这不代表完整复杂论文已经通过端到端验收。

## 待改进事项

后续迭代以实际执行记录和论文样本为依据，当前优先关注：

1. 在程序中增加批次状态、断点续作和完成判定，为现有执行规则提供工具支持。进度文件本身不会自动驱动下一批。
2. 在程序中完善待翻译、应保留及已审阅片段的覆盖检查，再衔接排版和逐页验收。

本次规则调整尚未通过新的完整论文任务验证；程序支持仍属待完成工作，当前版本不保证 Agent 一次持续执行到整篇论文交付。

## 安装与使用

需要 Python 3.12，以及对该私人仓库的 GitHub 访问权限。以下命令适用于目标目录尚不存在的情况：

```bash
git clone git@github.com:meowmori/translate-academic-pdf.git ~/.codex/skills/translate-academic-pdf
cd ~/.codex/skills/translate-academic-pdf
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-babeldoc.txt
.venv/bin/babeldoc --warmup
```

已有安装时先保留原环境和任务数据，再同步经过验证的源码，避免覆盖运行中的翻译任务。

加载技能后，提供论文 PDF 或链接，并说明目标语言及版式要求。例如：

> 使用 $translate-academic-pdf，将这篇论文完整翻译为中文 PDF。采用当前 Agent 翻译和审校后回填的路线，保留原版式，并逐页检查。

详细流程见 [SKILL.md](SKILL.md)，质量判定见 [references/translation-quality.md](references/translation-quality.md)。

## 开发与验证

本仓库是后续源码修改的维护位置；本机已安装的技能副本在修改验证后再同步。开发约定见 [AGENTS.md](AGENTS.md)。

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/translate_inplace_babeldoc.py --help
.venv/bin/python -m py_compile scripts/translate_academic_pdf.py scripts/translate_inplace_babeldoc.py
```

虚拟环境、模型与字体缓存、API 密钥、输入论文、译文和任务进度保留在 Git 之外。需要纳入测试的样本应单独审阅其内容与使用许可。
