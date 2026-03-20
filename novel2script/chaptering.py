from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal


ZH_CHAPTER_RE = re.compile(
    r"(?m)^(第[一二三四五六七八九十百千零〇两0-9]+[回章节部卷].*)$"
)
EN_CHAPTER_RE = re.compile(r"(?m)^(chapter\s+(?:[ivxlcdm]+|\d+).*)$", re.IGNORECASE)
PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n+")

TextGenre = Literal["novel", "prose", "poetry"]
UnitType = Literal["chapter", "section", "passage", "stanza"]
SegmentationMode = Literal["chapter-headings", "section-headings", "paragraph-clusters", "stanza-clusters", "full-text"]


UNIT_LABELS: dict[UnitType, str] = {
    "chapter": "章节",
    "section": "分节",
    "passage": "文本单元",
    "stanza": "诗节",
}


@dataclass(frozen=True)
class Chapter:
    chapter_index: int
    chapter_title: str
    unit_index: int
    unit_title: str
    unit_type: UnitType
    unit_label: str
    genre: TextGenre
    segmentation_mode: SegmentationMode
    language: str
    source_slug: str
    char_count: int
    content: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


def infer_language(text: str, fallback: str | None = None) -> str:
    if fallback:
        return fallback
    chinese_chars = sum(1 for ch in text[:4000] if "\u4e00" <= ch <= "\u9fff")
    return "zh" if chinese_chars > 80 else "en"


def _normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def _get_matches(text: str, language: str) -> list[re.Match[str]]:
    if language == "zh":
        return list(ZH_CHAPTER_RE.finditer(text))
    if language == "en":
        return list(EN_CHAPTER_RE.finditer(text))
    return []


def infer_genre(
    text: str,
    *,
    language: str,
    fallback: TextGenre | None = None,
) -> TextGenre:
    if fallback:
        return fallback

    normalized = _normalize_text(text)
    if _looks_like_poetry(normalized, language):
        return "poetry"

    heading_count = len(_get_matches(normalized, language))
    dialogue_density = _dialogue_density(normalized, language)
    lines = [line.strip() for line in normalized.splitlines()]
    nonempty = [line for line in lines if line]
    blank_ratio = (len(lines) - len(nonempty)) / max(len(lines), 1)
    if heading_count >= 2:
        return "novel" if dialogue_density >= 0.003 else "prose"

    if heading_count == 1:
        return "novel" if dialogue_density >= 0.006 else "prose"

    return "novel" if dialogue_density >= 0.015 and blank_ratio <= 0.12 else "prose"


def unit_label_for_type(unit_type: UnitType) -> str:
    return UNIT_LABELS[unit_type]


def _looks_like_poetry(text: str, language: str) -> bool:
    lines = [line.strip() for line in text.splitlines()]
    nonempty = [line for line in lines if line]
    if len(nonempty) < 6:
        return False

    blocks = [block for block in PARAGRAPH_SPLIT_RE.split(text) if block.strip()]
    lines_per_block = [
        len([line for line in block.splitlines() if line.strip()])
        for block in blocks
    ] or [len(nonempty)]
    average_lines_per_block = sum(lines_per_block) / len(lines_per_block)

    short_threshold = 32 if language == "zh" else 55
    short_ratio = sum(1 for line in nonempty if len(line) <= short_threshold) / len(nonempty)
    blank_ratio = (len(lines) - len(nonempty)) / max(len(lines), 1)
    average_length = sum(len(line) for line in nonempty) / len(nonempty)

    if language == "zh":
        return (
            short_ratio >= 0.72
            and blank_ratio >= 0.08
            and average_length <= 26
            and average_lines_per_block >= 2
        ) or (
            short_ratio >= 0.88
            and average_length <= 18
            and average_lines_per_block >= 2
        )

    return (
        short_ratio >= 0.3
        and blank_ratio >= 0.08
        and average_length <= 52
        and 1.8 <= average_lines_per_block <= 8
    ) or (
        short_ratio >= 0.55
        and average_length <= 40
        and average_lines_per_block >= 2
    )


def _dialogue_density(text: str, language: str) -> float:
    if language == "zh":
        dialogue_markers = (
            text.count("“")
            + text.count("”")
            + text.count("说道")
            + text.count("问道")
            + text.count("答道")
            + text.count("笑道")
        )
    else:
        lowered = text.lower()
        dialogue_markers = (
            text.count('"')
            + lowered.count(" said ")
            + lowered.count(" asked ")
            + lowered.count(" replied ")
            + lowered.count(" cried ")
        )
    return dialogue_markers / max(len(text), 1)


