from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pydantic import ValidationError

from novel2script.config import settings
from novel2script.normalize import normalize_model_text
from novel2script.prompts import (
    ANALYSIS_PROMPT_VERSION,
    REPAIR_PROMPT_VERSION,
    build_repair_user_prompt,
    build_system_prompt,
    build_user_prompt,
)
from novel2script.qwen_client import QwenClient, parse_json_payload
from novel2script.schemas import ChapterAnalysis, RunRecord
from novel2script.timing import Stopwatch, utc_run_id


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze a chapter JSONL entry with Qwen and save structured outputs."
    )
    parser.add_argument("chapters_file", help="Path to the chapter JSONL file.")
    parser.add_argument(
        "--chapter-index",
        type=int,
        default=1,
        help="1-based chapter index inside the JSONL file.",
    )
    parser.add_argument(
        "--output-dir",
        default="data/analysis",
        help="Directory where raw outputs and parsed analysis are stored.",
    )
    return parser.parse_args()


def load_chapter(chapters_file: Path, chapter_index: int) -> dict:
    with chapters_file.open("r", encoding="utf-8-sig") as handle:
        for current_index, line in enumerate(handle, start=1):
            if current_index == chapter_index:
                return json.loads(line)
    raise IndexError(f"Chapter index {chapter_index} not found in {chapters_file}")


def merge_usage(*usage_payloads: dict[str, int | None]) -> dict[str, int | None]:
    merged: dict[str, int | None] = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }
    for payload in usage_payloads:
        for key in merged:
            value = payload.get(key)
            if value is None:
                merged[key] = None if merged[key] == 0 else merged[key]
                continue
            if merged[key] is None:
                continue
            merged[key] += value
    return merged


ASCII_WORD_RE = re.compile(r"[A-Za-z]{2,}")


def _check_no_ascii(field_name: str, text: str) -> list[str]:
    if ASCII_WORD_RE.search(text):
        return [f"{field_name} 含有英文说明词"]
    return []


