# Cleanup Issues

Recurring artifact classes found in complex RPG PDF extractions.

## 1. Spaced headings

Decorative headings often extract with spaces between every letter.

Fix:

- split on 2+ spaces to find word boundaries
- collapse letter-spaced groups
- apply word segmentation only to the collapsed text
- use a corrections map for edge cases

## 2. Missing possessives and apostrophes

Extraction may drop possessive apostrophes or separate the `s`.

Fix:

- repair only inside headings or other confirmed title text
- keep the apostrophe style consistent

## 3. Broken headings

Column breaks can split headings into fragments or orphaned stubs.

Fix:

- compare against the surrounding chapter structure
- delete orphan fragments
- rebuild obvious split headings

## 4. Sidebar and prose splits

Two-column layouts often split a sentence across a column break.

Fix:

- join the text only when the continuation is clearly the same sentence
- do not join across structural markers

## 5. Running headers embedded in text

Running headers can appear as standalone lines or stray substrings.

Fix:

- identify the repeated string once
- remove every later occurrence

## 6. Garbled multi-column tables

The hardest class.

Fix:

- read the page visually
- recover the row and column structure
- rebuild the table explicitly
- replace the damaged block in one operation

## 7. Broken pipe tables

Rows, headers, and cells can collapse into one line or one cell.

Fix:

- keep one logical entry per row
- preserve headers first
- do not paraphrase the data

## 8. Loose bullet lists

Blank lines between bullets produce loose lists.

Fix:

- remove blank lines between adjacent short bullet items
- keep blank lines when bullets are long enough that the extra spacing improves readability
- preserve spacing around the list boundaries

## 9. Split heading stacks

OCR sometimes spills one title across multiple same-level headings, with or
without blank lines between them.

Fix:

- merge short adjacent heading fragments when they clearly belong to one title
- if a third fragment follows immediately after the merged title, demote it
  one level when it behaves like a subtitle

## 10. Blockquote gaps

Blank lines inside a blockquote usually mean the quote was split by OCR, not
that the author intended a new paragraph.

Fix:

- remove blank lines that sit between consecutive `>` lines
- keep the quote continuous unless a new structural block begins

## 11. Duplicate sentence echoes

OCR occasionally repeats a sentence or trailing clause on the next line or
paragraph.

Fix:

- remove exact adjacent duplicates
- remove a line when it repeats the trailing sentence of the previous prose
  line and nothing else changed

## 12. Line-start truncation

Sometimes a line looks like it is missing its opening words, but the real
problem is a page break, column edge, or table boundary that cut the reading
order apart.

Fix:

- compare the suspicious line against the PDF page before editing
- restore only words that are visibly present in the source reading order
- do not invent a missing prefix just because the markdown line looks clipped

## 13. Table footnotes and glyph surrogates

Some tables use an asterisk marker in a cell and a matching footnote line below the table, sometimes written as an italicized sentence instead of a raw marker line. In the cleaned markdown, that marker should become a consistent glyph, and the glyph should be configurable in the cleanup script.

Fix:

- detect the pattern only when a pipe table and a nearby standalone asterisk or italicized note clearly belong together
- replace the table marker and the note prefix with the same configurable glyph
- avoid touching ordinary list bullets or prose paragraphs that are not attached to a table

## 14. Merged table titles and headers

Sometimes OCR pulls the table title into the first header row or merges the header labels into the first data row. If the content rows still make sense, split the title back out and rebuild the header explicitly rather than trying to reflow the whole block.

Fix:

- compare the suspect block to nearby context before editing
- separate the title from the table header when the title is clearly a standalone label
- do not generalize the fix unless the same merged-title pattern repeats across the chapter

## 15. Table-like spill fragments

OCR sometimes produces table rows as plain text lines with roll numbers,
short labels, and mixed numeric cells. A generic paragraph-joining pass can
turn those rows into damaged prose if it does not recognize the block as
table-like first.

Fix:

- treat repeated numeric prefixes, roll ranges, and short label fragments as
  table signals
- stop generic reflow before those blocks are joined
- verify visually before rewriting any block that mixes prose words with
  table-style cell fragments

## 16. Collapsed headings

Sometimes a heading is extracted into the first words of the next paragraph, producing a line that reads like title text fused into body text. This is not a generic wrapping problem.

Fix:

- use surrounding chapter structure and nearby headings to identify the intended section title
- restore the heading explicitly, then rewrite the following paragraph as its own block
- treat this as a logic-driven repair, not a blind script transformation

## 17. Merged paragraphs

OCR can merge adjacent prose paragraphs into one block, especially across a column splice or a missed blank line. The text may still read plausibly, which makes this a dangerous shape-only cleanup.

Fix:

- verify the source page before splitting or joining
- only automate the repair when the same seam repeats with a stable, chapter-local pattern
- otherwise preserve the damaged block and repair it manually

## 18. Weapon type abbreviations

Weapon tables and their legend bullets sometimes use compact type markers like `C`, `CT`, `H`, `I`, and `S`.

Fix:

- replace the table cell abbreviations with the matching glyphs only inside confirmed weapon tables
- replace the weapon-type legend abbreviations with the same glyphs
- leave unrelated tables and prose untouched
