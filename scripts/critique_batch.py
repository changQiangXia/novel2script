from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from tqdm import tqdm


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch-run analysis critiques with progress bars.")
    parser.add_argument(
        "analysis_dir",
        nargs="?",
        default="data/analysis/structured",
        help="Directory containing structured analysis JSON files.",
    )
    parser.add_argument(
        "--output-dir",
        default="data/critique",
        help="Directory where critique outputs are stored.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    analysis_dir = Path(args.analysis_dir)
    files = sorted(analysis_dir.glob("*.json"))

    failed: list[str] = []
    for file_path in tqdm(files, desc=analysis_dir.name, ascii=True):
        command = [
            sys.executable,
            "scripts/critique_analysis.py",
            str(file_path),
            "--output-dir",
            args.output_dir,
        ]
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            failed.append(file_path.name)

    if failed:
        raise SystemExit(f"Failed critique files: {failed}")
    print(f"Batch critique completed for {len(files)} analysis files.")


if __name__ == "__main__":
    main()