def validate_analysis_quality(analysis: ChapterAnalysis) -> None:
    errors: list[str] = []

    if analysis.unit_index < 1:
        errors.append("unit_index 必须大于等于 1")

    if analysis.genre not in {"novel", "prose", "poetry"}:
        errors.append("genre 必须为 novel / prose / poetry")

    errors.extend(_check_no_ascii("summary", analysis.summary))
    errors.extend(_check_no_ascii("dramatic_question", analysis.dramatic_question))
    for index, item in enumerate(analysis.themes, start=1):
        errors.extend(_check_no_ascii(f"themes[{index}]", item))

    genre_fields = {
        "genre_profile.interpretive_axis": analysis.genre_profile.interpretive_axis,
        "genre_profile.speaker_position": analysis.genre_profile.speaker_position,
        "genre_profile.structural_driver": analysis.genre_profile.structural_driver,
        "genre_profile.rhythm_profile": analysis.genre_profile.rhythm_profile,
        "genre_profile.medium_bridge": analysis.genre_profile.medium_bridge,
    }
    for field_name, value in genre_fields.items():
        errors.extend(_check_no_ascii(field_name, value))

    if not 3 <= len(analysis.genre_profile.image_system) <= 6:
        errors.append("genre_profile.image_system 必须为 3 到 6 项")
    if not 2 <= len(analysis.genre_profile.theatre_entry_points) <= 4:
        errors.append("genre_profile.theatre_entry_points 必须为 2 到 4 项")
    if not 2 <= len(analysis.genre_profile.screen_entry_points) <= 4:
        errors.append("genre_profile.screen_entry_points 必须为 2 到 4 项")

    for index, item in enumerate(analysis.genre_profile.image_system, start=1):
        errors.extend(_check_no_ascii(f"genre_profile.image_system[{index}]", item))
    for index, item in enumerate(analysis.genre_profile.theatre_entry_points, start=1):
        errors.extend(_check_no_ascii(f"genre_profile.theatre_entry_points[{index}]", item))
    for index, item in enumerate(analysis.genre_profile.screen_entry_points, start=1):
        errors.extend(_check_no_ascii(f"genre_profile.screen_entry_points[{index}]", item))
    for index, item in enumerate(analysis.genre_profile.transfer_risks, start=1):
        errors.extend(_check_no_ascii(f"genre_profile.transfer_risks[{index}]", item))

    for index, character in enumerate(analysis.characters, start=1):
        errors.extend(_check_no_ascii(f"characters[{index}].role_in_chapter", character.role_in_chapter))
        errors.extend(_check_no_ascii(f"characters[{index}].desire", character.desire))
        errors.extend(_check_no_ascii(f"characters[{index}].obstacle", character.obstacle))
        errors.extend(_check_no_ascii(f"characters[{index}].action", character.action))
        errors.extend(_check_no_ascii(f"characters[{index}].change", character.change))

    for index, event in enumerate(analysis.events, start=1):
        errors.extend(_check_no_ascii(f"events[{index}].description", event.description))
        errors.extend(_check_no_ascii(f"events[{index}].location", event.location))
        errors.extend(_check_no_ascii(f"events[{index}].time_hint", event.time_hint))
        errors.extend(_check_no_ascii(f"events[{index}].adaptation_value", event.adaptation_value))

    theatre_fields = {
        "theatre_adaptation.core_action": analysis.theatre_adaptation.core_action,
        "theatre_adaptation.stage_space": analysis.theatre_adaptation.stage_space,
        "theatre_adaptation.dialogue_pressure": analysis.theatre_adaptation.dialogue_pressure,
        "screen_adaptation.sequence_goal": analysis.screen_adaptation.sequence_goal,
        "screen_adaptation.sound_strategy": analysis.screen_adaptation.sound_strategy,
    }
    for field_name, value in theatre_fields.items():
        errors.extend(_check_no_ascii(field_name, value))

    for index, item in enumerate(analysis.theatre_adaptation.playable_units, start=1):
        errors.extend(_check_no_ascii(f"theatre_adaptation.playable_units[{index}]", item))
    for index, item in enumerate(analysis.theatre_adaptation.theatre_risks, start=1):
        errors.extend(_check_no_ascii(f"theatre_adaptation.theatre_risks[{index}]", item))
    for index, item in enumerate(analysis.screen_adaptation.visual_motifs, start=1):
        errors.extend(_check_no_ascii(f"screen_adaptation.visual_motifs[{index}]", item))
    for index, item in enumerate(analysis.screen_adaptation.cinematic_scenes, start=1):
        errors.extend(_check_no_ascii(f"screen_adaptation.cinematic_scenes[{index}]", item))
    for index, item in enumerate(analysis.screen_adaptation.screen_risks, start=1):
        errors.extend(_check_no_ascii(f"screen_adaptation.screen_risks[{index}]", item))
    for index, item in enumerate(analysis.adaptation_judgment.keep, start=1):
        errors.extend(_check_no_ascii(f"adaptation_judgment.keep[{index}]", item))
    for index, item in enumerate(analysis.adaptation_judgment.compress, start=1):
        errors.extend(_check_no_ascii(f"adaptation_judgment.compress[{index}]", item))
    for index, item in enumerate(analysis.adaptation_judgment.reframe, start=1):
        errors.extend(_check_no_ascii(f"adaptation_judgment.reframe[{index}]", item))

    if errors:
        raise ValueError("；".join(errors))


