---
name: translate-academic-pdf
description: Replace English prose in text-based academic PDFs with terminology-consistent Chinese while preserving the original page size, columns, figures, tables, equations, citations, and visual structure. Use when the requested deliverable is a Chinese academic PDF in the source layout, not a separate reflowed translation. Do not use as OCR for scanned image-only PDFs without first preparing a searchable source.
---

# Translate Academic PDF

## Runtime

Use Python 3.12 and the `.venv/bin/python` interpreter inside this skill directory.
Resolve script and reference paths relative to this `SKILL.md`. Install the base
dependencies and `requirements-babeldoc.txt` into that environment when absent;
this maintained version pins BabelDOC 0.7.1 for compatibility and PDF parser fixes.

Produce a Chinese-only PDF in the source paper's layout: replace translatable English prose in place and leave non-textual academic content where it is. Use BabelDOC as the default layout engine because it separates parsing, semantic translation, formula protection, adaptive typesetting, and PDF reconstruction. Read [references/layout-preserving-methods.md](references/layout-preserving-methods.md) when selecting or troubleshooting the layout engine.

## Workflow

1. Read [references/translation-quality.md](references/translation-quality.md). Build and review a paper-specific glossary from the title, abstract, headings, captions, and acronym definitions. Keep recognizable project/model names and acronyms such as `PlaNet`, `RSSM`, `MPC`, and `CEM`; never invent an expansion.
2. Confirm that ordinary prose is extractable. If most pages are image-only, read [references/quality-guide.md](references/quality-guide.md) and prepare a searchable OCR copy first.
3. Preserve the input. Always write to a separate output path unless the user explicitly asks to overwrite it.
4. Prefer `scripts/translate_inplace_babeldoc.py`. Install the optional isolated dependency set from `requirements-babeldoc.txt`; do not vendor or copy BabelDOC code into this skill.
5. For quality-sensitive papers, use the auditable reviewed path: run `--backend capture` to freeze BabelDOC's ordered segment set, translate and review every eligible segment against the paper and glossary, then run `--backend reviewed` with the index-to-translation JSON. Preserve every formula placeholder exactly. This makes the agent responsible for the wording instead of treating a translation API response as final.
6. Before using `--backend openai` or `--backend bing`, obtain explicit authorization to send extracted paper text to that service. `--allow-network-translation` records that choice; it is not a substitute for permission. External translation is only a draft source; review it before final delivery. Use the local cache backend only when it completes with zero misses.
7. Pass the reviewed glossary to the layout adapter. Use `--literal-overlays` for short labels BabelDOC classified as formulas. Use `--manual-text-patches` only for a few rendered labels whose automatic reflow visibly collides, after measuring coordinates on the generated page.
8. Require one translated page per source page, matching media boxes, no unresolved placeholders, no unintended English prose, and no terminology violations. Apply the translate/preserve classification in [references/translation-quality.md](references/translation-quality.md). Render a contact sheet of every page, then inspect the title page, dense methods pages, formula-heavy pages, figure-heavy pages, and every locally patched page at readable resolution.
9. Reject mixed-language or collided output. Never call a partially translated layout proof a deliverable.

Example:

```bash
python -m pip install -r requirements-babeldoc.txt

OPENAI_API_KEY=... OPENAI_MODEL=... \
python scripts/translate_inplace_babeldoc.py paper.pdf \
  --output translated/paper_zh.pdf \
  --backend openai \
  --glossary glossary.json \
  --allow-network-translation
```

Auditable review example:

```bash
python scripts/translate_inplace_babeldoc.py paper.pdf \
  --output translated/layout_probe.pdf \
  --backend capture \
  --segments-output translated/paper.segments.json

# Translate and review every eligible segment into paper.reviews.json.
python scripts/translate_inplace_babeldoc.py paper.pdf \
  --output translated/paper_zh.pdf \
  --backend reviewed \
  --segments-input translated/paper.segments.json \
  --reviews translated/paper.reviews.json \
  --glossary glossary.json \
  --literal-overlays literal-overlays.json \
  --manual-text-patches manual-text-patches.json
```

