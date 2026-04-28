# Visual Comparison

Use the PDF as the tie-breaker whenever layout and text extraction disagree.

## When to compare visually

- two columns interleave prose and data
- a table is embedded in prose
- a sidebar has been mistaken for body text
- a heading fragment might actually belong to the previous page

## Fast comparison flow

1. identify the suspicious span in the markdown
2. open the corresponding PDF page or spread
3. inspect the same text in reading order
4. decide whether the extracted order is wrong or merely ugly
5. replace the damaged span in one operation when the ownership is clear

## Multi-column bestiary and statblock runs

Some RPG books interleave prose, headings, statblocks, and table fragments
across adjacent columns so thoroughly that a generic unwrap or reflow pass
will make the text worse. When the same span crosses multiple headings or the
reading order is no longer obvious, stop and rebuild the block manually from
the page image or a page-order scan before applying any automated cleanup.

That rule matters most for bestiary sections, encounter appendices, and other
pages where a creature entry can be split between narrative text, tables, and
special ability blocks.

## Illustration spill and duplicated prose

When text wraps around an illustration or a decorative drop-cap panel, OCR may
split a paragraph mid-sentence, repeat the trailing sentence on the next line,
or insert a stray blank line inside an otherwise continuous quote. In those
cases, use the page image to recover the intended reading order, then merge the
broken prose once the ownership is clear.

## Useful search pattern

If you know the page number, jump to the source page and search for the exact excerpt first. If you only know a phrase, search the PDF for the phrase and inspect the surrounding spread.

## Rule

Use visual comparison to confirm structure, not to justify guessing.

If a line seems to start too late or a table row appears to be missing its
opening words, check the source PDF page before editing. OCR can chop the left
edge of a row or sentence while still leaving the rest of the line intact.
