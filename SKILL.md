---
name: translate-academic-pdf
description: Translate text-based academic PDFs into another language while preserving the original page geometry, figures, tables, equations, and searchable output. Use for one or many papers when the deliverable should be an illustrated, layout-preserving PDF rather than plain translated text. Do not use as OCR for scanned image-only PDFs without first preparing a searchable source.
---

# Translate Academic PDF

Produce a readable translated PDF without rasterizing or rebuilding the paper. Keep the original PDF content and place translated text over selected prose blocks.

## Workflow

1. Inspect the input PDFs and confirm they contain extractable text. If most pages have little or no text, read [references/quality-guide.md](references/quality-guide.md) before proceeding.
2. Choose a separate output directory. Never overwrite source PDFs unless the user explicitly requests it.
3. Check dependencies with `python -m pip show pymupdf transformers torch sentencepiece numpy`.
4. Resolve the directory containing this `SKILL.md`, then run `scripts/translate_academic_pdf.py` from that directory using an absolute path. Prefer the default safe overlay mode and visual QC.
5. Verify the generated `*.qc.json` reports, matching page counts, nonzero translated text, and `fit_failures=0`.
6. Render and visually inspect at least one figure-heavy page and the first page of each distinct publisher layout. Do not declare success from image-object counts alone.

Example:

```bash
python scripts/translate_academic_pdf.py papers/ \
  --output-dir translated \
  --src-lang eng_Latn \
  --tgt-lang zho_Hans
```

## Non-negotiable invariants

- Do not use PDF redaction to remove source prose. Some papers store text and figures in the same Form XObject; redaction can silently remove figures or author names.
- Preserve original pages, images, vector drawings, equations, metadata, and author lines. Translate prose, headings, and captions; leave ambiguous compact formulas and isolated diagram labels untouched by default.
- Use transactional `.part.pdf` writes and do not replace a valid output after a failed run.
- Keep the translation cache. Layout-only retries should not rerun the model.
- Treat machine translation as a draft. Preserve identifiers, URLs, emails, citations, variables, units, and protected technical terms.
- Report limitations plainly. Scans, non-white text backgrounds, unusual font encodings, and publisher-specific layouts may require OCR or manual correction.

## Options that change behavior

- Use `--glossary glossary.json` for project terminology. See the script help for the JSON format.
- Use `--translate-figure-labels` only when the user wants labels inside plots or diagrams translated; it increases the risk of covering graphical content.
- Use `--no-qc` only for quick iteration, then run a final pass with QC enabled.
- Use `--device cpu` when no supported accelerator is available. Expect it to be substantially slower.

For failure interpretation, OCR routing, and the acceptance checklist, read [references/quality-guide.md](references/quality-guide.md).
