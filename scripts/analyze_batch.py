from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from tqdm import tqdm


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch-run chapter analysis with progress bars.")
    parser.add_argument("chapters_file", help="Path to the chapter JSONL file.")
    parser.add_argument("--start", type=int, default=1, help="1-based starting chapter index.")
    parser.add_argument("--end", type=int, default=None, help="1-based ending chapter index.")
    parser.add_argument(
        "--output-dir",
        default="data/analysis",
        help="Directory where analysis outputs are stored.",
    )
    return parser.parse_args()


def count_lines(file_path: Path) -> int:
    with file_path.open("r", encoding="utf-8-sig") as handle:
        return sum(1 for _ in handle)


def main() -> None:
    args = parse_args()
    chapters_file = Path(args.chapters_file)
    total = count_lines(chapters_file)
    end = args.end or total
    end = min(end, total)

    failed: list[int] = []
    for chapter_index in tqdm(range(args.start, end + 1), desc=chapters_file.stem, ascii=True):
        command = [
            sys.executable,
            "scripts/analyze_chapter.py",
            str(chapters_file),
            "--chapter-index",
            str(chapter_index),
            "--output-dir",
            args.output_dir,
        ]
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            failed.append(chapter_index)

    if failed:
        raise SystemExit(f"Failed chapter indices: {failed}")
    print(f"Batch analysis completed for chapters {args.start} to {end}.")


if __name__ == "__main__":
    main()