## Non-negotiable invariants

- Do not rasterize whole pages or rebuild the paper as a separate reading document when the user asked for in-place translation.
- Do not use broad PDF redaction on text rectangles. Text and figures can share Form XObjects; destructive redaction can silently remove graphics. Let the layout engine reconstruct text and graphics from its intermediate representation.
- Coordinate-level patches are a last-mile exception for verified text-only label rectangles. Keep them page-specific, small, reviewable, and visually inspect every patched page.
- Preserve page count, page size, columns, images, vector drawings, equations, annotations, metadata, author names, and bibliography. Translate prose, headings, captions, table prose, and textual labels only when the layout engine classifies them safely.
- Keep paragraph anchors fixed. Local Chinese line breaks and font size may adapt inside the source paragraph region, but translated text must not cross into adjacent columns, headings, formulas, tables, captions, or figures.
- Protect formulas and compact mathematical spans with placeholders before translation and restore them before typesetting.
- Treat terminology as data, not a prompt suggestion. Protect source terms with placeholders, restore their canonical targets deterministically, and invalidate cached translations whenever the glossary or document context changes.
- Preserve URLs, emails, numeric and author-year citations, and acronyms exactly. Preserve bibliography entries by default; only translate them when the user explicitly requests `--translate-references`.
- Never use a document-wide replacement for ambiguous words such as `circle`, `state`, `agent`, or `policy`. Lock phrase-level terms whose meaning is established by the paper and field.
- Use transactional `.part` writes and do not replace a valid output after a failed run.
- Keep the translation cache. Layout-only retries should not rerun the model. A cache-only run must fail closed when any requested paragraph is missing.
- Treat any output with untranslated prose, terminology drift, placeholder residue, formula corruption, or visual collisions as a failed draft.
- Report limitations plainly. Scans, non-white text backgrounds, unusual font encodings, and publisher-specific layouts may require OCR or manual correction.

## Options that change behavior

- Use `--glossary glossary.json` for project terminology. Start from [references/glossary-example.json](references/glossary-example.json).
- `scripts/translate_inplace_babeldoc.py --backend openai` is the final-quality original-layout path. It uses BabelDOC's document context, formula placeholders, glossary injection, adaptive typesetting, and graphics reconstruction.
- `--backend capture` plus `--backend reviewed` is the preferred auditable path when wording and terminology require line-by-line human or agent review. Review keys refer to stable indexes in the captured segment file.
- `--literal-overlays` replaces compact labels that the layout engine treats as formulas. Prefix a key with `PAGE::` when the same source label has different meanings or should be changed on only one page.
- `--manual-text-patches` applies page/rectangle/position fixes for isolated post-layout collisions. It must never be used as a document-wide text replacement mechanism.
- `--backend cache` keeps all source text local but refuses to emit a PDF when the reviewed cache is incomplete. `--allow-cache-misses` exists only for diagnosing layout and must not be used for a deliverable.
- `--backend bing` is a draft-only fallback. It hard-locks glossary terms but lacks the document-level reasoning of the quality backend.
- `--allow-network-translation` is mandatory for network backends after user authorization. API keys are read from environment variables and must not be written to reports, logs, or caches.
- `scripts/translate_academic_pdf.py --layout overlay` is a lightweight fallback when BabelDOC cannot be installed; its facing and bilingual layouts are review aids, not the default deliverable.
- Use `--translate-references` only if the user explicitly wants bibliography entries translated.
- Use `--translate-figure-labels` only when the user wants labels inside plots or diagrams translated; it increases the risk of covering graphical content.

For failure interpretation, OCR routing, and the acceptance checklist, read [references/quality-guide.md](references/quality-guide.md).
