# Translate Academic PDF

> Translate academic papers without throwing away the paper.

![Codex Skill](https://img.shields.io/badge/Codex-Skill-1769AA)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![License](https://img.shields.io/badge/License-MIT-green)
[![tests](https://github.com/FertayLageeze/translate-academic-pdf/actions/workflows/tests.yml/badge.svg)](https://github.com/FertayLageeze/translate-academic-pdf/actions/workflows/tests.yml)
[![GitHub release](https://img.shields.io/github/v/release/FertayLageeze/translate-academic-pdf)](https://github.com/FertayLageeze/translate-academic-pdf/releases)

`translate-academic-pdf` is a Codex skill and standalone Python tool for producing searchable, layout-preserving translated PDFs. It keeps the source page geometry, figures, tables, equations, vector drawings, and author information, then places translated prose back into the corresponding text regions.

Unlike screenshot-based or side-by-side workflows, the output remains a normal PDF with the original visual content and selectable translated text.

## Why this exists

Academic PDFs are not ordinary documents. Text, figures, and formulas may share the same internal PDF object. Destructive redaction can silently delete a diagram while appearing to remove only English text.

This project uses a safer overlay strategy:

```text
source PDF → semantic text blocks → cached translation → safe overlays → visual QC → translated PDF
                    └──────── original figures / vectors / equations remain untouched ────────┘
```

## Highlights

- Preserves original page count, dimensions, figures, tables, equations, and vector graphics.
- Keeps author names, URLs, emails, citations, identifiers, variables, and units intact.
- Splits mixed publisher blocks such as `Article + DOI + title` using typography and geometry.
- Caches translations, so layout-only retries do not rerun the model.
- Supports batch translation, custom NLLB language codes, terminology glossaries, CPU/GPU selection, and transactional output.
- Writes a machine-readable QC report and compares rendered pixels outside translated text regions.
- Runs as a Codex skill or as a standalone command-line program.

## Install

Python 3.10 or newer is recommended.

```bash
git clone https://github.com/FertayLageeze/translate-academic-pdf.git
cd translate-academic-pdf
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The default model is [`facebook/nllb-200-distilled-600M`](https://huggingface.co/facebook/nllb-200-distilled-600M). Its weights are downloaded by Transformers on first use.

## Quick start

Translate one English paper into Simplified Chinese:

```bash
python scripts/translate_academic_pdf.py paper.pdf \
  --output-dir translated \
  --src-lang eng_Latn \
  --tgt-lang zho_Hans
```

Translate every PDF in a directory:

```bash
python scripts/translate_academic_pdf.py papers/ \
  --output-dir translated \
  --recursive
```

Use a project glossary:

```json
{
  "world model": "世界模型",
  "model predictive control": "模型预测控制",
  "stochastic magnetic tunnel junction": "随机磁隧道结"
}
```

```bash
python scripts/translate_academic_pdf.py papers/ \
  --output-dir translated \
  --glossary glossary.json
```

Run `python scripts/translate_academic_pdf.py --help` for model, device, cache, overwrite, figure-label, and QC options.

## Install as a Codex skill

Copy or symlink this directory into your Codex skills directory:

```bash
mkdir -p ~/.codex/skills
ln -s "$(pwd)" ~/.codex/skills/translate-academic-pdf
```

Then invoke it with `$translate-academic-pdf`, or ask Codex to translate academic PDFs while retaining their original figures and layout.

## Output

For each input PDF, the tool creates:

```text
translated/
├── paper_zh.pdf
├── paper_zh.qc.json
└── .translation-cache/
```

The QC report records page geometry checks, inserted block counts, translation counts, fit failures, image-object diagnostics, and rendered changes outside translated text regions.

## Important limitations

- Image-only scans need OCR before translation.
- Machine translation needs human review for publication-quality terminology and claims.
- Highly graphical magazines, gradients behind text, and unusual encodings may need publisher-specific tuning.
- Figure labels are conservatively preserved by default. Enable `--translate-figure-labels` only when that tradeoff is desired.
- Users are responsible for respecting the copyright and distribution terms of the source papers and model weights.

## Project structure

```text
translate-academic-pdf/
├── SKILL.md
├── agents/openai.yaml
├── .github/workflows/tests.yml
├── scripts/translate_academic_pdf.py
├── references/quality-guide.md
├── assets/
├── requirements.txt
├── requirements-test.txt
├── CITATION.cff
├── tests/
└── LICENSE
```

## Contributing

Reproducible issue reports are welcome. Include the smallest lawful test PDF, page number, command, QC report, and a screenshot of the failure. Do not upload copyrighted papers without permission.

Run the regression tests with:

```bash
python -m unittest discover -s tests -v
```

## 中文说明

这是一个“保留原论文图文版式”的学术 PDF 翻译技能。它不会把论文做成左右拼接，也不会将页面整体栅格化；原始图片、曲线、表格、公式和矢量内容保留，译文以可搜索文字覆盖到原正文区域。

默认流程特别规避 PDF redaction，因为一些论文把文字和图片放在同一 Form XObject 中，删除文字时可能连带删图。工具还提供翻译缓存和逐页渲染质检，适合批量处理论文后再人工抽查。

## License

MIT © 2026 YongjianWang
