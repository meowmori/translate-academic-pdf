# Repository maintenance

This repository is the source of truth for future `translate-academic-pdf` changes.
Work inside this checkout; do not create another session directory for ordinary
repository changes. Keep paper-translation jobs outside the tracked source tree.

- Read `SKILL.md` and only the references relevant to the change. When changing
  backend selection, keep `references/translation-quality.md` and README aligned.
- Preserve upstream attribution, the original MIT notice in LICENSE, and the
  separate BabelDOC dependency license. Record upstream changes with their source.
- Keep current supported behavior distinct from planned improvements in README.
  Do not describe a checkpoint as a finished translation or claim that a progress
  file automatically continues a run.
- Preserve input PDFs. Changes to translation or layout need checks for coverage,
  exact formula placeholders, page geometry, and rendered output as applicable.
- Use `.venv/bin/python`. Run existing tests for changes that affect code;
  exercise changed entry points and add behavior tests for substantive fixes.
- Do not commit credentials, virtual environments, model/font caches, private
  papers, generated translations, or job progress. Review staged files before
  committing. Sync the installed skill only after validation and avoid replacing
  files used by an active translation job.

Validation commands:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/translate_inplace_babeldoc.py --help
```
