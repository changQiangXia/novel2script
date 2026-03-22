from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from novel2script.config import settings
from novel2script.normalize import normalize_model_text
from novel2script.prompts import (
    ADAPTATION_PROMPT_VERSIONS,
    REPAIR_PROMPT_VERSION,
    build_adaptation_system_prompt,
    build_adaptation_user_prompt,
    build_repair_user_prompt,
)
from novel2script.qwen_client import QwenClient, parse_json_payload
from novel2script.schemas import GeneratedAdaptation, RunRecord
from novel2script.storage import DATA_ROOT, chapter_prefix, find_latest_by_prefix, load_jsonl_entry, read_json
from novel2script.timing import Stopwatch, utc_run_id


AdaptationMode = Literal["theatre", "screen"]

ASCII_WORD_RE = re.compile(r"[A-Za-z]{2,}")


@dataclass(frozen=True)
class AdaptationContext:
    chapters_file: Path
    chapter_index: int
    chapter_payload: dict[str, Any]
    truncated: bool
    analysis_payload: dict[str, Any]
    critique_payload: dict[str, Any] | None
    output_dir: Path


@dataclass(frozen=True)
class AdaptationExecutionResult:
    target_key: str
    structured_path: Path
    run_path: Path
    run_record: RunRecord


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


def _check_no_ascii(field_name: str, text: str) -> list[str]:
    if ASCII_WORD_RE.search(text):
        return [f"{field_name} 含有英文说明词"]
    return []


def validate_adaptation_quality(adaptation: GeneratedAdaptation) -> None:
    errors: list[str] = []

    label_length = len(adaptation.strategy_label.strip())
    if label_length < 4 or label_length > 8:
        errors.append("strategy_label 必须控制在 4 到 8 个汉字")

    if not 2 <= len(adaptation.scene_outline) <= 4:
        errors.append("scene_outline 必须在 2 到 4 个场面之间")

    if not 3 <= len(adaptation.tone_keywords) <= 6:
        errors.append("tone_keywords 必须在 3 到 6 项之间")

    if len(adaptation.critique_response) < 2:
        errors.append("critique_response 至少需要 2 条")

    for bucket_name, entries in adaptation.translation_actions.model_dump().items():
        if not 1 <= len(entries) <= 4:
            errors.append(f"translation_actions.{bucket_name} 必须在 1 到 4 条之间")

    explanatory_fields = {
        "strategy_label": adaptation.strategy_label,
        "strategy_focus": adaptation.strategy_focus,
        "adaptation_premise": adaptation.adaptation_premise,
        "adaptation_thesis": adaptation.adaptation_thesis,
        "version_rationale": adaptation.version_rationale,
        "signature_choice": adaptation.signature_choice,
    }
    for field_name, value in explanatory_fields.items():
        errors.extend(_check_no_ascii(field_name, value))

    for bucket_name, entries in adaptation.decision_log.model_dump().items():
        for index, entry in enumerate(entries, start=1):
            errors.extend(_check_no_ascii(f"decision_log.{bucket_name}[{index}]", entry))

    for bucket_name, entries in adaptation.translation_actions.model_dump().items():
        for index, entry in enumerate(entries, start=1):
            errors.extend(_check_no_ascii(f"translation_actions.{bucket_name}[{index}]", entry))

    for index, entry in enumerate(adaptation.critique_response, start=1):
        errors.extend(_check_no_ascii(f"critique_response[{index}]", entry))

    for index, entry in enumerate(adaptation.production_notes, start=1):
        errors.extend(_check_no_ascii(f"production_notes[{index}]", entry))

    for index, scene in enumerate(adaptation.scene_outline, start=1):
        errors.extend(_check_no_ascii(f"scene_outline[{index}].heading", scene.heading))
        errors.extend(_check_no_ascii(f"scene_outline[{index}].purpose", scene.purpose))
        errors.extend(_check_no_ascii(f"scene_outline[{index}].conflict", scene.conflict))
        errors.extend(
            _check_no_ascii(
                f"scene_outline[{index}].staging_or_visual_focus",
                scene.staging_or_visual_focus,
            )
        )

    if adaptation.source_slug.startswith("zh-") and ASCII_WORD_RE.search(adaptation.full_text):
        errors.append("full_text 含有英文说明词")

    if errors:
        raise ValueError("；".join(errors))


def make_target_key(mode: AdaptationMode, prompt_version: str) -> str:
    return f"{mode}_{prompt_version}"


def make_target_prefix(source_slug: str, chapter_index: int, mode: AdaptationMode, prompt_version: str) -> str:
    return f"{source_slug}_chapter{chapter_index:03d}_{mode}_{prompt_version}_"


