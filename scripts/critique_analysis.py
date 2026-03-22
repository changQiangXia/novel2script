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
from novel2script.prompts import (  # noqa: E402
    CRITIQUE_PROMPT_VERSION,
    REPAIR_PROMPT_VERSION,
    build_critique_system_prompt,
    build_critique_user_prompt,
    build_repair_user_prompt,
)
from novel2script.qwen_client import QwenClient, parse_json_payload  # noqa: E402
from novel2script.schemas import AnalysisCritique, RunRecord  # noqa: E402
from novel2script.timing import Stopwatch, utc_run_id  # noqa: E402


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


def validate_critique_quality(critique: AnalysisCritique) -> None:
    errors: list[str] = []

    errors.extend(_check_no_ascii("overall_verdict", critique.overall_verdict))
    errors.extend(_check_no_ascii("genre_assessment.genre_verdict", critique.genre_assessment.genre_verdict))

    if len(critique.genre_assessment.preserved_elements) < 2:
        errors.append("genre_assessment.preserved_elements 至少需要 2 条")
    if len(critique.genre_assessment.distorted_elements) < 2:
        errors.append("genre_assessment.distorted_elements 至少需要 2 条")
    if len(critique.genre_assessment.theatre_pressure_points) < 2:
        errors.append("genre_assessment.theatre_pressure_points 至少需要 2 条")
    if len(critique.genre_assessment.screen_pressure_points) < 2:
        errors.append("genre_assessment.screen_pressure_points 至少需要 2 条")

    for bucket_name, entries in {
        "genre_assessment.preserved_elements": critique.genre_assessment.preserved_elements,
        "genre_assessment.distorted_elements": critique.genre_assessment.distorted_elements,
        "genre_assessment.theatre_pressure_points": critique.genre_assessment.theatre_pressure_points,
        "genre_assessment.screen_pressure_points": critique.genre_assessment.screen_pressure_points,
    }.items():
        for index, entry in enumerate(entries, start=1):
            errors.extend(_check_no_ascii(f"{bucket_name}[{index}]", entry))

    for bucket_name, entries in {
        "key_findings": critique.key_findings,
        "theatre_findings": critique.theatre_findings,
        "screen_findings": critique.screen_findings,
        "revision_actions": critique.revision_actions,
    }.items():
        for index, entry in enumerate(entries, start=1):
            errors.extend(_check_no_ascii(f"{bucket_name}[{index}]", entry))

    if errors:
        raise ValueError("；".join(errors))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Critique a structured chapter analysis with Qwen.")
    parser.add_argument("analysis_path", help="Path to the structured analysis JSON.")
    parser.add_argument(
        "--output-dir",
        default="data/critique",
        help="Directory for critique outputs and run logs.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_timer = Stopwatch.start()
    request_ms: int | None = None
    repair_request_ms: int | None = None
    analysis_path = Path(args.analysis_path)
    analysis_payload = json.loads(analysis_path.read_text(encoding="utf-8-sig"))

    run_id = utc_run_id()
    base_name = analysis_path.stem + f"_{run_id}"
    output_dir = Path(args.output_dir)
    raw_dir = output_dir / "raw"
    structured_dir = output_dir / "structured"
    runs_dir = output_dir / "runs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    structured_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)

    raw_output_path = raw_dir / f"{base_name}.txt"
    structured_path = structured_dir / f"{base_name}.json"
    run_path = runs_dir / f"{base_name}.run.json"
    repair_output_path = raw_dir / f"{base_name}.repair.txt"

    client = QwenClient()
    try:
        request_timer = Stopwatch.start()
        result = client.complete_json(
            system_prompt=build_critique_system_prompt(),
            user_prompt=build_critique_user_prompt(analysis_payload),
        )
        request_ms = request_timer.stop().duration_ms
        raw_output_path.write_text(result.content, encoding="utf-8-sig")
        usage_payload = result.usage
        model_used = result.model_used
        repair_attempted = False

        try:
            parsed = parse_json_payload(result.content)
            critique = AnalysisCritique.model_validate(parsed)
            critique = normalize_model_text(critique)
            validate_critique_quality(critique)
        except (ValidationError, json.JSONDecodeError, ValueError) as validation_error:
            repair_attempted = True
            repair_timer = Stopwatch.start()
            repaired = client.complete_json(
                system_prompt=build_critique_system_prompt(),
                user_prompt=build_repair_user_prompt(result.content, str(validation_error)),
            )
            repair_request_ms = repair_timer.stop().duration_ms
            repair_output_path.write_text(repaired.content, encoding="utf-8-sig")
            usage_payload = merge_usage(result.usage, repaired.usage)
            model_used = repaired.model_used
            parsed = parse_json_payload(repaired.content)
            critique = AnalysisCritique.model_validate(parsed)
            critique = normalize_model_text(critique)
            validate_critique_quality(critique)

        structured_path.write_text(critique.model_dump_json(indent=2), encoding="utf-8-sig")
        run_timer.stop()
        run_record = RunRecord(
            input_path=str(analysis_path),
            output_path=str(structured_path),
            raw_output_path=str(raw_output_path),
            repair_output_path=str(repair_output_path) if repair_attempted else None,
            prompt_version=(
                f"{CRITIQUE_PROMPT_VERSION}+{REPAIR_PROMPT_VERSION}"
                if repair_attempted
                else CRITIQUE_PROMPT_VERSION
            ),
            model_requested=settings.qwen_text_model,
            model_used=model_used,
            status="success",
            input_chars=len(json.dumps(analysis_payload, ensure_ascii=False)),
            truncated=False,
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
            input_path=str(analysis_path),
            output_path=str(structured_path),
            raw_output_path=str(raw_output_path),
            repair_output_path=str(repair_output_path) if repair_output_path.exists() else None,
            prompt_version=f"{CRITIQUE_PROMPT_VERSION}+{REPAIR_PROMPT_VERSION}",
            model_requested=settings.qwen_text_model,
            model_used=settings.qwen_fallback_model or settings.qwen_text_model,
            status="error",
            input_chars=len(json.dumps(analysis_payload, ensure_ascii=False)),
            truncated=False,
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

    print(f"Saved critique -> {structured_path}")
    print(f"Run record -> {run_path}")


if __name__ == "__main__":
    main()
