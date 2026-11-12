# Academic translation quality protocol

Use this protocol for every final-quality translation. Layout preservation and translation quality are separate acceptance gates; passing one does not imply passing the other.

## What established projects do

The design was reviewed against active open-source implementations on 2026-09-03:

- [PDFMathTranslate](https://github.com/PDFMathTranslate/PDFMathTranslate) preserves scientific-document layout, protects formula placeholders, supports several translation services, and offers an LLM-oriented precise mode.
- [BabelDOC](https://github.com/funstory-ai/BabelDOC) uses document and section-title context, formula and rich-text placeholders, CSV glossaries, per-segment active-term injection, automatic term extraction, translation tracking, and LLM translation. These are the strongest directly reusable quality patterns.
- [wshuyi/translate-pdf-skill](https://github.com/wshuyi/translate-pdf-skill) demonstrates a compact agent-skill workflow for in-place PDF translation, but its redaction approach is unsafe for PDFs whose text and figures share a Form XObject.
- [chrislee121/pdf-translate-skill](https://github.com/chrislee121/pdf-translate-skill) uses a Markdown-first, multi-pass editorial workflow. Its useful lesson is that a fluent final translation needs review and rewriting, not a single literal pass; prompt-only terminology rules are still weaker than deterministic term locking.

Repository popularity is not evidence that every translation is correct. Adopt implementation mechanisms, then verify them with paper-specific regression cases.

## Required pipeline

1. **Read context first.** Extract the paper title, abstract, section headings, captions, and every `long form (ACRONYM)` definition before translating isolated paragraphs.
2. **Build a canonical glossary.** Prefer standard Chinese terms used by the relevant research community. Add source spelling, whitespace, hyphen, and plural variants to one canonical target.
3. **Protect formulas and terminology.** Preserve the layout engine's placeholders exactly, including their occurrence counts, and apply the paper's canonical glossary consistently. When a backend masks and restores protected terms, check its restored output as well.
4. **Translate, then review.** The current agent translates by default; an external model may provide drafts when the user chooses that service and authorizes sending text to it. Compare each draft against the source and repair mistranslation, omission, added claims, broken logic, and unnatural Chinese. Preserve claims, negation, modality, variables, units, and citations in both passes.
5. **Keep bibliography entries verbatim.** Author names, paper titles, venues, years, and identifiers are source records, not prose to paraphrase. Translate the `References` heading only unless explicitly requested otherwise.
6. **Run two audits.** After the full translation, reassess the suitability of core term translations as described below, then check consistent usage, placeholders, acronyms, and known mistranslations. The visual audit checks pages, figures, geometry, overflow, and unexpected pixel changes.
7. **Inspect rendered pages.** Review the title/abstract, first occurrences of core acronyms, dense methods, formulas, figures, and all reported problems. When the user requests page-by-page checking, inspect every source/output page pair at readable resolution. A contact sheet or passing automated report alone does not complete that review.

For the capture/reviewed workflow, account for every captured index before
rendering. Write reviewed translations for prose and the original text for
confirmed preserve-only segments. Missing entries are unfinished work, even if
the renderer can return their source text. Save each batch and continue with the
remaining entries; checkpointing does not mark the translation complete.

## What to translate

Translate every natural-language element that contributes to reading the paper:

- title, abstract, keywords, section and subsection headings;
- body paragraphs, contribution bullets, notes, acknowledgements, and footnotes;
- figure and table captions;
- natural-language table headers and cells;
- algorithm titles, input/output descriptions, and natural-language comments;
- editable natural-language labels, legends, and annotations inside figures when
  they can be replaced without damaging the graphic.

Preserve rather than translate:

- author names, citation keys, bibliography records, DOI, URLs, and email addresses;
- equations, variables, mathematical operators, units, tensor shapes, and numeric data;
- source code, function/class names, command lines, and file paths;
- recognizable model, method, benchmark, and dataset names or acronyms such as
  `PlaNet`, `RSSM`, `MPC`, `CEM`, `POMDP`, `RNN`, `SSM`, and `VAE`.

Affiliations may be translated only when the surrounding publisher layout can
retain them cleanly; names and institutional brands remain unchanged. When an
in-figure label is rasterized or inseparable from artwork, preserve the graphic
and record the label for manual review instead of painting over the figure.

“Layout unchanged” means that page count, media boxes, columns, paragraph
regions, figures, tables, formulas, and their anchors remain fixed. Chinese
glyphs necessarily differ from English glyphs, so line breaks and font size may
adjust locally inside the original paragraph region; they must not invade an
adjacent heading, column, formula, table, caption, or figure.

## Chinese terminology policy

After translating the full paper, revisit core terms using the source definitions,
methods, and full-document context. Include the initial glossary in this review;
matching its entries is not evidence that their translations are appropriate.
For uncertain or potentially confusing terms, consult reliable primary sources
such as original papers, standards, or authoritative technical documentation.
Retain the English term when it helps distinguish the intended concept. Keep
established translations that fit the context; change them when the evidence
supports a correction, rather than to satisfy a stylistic preference.

Apply corrections to the glossary and all relevant passages with attention to
context, and record the important changes and their rationale in the task notes.
If a PDF already exists, regenerate it from the updated translations and recheck
the affected pages, including placeholder and layout checks.

Examples of context-specific translations:

- `Recurrent State Space Model` and `recurrent state-space model` → `循环状态空间模型`
- `state-space model` → `状态空间模型`
- `latent dynamics model` → `潜在动力学模型`
- `Circles represent stochastic variables and squares deterministic variables.` → `圆形节点表示随机变量，方形节点表示确定性变量。`
- `circular in-plane magnet` → `圆形面内磁体`

Do not use a generic replacement for `circle` or `circular`: a diagram node, geometric circle, circular magnet, circular buffer, and circular dependency require different Chinese expressions.

The following output is a hard failure when the source concept is RSSM: `复制国家空间模型`, `复制状态空间模型`, `复发状态空间模型`, or `可循环状态空间模型`.

## Backend policy

Follow the backend selection in `SKILL.md`: default to current-agent translation
and review between `capture` and `reviewed`. An `openai` backend connects to a
configured OpenAI-compatible API; it is an optional source of drafts, not a
requirement for final quality. Bing, Google, and NLLB also supply drafts. Every
route needs source comparison, terminology checks, and layout review before
delivery. Do not switch to an external service solely because the paper is long
or another service lacks credentials.