def load_adaptation_context(
    chapters_file: Path,
    chapter_index: int,
    output_dir: str | Path = "data/adaptations",
) -> AdaptationContext:
    chapter_payload = load_jsonl_entry(chapters_file, chapter_index)
    raw_content = chapter_payload["content"]
    chapter_payload["content"] = raw_content[: settings.max_input_chars]
    truncated = len(raw_content) > settings.max_input_chars

    prefix = chapter_prefix(chapter_payload["source_slug"], chapter_index)
    analysis_path = find_latest_by_prefix(DATA_ROOT / "analysis" / "structured", prefix)
    if not analysis_path:
        raise FileNotFoundError(
            f"No structured analysis found for {chapter_payload['source_slug']} chapter {chapter_index}."
        )
    critique_path = find_latest_by_prefix(DATA_ROOT / "critique" / "structured", prefix)

    return AdaptationContext(
        chapters_file=chapters_file,
        chapter_index=chapter_index,
        chapter_payload=chapter_payload,
        truncated=truncated,
        analysis_payload=read_json(analysis_path),
        critique_payload=read_json(critique_path) if critique_path else None,
        output_dir=Path(output_dir),
    )


def _build_paths(context: AdaptationContext, mode: AdaptationMode, prompt_version: str) -> tuple[Path, Path, Path, Path]:
    run_id = utc_run_id()
    base_name = (
        f"{context.chapter_payload['source_slug']}_chapter{context.chapter_index:03d}_"
        f"{mode}_{prompt_version}_{run_id}"
    )
    structured_dir = context.output_dir / "structured"
    raw_dir = context.output_dir / "raw"
    runs_dir = context.output_dir / "runs"
    structured_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)

    raw_output_path = raw_dir / f"{base_name}.txt"
    repair_output_path = raw_dir / f"{base_name}.repair.txt"
    structured_path = structured_dir / f"{base_name}.json"
    run_path = runs_dir / f"{base_name}.run.json"
    return raw_output_path, repair_output_path, structured_path, run_path


def generate_adaptation(
    context: AdaptationContext,
    mode: AdaptationMode,
    prompt_version: str,
) -> AdaptationExecutionResult:
    if prompt_version not in ADAPTATION_PROMPT_VERSIONS:
        raise ValueError(f"Unsupported prompt version: {prompt_version}")

    run_timer = Stopwatch.start()
    request_ms: int | None = None
    repair_request_ms: int | None = None
    repair_attempted = False
    model_used = settings.qwen_fallback_model or settings.qwen_text_model

    raw_output_path, repair_output_path, structured_path, run_path = _build_paths(
        context,
        mode,
        prompt_version,
    )

    system_prompt = build_adaptation_system_prompt(mode, prompt_version)
    user_prompt = build_adaptation_user_prompt(
        chapter_payload=context.chapter_payload,
        analysis_payload=context.analysis_payload,
        critique_payload=context.critique_payload,
        mode=mode,
        prompt_version=prompt_version,
    )
    client = QwenClient()

    try:
        request_timer = Stopwatch.start()
        result = client.complete_json(system_prompt=system_prompt, user_prompt=user_prompt)
        request_ms = request_timer.stop().duration_ms
        raw_output_path.write_text(result.content, encoding="utf-8-sig")
        usage_payload = result.usage
        model_used = result.model_used

        try:
            parsed = parse_json_payload(result.content)
            adaptation = GeneratedAdaptation.model_validate(parsed)
            adaptation = normalize_model_text(adaptation)
            validate_adaptation_quality(adaptation)
        except (ValidationError, json.JSONDecodeError, ValueError) as validation_error:
            repair_attempted = True
            repair_timer = Stopwatch.start()
            repaired = client.complete_json(
                system_prompt=system_prompt,
                user_prompt=build_repair_user_prompt(result.content, str(validation_error)),
            )
            repair_request_ms = repair_timer.stop().duration_ms
            repair_output_path.write_text(repaired.content, encoding="utf-8-sig")
            usage_payload = merge_usage(result.usage, repaired.usage)
            model_used = repaired.model_used
            parsed = parse_json_payload(repaired.content)
            adaptation = GeneratedAdaptation.model_validate(parsed)
            adaptation = normalize_model_text(adaptation)
            validate_adaptation_quality(adaptation)

        structured_path.write_text(adaptation.model_dump_json(indent=2), encoding="utf-8-sig")
        run_timer.stop()
        run_record = RunRecord(
            input_path=str(context.chapters_file),
            output_path=str(structured_path),
            raw_output_path=str(raw_output_path),
            repair_output_path=str(repair_output_path) if repair_attempted else None,
            prompt_version=(
                f"{ADAPTATION_PROMPT_VERSIONS[prompt_version]}+{REPAIR_PROMPT_VERSION}"
                if repair_attempted
                else ADAPTATION_PROMPT_VERSIONS[prompt_version]
            ),
            model_requested=settings.qwen_text_model,
            model_used=model_used,
            status="success",
            input_chars=len(context.chapter_payload["content"]),
            truncated=context.truncated,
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
            input_path=str(context.chapters_file),
            output_path=str(structured_path),
            raw_output_path=str(raw_output_path),
            repair_output_path=str(repair_output_path) if repair_output_path.exists() else None,
            prompt_version=f"{ADAPTATION_PROMPT_VERSIONS[prompt_version]}+{REPAIR_PROMPT_VERSION}",
            model_requested=settings.qwen_text_model,
            model_used=model_used,
            status="error",
            input_chars=len(context.chapter_payload["content"]),
            truncated=context.truncated,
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
    return AdaptationExecutionResult(
        target_key=make_target_key(mode, prompt_version),
        structured_path=structured_path,
        run_path=run_path,
        run_record=run_record,
    )