def _cluster_paragraphs(paragraphs: list[str], *, language: str) -> list[str]:
    if not paragraphs:
        return []

    target_chars = 900 if language == "zh" else 1800
    minimum_chars = 500 if language == "zh" else 900
    clusters: list[str] = []
    current: list[str] = []
    current_chars = 0

    for paragraph in paragraphs:
        current.append(paragraph)
        current_chars += len(paragraph)
        if current_chars >= target_chars:
            clusters.append("\n\n".join(current))
            current = []
            current_chars = 0

    if current:
        tail = "\n\n".join(current)
        if clusters and len(tail) < minimum_chars:
            clusters[-1] = f"{clusters[-1]}\n\n{tail}"
        else:
            clusters.append(tail)
    return clusters


def _build_units(
    *,
    blocks: list[str],
    titles: list[str],
    language: str,
    source_slug: str,
    genre: TextGenre,
    unit_type: UnitType,
    segmentation_mode: SegmentationMode,
) -> list[Chapter]:
    units: list[Chapter] = []
    for index, (title, block) in enumerate(zip(titles, blocks), start=1):
        cleaned = block.strip()
        if not cleaned:
            continue
        unit_label = unit_label_for_type(unit_type)
        units.append(
            Chapter(
                chapter_index=index,
                chapter_title=title,
                unit_index=index,
                unit_title=title,
                unit_type=unit_type,
                unit_label=unit_label,
                genre=genre,
                segmentation_mode=segmentation_mode,
                language=language,
                source_slug=source_slug,
                char_count=len(cleaned),
                content=cleaned,
            )
        )
    return units


def _split_by_headings(
    *,
    text: str,
    matches: list[re.Match[str]],
    language: str,
    source_slug: str,
    genre: TextGenre,
    unit_type: UnitType,
    segmentation_mode: SegmentationMode,
) -> list[Chapter]:
    blocks: list[str] = []
    titles: list[str] = []
    for index, match in enumerate(matches, start=1):
        start = match.start()
        end = matches[index].start() if index < len(matches) else len(text)
        block = text[start:end].strip()
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        titles.append(lines[0])
        blocks.append(block)

    return _build_units(
        blocks=blocks,
        titles=titles,
        language=language,
        source_slug=source_slug,
        genre=genre,
        unit_type=unit_type,
        segmentation_mode=segmentation_mode,
    )


def _split_prose(
    *,
    text: str,
    language: str,
    source_slug: str,
) -> list[Chapter]:
    matches = _get_matches(text, language)
    if len(matches) >= 2:
        return _split_by_headings(
            text=text,
            matches=matches,
            language=language,
            source_slug=source_slug,
            genre="prose",
            unit_type="section",
            segmentation_mode="section-headings",
        )

    paragraphs = [item.strip() for item in PARAGRAPH_SPLIT_RE.split(text) if item.strip()]
    clusters = _cluster_paragraphs(paragraphs, language=language)
    titles = ["全文"] if len(clusters) == 1 else [f"文本单元 {index}" for index in range(1, len(clusters) + 1)]
    return _build_units(
        blocks=clusters or [text.strip()],
        titles=titles,
        language=language,
        source_slug=source_slug,
        genre="prose",
        unit_type="passage",
        segmentation_mode="paragraph-clusters" if len(clusters) > 1 else "full-text",
    )


def _split_poetry(
    *,
    text: str,
    language: str,
    source_slug: str,
) -> list[Chapter]:
    stanzas = [item.strip() for item in PARAGRAPH_SPLIT_RE.split(text) if item.strip()]
    clusters = _cluster_paragraphs(stanzas, language=language)
    blocks = clusters or [text.strip()]
    if len(blocks) == 1:
        titles = ["全文"]
    else:
        titles = [f"诗节 {index}" for index in range(1, len(blocks) + 1)]
    return _build_units(
        blocks=blocks,
        titles=titles,
        language=language,
        source_slug=source_slug,
        genre="poetry",
        unit_type="stanza",
        segmentation_mode="stanza-clusters" if len(blocks) > 1 else "full-text",
    )


def split_into_chapters(
    text: str,
    source_slug: str,
    language: str | None = None,
    genre: TextGenre | None = None,
) -> list[Chapter]:
    text = _normalize_text(text)
    language = infer_language(text, fallback=language)
    resolved_genre = infer_genre(text, language=language, fallback=genre)
    matches = _get_matches(text, language)

    if resolved_genre == "poetry":
        return _split_poetry(text=text, language=language, source_slug=source_slug)

    if resolved_genre == "prose":
        return _split_prose(text=text, language=language, source_slug=source_slug)

    if not matches:
        cleaned = text.strip()
        return _build_units(
            blocks=[cleaned],
            titles=["全文"],
            language=language,
            source_slug=source_slug,
            genre="novel",
            unit_type="passage",
            segmentation_mode="full-text",
        )

    return _split_by_headings(
        text=text,
        matches=matches,
        language=language,
        source_slug=source_slug,
        genre="novel",
        unit_type="chapter",
        segmentation_mode="chapter-headings",
    )


def write_jsonl(chapters: list[Chapter], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = "\n".join(chapter.to_json() for chapter in chapters) + "\n"
    output_path.write_text(payload, encoding="utf-8-sig")