def main() -> None:
    args = parse_args()
    run_timer = Stopwatch.start()
    request_ms: int | None = None
    repair_request_ms: int | None = None
    chapters_file = Path(args.chapters_file)
    chapter_payload = load_chapter(chapters_file, args.chapter_index)

    raw_content = chapter_payload["content"]
    truncated = len(raw_content) > settings.max_input_chars
    chapter_payload["content"] = raw_content[: settings.max_input_chars]

    run_id = utc_run_id()
    base_name = (
        f"{chapter_payload['source_slug']}_chapter{chapter_payload['chapter_index']:03d}_{run_id}"
    )
    output_dir = Path(args.output_dir)
    structured_dir = output_dir / "structured"
    raw_dir = output_dir / "raw"
    runs_dir = output_dir / "runs"
    structured_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)

    system_prompt = build_system_prompt()
    user_prompt = build_user_prompt(chapter_payload)
    client = QwenClient()

    raw_output_path = raw_dir / f"{base_name}.txt"
    structured_path = structured_dir / f"{base_name}.json"
    run_path = runs_dir / f"{base_name}.run.json"
    repair_output_path = raw_dir / f"{base_name}.repair.txt"

    try:
        request_timer = Stopwatch.start()
        result = client.complete_json(system_prompt=system_prompt, user_prompt=user_prompt)
        request_ms = request_timer.stop().duration_ms
        raw_output_path.write_text(result.content, encoding="utf-8-sig")
        usage_payload = result.usage
        repair_attempted = False
        model_used = result.model_used
        try:
            parsed = parse_json_payload(result.content)
            analysis = ChapterAnalysis.model_validate(parsed)
            analysis = normalize_model_text(analysis)
            validate_analysis_quality(analysis)
        except (ValidationError, json.JSONDecodeError, ValueError) as validation_error:
            repair_attempted = True
            repair_prompt = build_repair_user_prompt(result.content, str(validation_error))
            repair_timer = Stopwatch.start()
            repaired = client.complete_json(
                system_prompt=build_system_prompt(),
                user_prompt=repair_prompt,
            )
            repair_request_ms = repair_timer.stop().duration_ms
            repair_output_path.write_text(repaired.content, encoding="utf-8-sig")
            usage_payload = merge_usage(result.usage, repaired.usage)
            model_used = repaired.model_used
            parsed = parse_json_payload(repaired.content)
            analysis = ChapterAnalysis.model_validate(parsed)
            analysis = normalize_model_text(analysis)
            validate_analysis_quality(analysis)
        structured_path.write_text(
            analysis.model_dump_json(indent=2),
            encoding="utf-8-sig",
        )
        run_timer.stop()
        run_record = RunRecord(
            input_path=str(chapters_file),
            output_path=str(structured_path),
            raw_output_path=str(raw_output_path),
            repair_output_path=str(repair_output_path) if repair_attempted else None,
            prompt_version=(
                f"{ANALYSIS_PROMPT_VERSION}+{REPAIR_PROMPT_VERSION}"
                if repair_attempted
                else ANALYSIS_PROMPT_VERSION
            ),
            model_requested=settings.qwen_text_model,
            model_used=model_used,
            status="success",
            input_chars=len(chapter_payload["content"]),
            truncated=truncated,
            repair_attempted=repair_attempted,
            started_at=run_timer.started_at_iso,
            finished_at=run_timer.finished_at_iso,
            duration_ms=run_timer.duration_ms,
            request_ms=request_ms,
            repair_request_ms=repair_request_ms,
            usage=usage_payload,
        )
    except (ValidationError, ValueError, json.JSONDecodeError, RuntimeError, Exception) as exc:
        run_timer.stop()
        run_record = RunRecord(
            input_path=str(chapters_file),
            output_path=str(structured_path),
            raw_output_path=str(raw_output_path),
            repair_output_path=str(repair_output_path) if repair_output_path.exists() else None,
            prompt_version=f"{ANALYSIS_PROMPT_VERSION}+{REPAIR_PROMPT_VERSION}",
            model_requested=settings.qwen_text_model,
            model_used=settings.qwen_fallback_model or settings.qwen_text_model,
            status="error",
            input_chars=len(chapter_payload["content"]),
            truncated=truncated,
            repair_attempted=repair_output_path.exists(),
            started_at=run_timer.started_at_iso,
            finished_at=run_timer.finished_at_iso,
            duration_ms=run_timer.duration_ms,
            request_ms=request_ms,
            repair_request_ms=repair_request_ms,
            usage={"input_tokens": None, "output_tokens": None, "total_tokens": None},
            error=str(exc),
        )
        run_path.write_text(run_record.model_dump_json(indent=2), encoding="utf-8-sig")
        raise

    run_path.write_text(run_record.model_dump_json(indent=2), encoding="utf-8-sig")
    print(f"Saved structured analysis -> {structured_path}")
    print(f"Run record -> {run_path}")


if __name__ == "__main__":
    main()
