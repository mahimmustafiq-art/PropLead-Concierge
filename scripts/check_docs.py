#!/usr/bin/env python3
"""Check common local Markdown links and heading anchors without network access.

This dependency-free checker handles common inline and reference links, not all
CommonMark extensions or arbitrary embedded HTML. Unusual escaped reference
definitions or renderer-specific heading IDs may still need manual review.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = re.compile(r"!?\[([^\]]*)\]\[([^\]]*)\]")
SHORT_REFERENCE = re.compile(r"(?<!!)\[([^\]]+)\](?![ \t]*[\[(])")
DEFINITION = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*(<[^>]+>|\S+)", re.M)
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.M)


def _escaped(text: str, index: int) -> bool:
    slashes = 0
    index -= 1
    while index >= 0 and text[index] == "\\":
        slashes += 1
        index -= 1
    return slashes % 2 == 1


def _closing_bracket(text: str, start: int) -> int | None:
    depth = 1
    index = start + 1
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return None


def _inline_link_at(text: str, start: int):
    """Return (end offset, visible label, destination) for an inline link."""
    close_label = _closing_bracket(text, start)
    if close_label is None:
        return None
    opening = close_label + 1
    while opening < len(text) and text[opening].isspace():
        opening += 1
    if opening >= len(text) or text[opening] != "(":
        return None
    cursor = opening + 1
    while cursor < len(text) and text[cursor].isspace():
        cursor += 1
    if cursor < len(text) and text[cursor] == "<":
        dest_start = cursor + 1
        cursor = dest_start
        while cursor < len(text) and (text[cursor] != ">" or _escaped(text, cursor)):
            cursor += 1
        if cursor >= len(text):
            return None
        destination = text[dest_start:cursor]
    else:
        dest_start = cursor
        paren_depth = 0
        while cursor < len(text):
            char = text[cursor]
            if char == "\\":
                cursor += 2
                continue
            if char == "(":
                paren_depth += 1
            elif char == ")":
                if paren_depth == 0:
                    break
                paren_depth -= 1
            elif char.isspace():
                break
            cursor += 1
        destination = text[dest_start:cursor]
        destination = re.sub(r"\\(.)", r"\1", destination)
    depth = 1
    while cursor < len(text):
        char = text[cursor]
        if char == "\\":
            cursor += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return cursor + 1, text[start + 1:close_label], destination
        cursor += 1
    return None


def inline_links(content: str):
    index = 0
    while index < len(content):
        if content[index] == "[" and not _escaped(content, index):
            parsed = _inline_link_at(content, index)
            if parsed:
                end, label, destination = parsed
                yield index, end, label, destination
                index = end
                continue
        index += 1


def _plain_heading_text(text: str) -> str:
    # Keep rendered link labels while removing their destinations.
    links = list(inline_links(text))
    for start, end, label, _ in reversed(links):
        text = text[:start] + label + text[end:]
    text = re.sub(r"`+([^`]*)`+", r"\1", text)
    return re.sub(r"<[^>]*>", "", text)


def heading_anchors(content: str) -> set[str]:
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for match in HEADING.finditer(content):
        title = re.sub(r"[`*_~]", "", _plain_heading_text(match.group(1))).strip().lower()
        slug = "".join(ch for ch in title if ch in "-_" or ch.isspace() or unicodedata.category(ch)[0] in "LMN")
        slug = re.sub(r"\s+", "-", slug)
        duplicate = counts.get(slug, 0)
        counts[slug] = duplicate + 1
        anchors.add(slug if duplicate == 0 else f"{slug}-{duplicate}")
    return anchors


def markdown_links(content: str):
    """Yield target, one-based source line for inline and reference links."""
    # Ignore fenced code blocks and inline code to avoid treating examples as links.
    content = re.sub(r"(?ms)^\s*(```|~~~).*?^\s*\1\s*$", "", content)
    content = re.sub(r"`+[^`]*`+", "", content)
    definitions = {label.strip().casefold(): target.strip("<>") for label, target in DEFINITION.findall(content)}
    definition_spans = [m.span() for m in DEFINITION.finditer(content)]
    inline_spans = []
    for start, end, _, target in inline_links(content):
        inline_spans.append((start, end))
        yield target, content.count("\n", 0, start) + 1
    reference_matches = list(REFERENCE.finditer(content))
    reference_spans = [match.span() for match in reference_matches]
    for match in reference_matches:
        if any(start <= match.start() < end for start, end in definition_spans):
            continue
        label = (match.group(2) or match.group(1)).strip().casefold()
        if label in definitions:
            yield definitions[label], content.count("\n", 0, match.start()) + 1
    for match in SHORT_REFERENCE.finditer(content):
        if any(start <= match.start() < end for start, end in definition_spans):
            continue
        if any(start <= match.start() < end for start, end in reference_spans):
            continue
        if any(start <= match.start() < end for start, end in inline_spans):
            continue
        label = match.group(1).strip().casefold()
        if label in definitions:
            yield definitions[label], content.count("\n", 0, match.start()) + 1


def is_external(target: str) -> bool:
    return target.startswith("//") or bool(re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target))


def check() -> list[str]:
    errors: list[str] = []
    markdown_files = [p for p in sorted(ROOT.rglob("*.md")) if ".git" not in p.parts and "__pycache__" not in p.parts]
    anchors_by_file = {p: heading_anchors(p.read_text(encoding="utf-8")) for p in markdown_files}
    for markdown in markdown_files:
        content = markdown.read_text(encoding="utf-8")
        for target, line_no in markdown_links(content):
            if is_external(target):
                continue
            path_part, _, fragment = target.partition("#")
            path_part = unquote(path_part.split("?", 1)[0])
            destination = (markdown.parent / path_part).resolve() if path_part else markdown.resolve()
            try:
                destination.relative_to(ROOT.resolve())
            except ValueError:
                errors.append(f"{markdown.relative_to(ROOT)}:{line_no}: link escapes repository")
                continue
            if not destination.exists():
                errors.append(f"{markdown.relative_to(ROOT)}:{line_no}: missing local path {target}")
                continue
            if fragment and destination.suffix.lower() == ".md":
                target_anchor = unquote(fragment).casefold()
                anchors = anchors_by_file.get(destination)
                if anchors is None:
                    anchors = heading_anchors(destination.read_text(encoding="utf-8"))
                if target_anchor not in anchors:
                    errors.append(f"{markdown.relative_to(ROOT)}:{line_no}: missing heading anchor {target}")
    return errors


def main() -> int:
    errors = check()
    if errors:
        print("Documentation link check failed:")
        print("\n".join(errors))
        return 1
    count = sum(1 for p in ROOT.rglob("*.md") if ".git" not in p.parts and "__pycache__" not in p.parts)
    print(f"Documentation links OK ({count} Markdown files checked; local only).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
