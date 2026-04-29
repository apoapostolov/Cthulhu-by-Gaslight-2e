#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import fitz


PAGE_NUMBER_RE = re.compile(r"^\s*\d+\s*$")
RUNNING_HEADER_RE = re.compile(r"^(CHAPTER\s+\d+|INTRODUCTION|FOREWORD|CREDITS|CONTENTS|APPENDICES?|INDEX)\b", re.I)
NAV_RE = re.compile(r"^(Previous|Next) page:", re.I)
HEADING_RE = re.compile(r"^[A-Z0-9][A-Z0-9 &'’\-,:()+.\/!?]{2,}$")


@dataclass
class Chapter:
    title: str
    start_page: int


def slugify(text: str) -> str:
    slug = text.lower().replace("&", "and")
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug or "section"


def chapter_title_from_toc(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip()


def normalized(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower().replace("&", "and"))


def is_heading(text: str) -> bool:
    compact = text.strip()
    if len(compact) > 90:
        return False
    return bool(HEADING_RE.match(compact)) and compact.upper() == compact


def is_page_noise(text: str, y0: float, page_height: float, chapter_title: str) -> bool:
    stripped = " ".join(text.split()).strip()
    if not stripped:
        return True
    if PAGE_NUMBER_RE.match(stripped):
        return True
    if NAV_RE.match(stripped):
        return True
    if y0 < 48 and RUNNING_HEADER_RE.match(stripped):
        return True
    if y0 < 48 and normalized(stripped) == normalized(chapter_title):
        return True
    chapter_body = re.sub(r"^Chapter\s+\d+:\s*", "", chapter_title, flags=re.I)
    if normalized(stripped) == normalized(chapter_body) and y0 < 320:
        return True
    if re.match(r"^CHAPTER\s+\d+:?$", stripped, re.I) and y0 < 320:
        return True
    if y0 > page_height - 40 and PAGE_NUMBER_RE.match(stripped):
        return True
    return False


def line_text(line: dict) -> str:
    parts: list[str] = []
    for span in line.get("spans", []):
        text = span.get("text", "")
        if text:
            parts.append(text)
    return " ".join("".join(parts).split())


def block_kind(bbox: tuple[float, float, float, float], page_width: float) -> str:
    x0, _, x1, _ = bbox
    width = x1 - x0
    mid = page_width / 2
    if width >= page_width * 0.68 or (x0 < page_width * 0.2 and x1 > page_width * 0.8):
        return "full"
    return "left" if (x0 + x1) / 2 < mid else "right"


def is_left_column_block(bbox: tuple[float, float, float, float], page_width: float) -> bool:
    x0, _, x1, _ = bbox
    return (x1 - x0) >= page_width * 0.18 and x1 <= page_width * 0.5


def is_right_column_block(bbox: tuple[float, float, float, float], page_width: float) -> bool:
    x0, _, x1, _ = bbox
    return (x1 - x0) >= page_width * 0.18 and x0 >= page_width * 0.5


def format_block(lines: list[tuple[float, float, str]], chapter_title: str) -> list[str]:
    if not lines:
        return []

    chapter_body = re.sub(r"^Chapter\s+\d+:\s*", "", chapter_title, flags=re.I)
    repaired: list[tuple[float, float, str]] = []
    idx = 0
    while idx < len(lines):
        y0, x0, text = lines[idx]
        if len(text) == 1 and text.isalpha() and idx + 1 < len(lines):
            _, _, next_text = lines[idx + 1]
            if next_text and next_text[0].islower():
                merged = text + next_text
                repaired.append((y0, x0, merged))
                idx += 2
                continue
        repaired.append((y0, x0, text))
        idx += 1

    rendered: list[str] = []
    idx = 0
    while idx < len(repaired) and is_heading(repaired[idx][2]):
        text = repaired[idx][2]
        if normalized(text) == normalized(chapter_body) or re.match(r"^CHAPTER\s+\d+:?$", text, re.I):
            idx += 1
            continue
        rendered.append(f"## {text.title()}")
        idx += 1

    tail = [text for _, _, text in repaired[idx:]]
    if not tail:
        return rendered

    first = tail[0]
    if first.startswith(("•", "-", "*", "+")):
        rendered.append("- " + " ".join(tail).lstrip("•-*+ ").strip())
        return rendered

    if re.match(r"^\d+[\.\)]\s*", first):
        rendered.append(" ".join(tail))
        return rendered

    rendered.append(" ".join(tail))
    return rendered


def extract_page(page: fitz.Page, chapter_title: str) -> list[str]:
    width = page.rect.width
    height = page.rect.height
    items: list[dict[str, object]] = []
    column_like = 0

    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        bbox = tuple(block["bbox"])
        kind = block_kind(bbox, width)
        grouped_lines: list[tuple[float, float, str]] = []
        for line in block.get("lines", []):
            text = line_text(line)
            if not text:
                continue
            x0, y0, x1, y1 = line["bbox"]
            if is_page_noise(text, y0, height, chapter_title):
                continue
            grouped_lines.append((y0, x0, text))
        if not grouped_lines:
            continue
        rendered = format_block(grouped_lines, chapter_title)
        if not rendered:
            continue
        y0 = grouped_lines[0][0]
        text = rendered[0] if len(rendered) == 1 else " ".join(rendered)
        is_dropcap = len(rendered) == 1 and len(text) == 1 and text.isalpha()
        if (is_left_column_block(bbox, width) or is_right_column_block(bbox, width)) and not is_dropcap:
            column_like += 1
        items.append(
            {
                "y": y0,
                "x": bbox[0],
                "kind": kind,
                "rendered": rendered,
                "dropcap": is_dropcap,
            }
        )

    def emit_single_flow(sorted_items: list[dict[str, object]]) -> list[str]:
        out: list[str] = []
        pending_letter: str | None = None
        for item in sorted_items:
            rendered = list(item["rendered"])  # type: ignore[list-item]
            if item["dropcap"]:
                pending_letter = rendered[0]
                continue
            if pending_letter and rendered:
                first = rendered[0]
                if first and first[0].islower():
                    rendered[0] = pending_letter + first
                    pending_letter = None
            out.extend(rendered)
            out.append("")
        while out and not out[-1].strip():
            out.pop()
        return out

    if column_like < 2:
        ordered = sorted(items, key=lambda item: (item["y"], item["x"]))
        return emit_single_flow(ordered)

    pre: list[tuple[float, float, list[str]]] = []
    left: list[tuple[float, float, list[str]]] = []
    right: list[tuple[float, float, list[str]]] = []
    post: list[tuple[float, float, list[str]]] = []
    for item in items:
        if item["dropcap"]:
            continue
        y0 = float(item["y"])
        x0 = float(item["x"])
        rendered = list(item["rendered"])  # type: ignore[list-item]
        kind = str(item["kind"])
        if kind == "full" and y0 < 90:
            pre.append((y0, x0, rendered))
        elif kind == "left":
            left.append((y0, x0, rendered))
        elif kind == "right":
            right.append((y0, x0, rendered))
        else:
            post.append((y0, x0, rendered))

    out: list[str] = []
    for bucket in (pre, left):
        for _, _, rendered in sorted(bucket, key=lambda item: (item[0], item[1])):
            out.extend(rendered)
            out.append("")

    merge = sorted(post + right, key=lambda item: (item[0], item[1]))
    for _, _, rendered in merge:
        out.extend(rendered)
        out.append("")

    while out and not out[-1].strip():
        out.pop()
    return out


def chapters_from_toc(doc: fitz.Document) -> list[Chapter]:
    chapters: list[Chapter] = []
    for level, title, page in doc.get_toc():
        if level == 1 and title.lower().startswith("chapter "):
            chapters.append(Chapter(title=chapter_title_from_toc(title), start_page=page))
        elif level == 1 and title.lower().startswith("appendix "):
            chapters.append(Chapter(title=chapter_title_from_toc(title), start_page=page))
    if not chapters:
        raise SystemExit("No top-level chapters found in PDF TOC.")
    return chapters


def write_book(pdf_path: Path, out_dir: Path) -> None:
    doc = fitz.open(pdf_path)
    chapters = chapters_from_toc(doc)
    shutil.rmtree(out_dir, ignore_errors=True)
    chapter_dir = out_dir / "chapters"
    chapter_dir.mkdir(parents=True, exist_ok=True)

    assembled: list[str] = [f"# {pdf_path.stem}", ""]

    for idx, chapter in enumerate(chapters):
        start_page = chapter.start_page - 1
        end_page = chapters[idx + 1].start_page - 2 if idx + 1 < len(chapters) else doc.page_count - 1
        chapter_lines: list[str] = [f"# {chapter.title}", ""]
        for pno in range(start_page, end_page + 1):
            page = doc[pno]
            page_lines = extract_page(page, chapter.title)
            if page_lines:
                chapter_lines.extend(page_lines)
                chapter_lines.append("")
        while chapter_lines and not chapter_lines[-1].strip():
            chapter_lines.pop()
        chapter_lines.append("")

        filename = f"{idx + 1:02d}-{slugify(chapter.title)}.md"
        (chapter_dir / filename).write_text("\n".join(chapter_lines).rstrip() + "\n", encoding="utf-8")
        assembled.extend(chapter_lines)

    (out_dir / "manuscript.md").write_text("\n".join(assembled).rstrip() + "\n", encoding="utf-8")
    (out_dir / "README.md").write_text(
        f"# {pdf_path.stem}\n\n"
        f"- Source PDF: `{pdf_path}`\n"
        f"- Chapters: `{chapter_dir}`\n"
        f"- Assembled manuscript: `manuscript.md`\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Column-aware PDF to markdown extractor")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("out_dir", type=Path)
    args = parser.parse_args()
    write_book(args.pdf, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
