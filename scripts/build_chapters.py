from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from novel2script.chaptering import split_into_chapters, write_jsonl


def infer_genre_from_library(source_slug: str) -> str | None:
    metadata_path = PROJECT_ROOT / "data" / "corpus" / "metadata.json"
    if not metadata_path.exists():
        return None
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    for book in metadata.get("books", []):
        if book.get("slug") == source_slug:
            genre = book.get("genre")
            if genre in {"poetry", "prose", "novel"}:
                return str(genre)
    return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Split a source text into genre-aware units.")
    parser.add_argument("input_path", help="Path to the source txt file.")
    parser.add_argument(
        "--output-dir",
        default="data/chapters",
        help="Directory for chapter JSONL output.",
    )
    parser.add_argument(
        "--language",
        choices=("zh", "en"),
        default=None,
        help="Force a language if auto detection is wrong.",
    )
    parser.add_argument(
        "--genre",
        choices=("novel", "prose", "poetry"),
        default=None,
        help="Force a genre if auto detection is wrong.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = Path(args.input_path)
    source_slug = input_path.stem
    text = input_path.read_text(encoding="utf-8-sig")
    detected_genre = args.genre or infer_genre_from_library(source_slug)
    chapters = split_into_chapters(
        text=text,
        source_slug=source_slug,
        language=args.language,
        genre=detected_genre,
    )

    output_dir = Path(args.output_dir) / chapters[0].language
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{source_slug}.jsonl"
    write_jsonl(chapters, output_path)

    manifest_path = output_dir / f"{source_slug}.manifest.json"
    manifest = {
        "source_path": str(input_path),
        "output_path": str(output_path),
        "language": chapters[0].language,
        "chapter_count": len(chapters),
        "unit_count": len(chapters),
        "genre": chapters[0].genre,
        "unit_type": chapters[0].unit_type,
        "unit_label": chapters[0].unit_label,
        "segmentation_mode": chapters[0].segmentation_mode,
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8-sig",
    )
    print(
        f"Built {len(chapters)} {chapters[0].unit_label} -> {output_path} "
        f"(genre={chapters[0].genre}, mode={chapters[0].segmentation_mode})"
    )


if __name__ == "__main__":
    main()
