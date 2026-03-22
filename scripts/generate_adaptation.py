from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from novel2script.adaptation_service import generate_adaptation, load_adaptation_context
from novel2script.prompts import ADAPTATION_PROMPT_VERSIONS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate theatre or screen adaptation output for one chapter."
    )
    parser.add_argument("chapters_file", help="Path to the chapter JSONL file.")
    parser.add_argument("--chapter-index", type=int, default=1, help="1-based chapter index.")
    parser.add_argument("--mode", choices=("theatre", "screen"), required=True)
    parser.add_argument(
        "--prompt-version",
        choices=tuple(ADAPTATION_PROMPT_VERSIONS),
        default="v1",
    )
    parser.add_argument(
        "--output-dir",
        default="data/adaptations",
        help="Directory where adaptation outputs are stored.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    chapters_file = Path(args.chapters_file)
    context = load_adaptation_context(
        chapters_file=chapters_file,
        chapter_index=args.chapter_index,
        output_dir=args.output_dir,
    )
    result = generate_adaptation(
        context=context,
        mode=args.mode,
        prompt_version=args.prompt_version,
    )
    print(f"Saved adaptation -> {result.structured_path}")
    print(f"Run record -> {result.run_path}")


if __name__ == "__main__":
    main()
