# Cthulhu by Gaslight 2e Markdown Workspace

This repository organizes Markdown transcriptions of the 2024 Investigators'
Guide and 2025 Keepers' Guide, plus the PDF-to-Markdown skill and repair tools
used to build manuscript and chapter files.

## What It Does

- **Keeps each guide readable as one file.** Each book has an assembled
  `manuscript.md` for continuous reading and search.
- **Splits material by chapter.** Numbered files under each `chapters/`
  directory provide smaller navigation and editing targets.
- **Retains the conversion workflow.** `skills/pdf-to-markdown/` contains the
  extraction, audit, table-repair, reflow, and regression-test material used
  for complex RPG PDFs.

## Guides

### Investigators' Guide (2024)

- [Assembled manuscript](01-investigator/manuscript.md)
- [Chapter files](01-investigator/chapters/)
- [Local guide notes](01-investigator/README.md)

### Keepers' Guide (2025)

- [Assembled manuscript](02-keeper/manuscript.md)
- [Chapter files](02-keeper/chapters/)
- [Local guide notes](02-keeper/README.md)

Use the assembled manuscripts for full-text search or uninterrupted reading.
Use the chapter directories when reviewing one section or preparing a focused
repair.

## Conversion Tooling

The bundled [PDF-to-Markdown skill](skills/pdf-to-markdown/SKILL.md) documents
the complete workflow. The main entry point is:

```bash
python skills/pdf-to-markdown/scripts/pdf_to_markdown.py \
  path/to/book.pdf path/to/output-dir --profile corebook
```

Audit raw or cleaned Markdown before making structural repairs:

```bash
python skills/pdf-to-markdown/scripts/ocr_markdown_audit.py path/to/file.md
```

The current checkout does not contain the source PDFs. The two local guide
READMEs retain absolute paths from the machine where conversion was performed;
those paths are not portable.

## Status and Rights

The transcriptions should be treated as conversion outputs that may still need
comparison with the source layout, especially around tables, sidebars, and
multi-column reading order.

No repository-level license file is present. The source-book text and titles
belong to their respective rights holders; this repository does not grant a
reuse license for that material.
