# High-Confidence Fixes

This list is for corrections that are usually safe in OCR work.

## Generic repairs

- opening letters lost by a drop cap
- obvious paragraph continuations
- repeated page furniture
- simple list compacting when the items are short
- obvious `<br>` removal inside table cells

## Title repairs

- split or collapsed heading words
- fused heading prefixes at the start of a paragraph
- missing apostrophes inside confirmed title text
- repeated uppercase header strings

## Table repairs

- split a flattened one-line table into rows
- rebuild a dirty pipe table
- separate a table from a paragraph when the row structure is still clear
- normalize table footnote glyphs only when a local note line matches the table marker, including italicized table-footer notes when the surrounding table context is explicit
- normalize weapon type abbreviations to glyphs only inside confirmed weapon tables or the weapon-type legend bullets
- bold table-cell prefixes such as `Attack:` and `Parry:` when they separate multiple effects in a single row
- detect collapsed-heading candidates in the audit, but keep the fix manual unless the chapter context makes the heading unambiguous

## Use rule

Only apply a fix automatically when:

- the corrupted form is obvious
- the surrounding context matches
- the correction does not change meaning

If any of those fail, preserve the damaged text and flag it.
