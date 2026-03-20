from __future__ import annotations

import json
from pathlib import Path

from novel2script.config import PROJECT_ROOT


DATA_ROOT = PROJECT_ROOT / "data"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8-sig")


def load_jsonl_entry(path: Path, index: int) -> dict:
    with path.open("r", encoding="utf-8-sig") as handle:
        for current_index, line in enumerate(handle, start=1):
            if current_index == index:
                return json.loads(line)
    raise IndexError(f"Index {index} not found in {path}")


def list_json_files(path: Path) -> list[Path]:
    if not path.exists():
        return []
    return sorted(path.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)


def find_latest_by_prefix(path: Path, prefix: str) -> Path | None:
    matches = [item for item in list_json_files(path) if item.name.startswith(prefix)]
    return matches[0] if matches else None


def chapter_prefix(source_slug: str, chapter_index: int) -> str:
    return f"{source_slug}_chapter{chapter_index:03d}_"
