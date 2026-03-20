from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from novel2script.normalize import normalize_value


TARGET_DIRS = (
    PROJECT_ROOT / "data" / "analysis" / "structured",
    PROJECT_ROOT / "data" / "critique" / "structured",
    PROJECT_ROOT / "data" / "adaptations" / "structured",
)


def normalize_file(file_path: Path) -> None:
    payload = json.loads(file_path.read_text(encoding="utf-8-sig"))
    normalized = normalize_value(payload)
    file_path.write_text(
        json.dumps(normalized, ensure_ascii=False, indent=2),
        encoding="utf-8-sig",
    )


def main() -> None:
    updated = 0
    for dir_path in TARGET_DIRS:
        if not dir_path.exists():
            continue
        for file_path in dir_path.glob("*.json"):
            normalize_file(file_path)
            updated += 1
    print(f"Normalized {updated} structured files.")


if __name__ == "__main__":
    main()
