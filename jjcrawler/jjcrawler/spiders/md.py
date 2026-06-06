from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable


def safe_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n\n".join(str(x).strip() for x in value if str(x).strip())
    return str(value).strip()


def safe_filename(name: str, limit: int = 100) -> str:
    name = safe_text(name)
    name = re.sub(r'[\\/:*?"<>|]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name[:limit] or "untitled"


def write_intro_md(directory: Path, novel: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [f"# {safe_text(novel.get('title'))}", ""]

    desc = novel.get("desc") or []
    if desc:
        lines.extend(["## 文案", ""])
        for paragraph in desc:
            paragraph = safe_text(paragraph)
            if paragraph:
                lines.extend([paragraph, ""])

    tags = novel.get("tag_list") or []
    if tags:
        lines.extend(["## 内容标签", "", "、".join(safe_text(x) for x in tags if safe_text(x)), ""])

    oneliner = safe_text(novel.get("oneliner"))
    if oneliner:
        lines.extend(["## 一句话简介", "", oneliner, ""])

    meaning = safe_text(novel.get("meaning"))
    if meaning:
        lines.extend(["## 立意", "", meaning, ""])

    (directory / "0000_intro.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_chapter_md(directory: Path, chapter: dict) -> None:
    chapters_dir = directory / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)

    chapter_id = safe_text(chapter.get("id")) or "0"
    chapter_title = safe_text(chapter.get("title")) or f"第{chapter_id}章"

    try:
        chapter_num = int(chapter_id)
    except ValueError:
        chapter_num = 0

    output_name = f"{chapter_num:04d}_{safe_filename(chapter_title)}.md"
    output_path = chapters_dir / output_name

    heading = f"第{chapter_id}章 {chapter_title}" if chapter_id != "0" else chapter_title
    lines: list[str] = [f"## {heading}", ""]

    for paragraph in chapter.get("body") or []:
        paragraph = safe_text(paragraph)
        if paragraph:
            lines.extend([paragraph, ""])

    output_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _chapter_sort_key(path: Path) -> tuple[int, str]:
    match = re.match(r"(\d+)_", path.name)
    if match:
        return int(match.group(1)), path.name
    return 10**9, path.name


def merge_markdown(directory: Path) -> Path | None:
    intro_path = directory / "0000_intro.md"
    chapters_dir = directory / "chapters"
    if not chapters_dir.exists():
        return None

    chapter_files = sorted(chapters_dir.glob("*.md"), key=_chapter_sort_key)
    if not chapter_files:
        return None

    parts: list[str] = []
    if intro_path.exists():
        intro_text = intro_path.read_text(encoding="utf-8").strip()
        if intro_text:
            parts.append(intro_text)

    for chapter_file in chapter_files:
        text = chapter_file.read_text(encoding="utf-8").strip()
        if text:
            parts.append(text)

    output_path = directory / f"{safe_filename(directory.name)}.md"
    output_path.write_text("\n\n".join(parts).rstrip() + "\n", encoding="utf-8")
    return output_path
