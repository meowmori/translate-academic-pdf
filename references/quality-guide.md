# Quality guide

Read this file when a PDF is scanned, QC fails, or the page design is more complex than a conventional white-background paper.

## Input routing

- **Text-based PDF:** proceed directly when ordinary body text can be extracted from most pages.
- **Scanned or image-only PDF:** create a searchable OCR copy first, then translate that copy. Keep the scan as the visual source and spot-check OCR before translation.
- **Password-protected PDF:** stop and ask the user for an accessible copy or password. Do not bypass access controls.
- **Colored magazine-style layout:** test two representative pages before running a batch. Background sampling may not reconstruct gradients or photographs behind prose.

## What the QC report means

- `page_count_match` and `page_size_match` must be true.
- `fit_failures` should be zero. A nonzero value means the fallback font path was used and needs visual inspection.
- `outside_change_ratio` measures rendered pixels changed outside translated text rectangles. Small antialiasing differences can occur; a large value requires page-level inspection.
- `image_objects_source` and `image_objects_output` are diagnostic only. PDF cleanup, masks, duplicated resources, and Form XObjects make raw object counts unreliable.
- `translated_characters` must be nonzero. For Chinese output, `target_script_characters` should also be nonzero.

## Acceptance checklist

1. Open the first page and verify the title, author names, abstract, and publisher header do not overlap.
2. Open at least one page containing photographs, plots, and vector diagrams.
3. Confirm tables, equations, citations, variable names, units, URLs, and email addresses remain legible.
4. Confirm translated text is selectable and searchable.
5. Compare every publisher/layout family in a batch, not merely one convenient paper.
6. Preserve the original PDFs and translation cache until review is complete.

## Common remediations

- **A figure disappears:** ensure overlay mode is used and no redaction or content-stream cleanup is enabled.
- **A title absorbs a DOI or section label:** use semantic line grouping; do not translate URL-only groups.
- **Text becomes extremely small:** revise the translation or enlarge only that block. Do not globally shrink the document.
- **Diagram labels cover graphics:** rerun without `--translate-figure-labels`.
- **Terminology is inconsistent:** provide a glossary JSON and rerun; cached model outputs remain reusable because glossary-aware cache keys are distinct.
