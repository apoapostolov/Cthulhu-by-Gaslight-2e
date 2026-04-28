#!/usr/bin/env python3
"""
Audit raw or cleaned OCR markdown for common RPG PDF extraction artifacts.

Repository-specific OCR lessons belong in the repo root `AGENTS.md` and the bundled skill references/tests, not in memory.

Usage:
    python scripts/ocr_markdown_audit.py path/to/file.raw.md
    python scripts/ocr_markdown_audit.py path/to/file.raw.md path/to/file.clean.md
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path


PATTERNS = {
    "picture_placeholders": re.compile(r"^\*\*==>.*<==\*\*$", re.MULTILINE),
    "picture_text_markers": re.compile(r"Start of picture text|End of picture text", re.IGNORECASE),
    "html_breaks": re.compile(r"<br\s*/?>", re.IGNORECASE),
    "page_number_lines": re.compile(r"^(?:#\s*)?[–—-]?\s*\d{1,3}\s*[–—-]?\s*$", re.MULTILINE),
    "all_caps_lines": re.compile(r"^[A-Z][A-Z\s&,'\-:]{4,}$", re.MULTILINE),
    "markdown_headings": re.compile(r"^#{1,6}\s", re.MULTILINE),
    "pipe_table_lines": re.compile(r"^\|.*\|$", re.MULTILINE),
    "double_blank_runs": re.compile(r"\n{3,}"),
    "spaced_heading_candidates": re.compile(r"^(?:#{1,6}\s+)?(?:[A-Za-z]\s){4,}[A-Za-z]$", re.MULTILINE),
    "dropcap_damage_candidates": re.compile(r"^(?:[a-z]{2,}|[A-Z][a-z]{1,3})\b", re.MULTILINE),
}


TABLEISH_PREFIX_RE = re.compile(
    r"^\s*(?:\d+|(?:\d+\s*[–-]\s*\d+)|(?:\d+d\d+)|(?:D\d+)|(?:[A-Z][\w'’\-]{0,24}:))\b"
)
TABLE_LINE_RE = re.compile(r"^\s*\|.*\|\s*$")
TABLE_FOOTNOTE_RE = re.compile(r"^(\s*)(\\?)(\*{1,4})(\s+)(.+\S)\s*$")
TABLE_FOOTNOTE_ITALIC_RE = re.compile(r"^(\s*)(\*{1,4})\s*(.+\S?)(?:\s*\2)?\s*$")
TABLE_FOOTER_BULLET_RE = re.compile(r"^(\s*)(?:[-*+]|\\\*)(\s+)(.+\S)\s*$")
TITLE_WORD_RE = re.compile(r"^[A-Z][\w'’\-]*$")
TITLE_STOP_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with", "but", "nor"}
BOLD_SPAN_RE = re.compile(r"\*\*([^*]+)\*\*")


def count_lines(text: str, pattern: re.Pattern[str]) -> int:
    return len(pattern.findall(text))


def is_pipe_table_line(line: str) -> bool:
    stripped = line.rstrip("\n")
    return bool(TABLE_LINE_RE.match(stripped)) and stripped.count("|") >= 2


def is_flattened_table_fragment(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if stripped.startswith(("#", "|", "-", "*", ">", "`")):
        return False
    if TABLEISH_PREFIX_RE.match(stripped):
        return True
    if re.search(r"\b(?:D\d+|\d+\s*[–-]\s*\d+|\d+d\d+)\b", stripped) and stripped.count(",") >= 1:
        return True
    if stripped.count(",") >= 2 and not re.search(r"[.!?]\s*$", stripped):
        return True
    return False


def is_collapsed_heading_candidate(line: str) -> bool:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "|", "-", "*", ">", "`")):
        return False
    if len(stripped) < 45:
        return False

    bold_match = BOLD_SPAN_RE.search(stripped)
    if not bold_match:
        return False

    prefix = stripped[: bold_match.start()].strip(" ,:;")
    if not prefix:
        return False

    def normalize_title_fragment(text: str) -> str:
        words = []
        for raw_word in text.split():
            cleaned = raw_word.strip("*_()[]{}:,;\"“”")
            if not cleaned:
                continue
            if cleaned.lower() in TITLE_STOP_WORDS:
                continue
            words.append(cleaned.lower())
        return " ".join(words)

    prefix_norm = normalize_title_fragment(prefix)
    bold_norm = normalize_title_fragment(bold_match.group(1))
    if not prefix_norm or not bold_norm:
        return False

    if prefix_norm == bold_norm:
        return True

    if bold_norm.startswith(prefix_norm) and len(prefix_norm.split()) >= 2:
        return True

    return False


def collapsed_heading_candidates(text: str) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if is_collapsed_heading_candidate(line):
            counter[line] += 1
    return [(line, count) for line, count in counter.most_common(12) if count >= 1]


def flattened_table_fragment_candidates(text: str) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    current_block: list[str] = []

    def flush_block() -> None:
        if len(current_block) >= 2:
            key = " ⏎ ".join(current_block[:4])
            counter[key] += 1

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if is_flattened_table_fragment(line):
            current_block.append(line)
        else:
            flush_block()
            current_block = []
    flush_block()
    return [(line, count) for line, count in counter.most_common(12) if count >= 1]


def table_footnote_candidates(text: str) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    lines = text.splitlines()
    for index, raw_line in enumerate(lines):
        line = raw_line.rstrip()
        match = TABLE_FOOTNOTE_RE.match(line)
        if match:
            footnote_text = match.group(5).strip()
            min_words = 3 if len(match.group(3)) == 1 else 2
            if len(footnote_text.split()) < min_words:
                continue
            window = lines[max(0, index - 4) : index]
            if not any(is_pipe_table_line(prev) for prev in window):
                continue
            counter[line.strip()] += 1
            continue

        italic_match = TABLE_FOOTNOTE_ITALIC_RE.match(line)
        if italic_match:
            footnote_text = italic_match.group(3).strip()
            if len(footnote_text.split()) < 4 or len(footnote_text) > 120:
                continue
            window = lines[max(0, index - 4) : index]
            if not any(is_pipe_table_line(prev) for prev in window):
                continue
            counter[line.strip()] += 1
            continue

        footer_match = TABLE_FOOTER_BULLET_RE.match(line)
        if not footer_match:
            continue
        footnote_text = footer_match.group(3).strip()
        if len(footnote_text.split()) < 4 or len(footnote_text) > 90:
            continue
        window = lines[max(0, index - 4) : index]
        if not any(is_pipe_table_line(prev) for prev in window):
            continue
        if index + 1 < len(lines) and lines[index + 1].strip().startswith(("-", "*", "+")):
            continue
        counter[line.strip()] += 1
    return [(line, count) for line, count in counter.most_common(12) if count >= 1]


def is_repeated_furniture_candidate(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if len(stripped) < 3 or len(stripped) > 60:
        return False
    if stripped.startswith(("#", "-", "*", ">", "|")):
        return False
    if ":" in stripped:
        return False
    if any(ch.isdigit() for ch in stripped):
        return False
    if re.search(r"[.!?]$", stripped):
        return False
    if "  " in stripped:
        return False
    if not re.fullmatch(r"[A-Za-z&,'’\-\s]+", stripped):
        return False
    word_count = len(stripped.split())
    if word_count < 2 or word_count > 6:
        return False
    return True


def repeated_furniture_candidates(
    text: str, limit: int = 12, minimum_count: int = 3
) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if is_repeated_furniture_candidate(line):
            counter[line] += 1
    return [(line, count) for line, count in counter.most_common(limit) if count >= minimum_count]


def summarize(path: Path) -> dict[str, int]:
    text = path.read_text(encoding="utf-8")
    counts = {name: count_lines(text, pattern) for name, pattern in PATTERNS.items()}
    counts["flattened_table_fragments"] = len(flattened_table_fragment_candidates(text))
    counts["table_footnote_candidates"] = len(table_footnote_candidates(text))
    counts["collapsed_heading_candidates"] = len(collapsed_heading_candidates(text))
    return counts


def format_report(label: str, counts: dict[str, int]) -> list[str]:
    lines = [f"## {label}", ""]
    for key in sorted(counts):
        lines.append(f"- `{key}`: {counts[key]}")
    lines.append("")
    return lines


def furniture_report(label: str, text: str) -> list[str]:
    candidates = repeated_furniture_candidates(text)
    lines = [f"## {label}", ""]
    if not candidates:
        lines.append("- None detected")
    else:
        for line, count in candidates:
            lines.append(f"- `{line}`: {count}")
    lines.append("")
    return lines


def heading_report(label: str, text: str) -> list[str]:
    candidates = collapsed_heading_candidates(text)
    lines = [f"## {label}", ""]
    if not candidates:
        lines.append("- None detected")
    else:
        for line, count in candidates:
            lines.append(f"- `{line}`: {count}")
    lines.append("")
    return lines


def footnote_report(label: str, text: str) -> list[str]:
    candidates = table_footnote_candidates(text)
    lines = [f"## {label}", ""]
    if not candidates:
        lines.append("- None detected")
    else:
        for line, count in candidates:
            lines.append(f"- `{line}`: {count}")
    lines.append("")
    return lines


def delta_report(raw_counts: dict[str, int], clean_counts: dict[str, int]) -> list[str]:
    lines = ["## Delta", ""]
    for key in sorted(raw_counts):
        delta = clean_counts.get(key, 0) - raw_counts[key]
        lines.append(f"- `{key}`: {raw_counts[key]} -> {clean_counts.get(key, 0)} ({delta:+d})")
    lines.append("")
    return lines


def write_report(raw_path: Path, clean_path: Path | None) -> Path:
    raw_text = raw_path.read_text(encoding="utf-8")
    raw_counts = {name: count_lines(raw_text, pattern) for name, pattern in PATTERNS.items()}
    raw_counts["flattened_table_fragments"] = len(flattened_table_fragment_candidates(raw_text))
    raw_counts["table_footnote_candidates"] = len(table_footnote_candidates(raw_text))
    raw_counts["collapsed_heading_candidates"] = len(collapsed_heading_candidates(raw_text))
    report_lines = [
        "# OCR Markdown Audit",
        "",
        f"- Raw: `{raw_path}`",
    ]
    if clean_path:
        report_lines.append(f"- Clean: `{clean_path}`")
    report_lines.append("")
    report_lines.extend(format_report("Raw Artifact Counts", raw_counts))
    report_lines.extend(furniture_report("Raw Repeated Short-Line Candidates", raw_text))
    report_lines.extend(heading_report("Raw Collapsed Heading Candidates", raw_text))
    report_lines.extend(footnote_report("Raw Table Footnote Candidates", raw_text))
    if clean_path:
        clean_text = clean_path.read_text(encoding="utf-8")
        clean_counts = {name: count_lines(clean_text, pattern) for name, pattern in PATTERNS.items()}
        clean_counts["flattened_table_fragments"] = len(flattened_table_fragment_candidates(clean_text))
        clean_counts["table_footnote_candidates"] = len(table_footnote_candidates(clean_text))
        clean_counts["collapsed_heading_candidates"] = len(collapsed_heading_candidates(clean_text))
        report_lines.extend(format_report("Clean Artifact Counts", clean_counts))
        report_lines.extend(furniture_report("Clean Repeated Short-Line Candidates", clean_text))
        report_lines.extend(heading_report("Clean Collapsed Heading Candidates", clean_text))
        report_lines.extend(footnote_report("Clean Table Footnote Candidates", clean_text))
        report_lines.extend(delta_report(raw_counts, clean_counts))

    report_lines.extend(
        [
            "## Interpretation",
            "",
            "- High `picture_placeholders`, `picture_text_markers`, or `html_breaks` means image-text cleanup is still needed.",
            "- High `all_caps_lines` often indicates surviving running headers or flattened labels.",
            "- High `spaced_heading_candidates` suggests decorative heading reconstruction remains incomplete.",
            "- High `double_blank_runs` usually indicates layout noise rather than real manuscript spacing.",
            "- `pipe_table_lines` rising after cleanup is often good if flattened tables were reconstructed.",
            "- High `flattened_table_fragments` usually means a paragraph-joining pass touched a table-like OCR block and should be reviewed visually.",
            "- Non-zero `collapsed_heading_candidates` usually means a heading fused into the first words of a paragraph and should be rebuilt manually.",
            "- Non-zero `table_footnote_candidates` usually means a table uses a glyph footnote marker that should be normalized with the matching table-footnote pass.",
            "- Repeated short-line candidates often catch leftover running headers or footer titles that generic counts miss.",
            "",
        ]
    )

    report_path = raw_path.with_suffix("").with_suffix(".ocr-report.md")
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    return report_path


def main() -> int:
    if len(sys.argv) not in {2, 3}:
        print("Usage: python scripts/ocr_markdown_audit.py <raw.md> [clean.md]")
        return 1

    raw_path = Path(sys.argv[1])
    clean_path = Path(sys.argv[2]) if len(sys.argv) == 3 else None

    if not raw_path.exists():
        print(f"Error: raw file not found: {raw_path}")
        return 1
    if clean_path and not clean_path.exists():
        print(f"Error: clean file not found: {clean_path}")
        return 1

    report_path = write_report(raw_path, clean_path)
    print(f"Wrote OCR audit report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
