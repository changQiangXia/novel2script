from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from novel2script.adaptation_service import (
    AdaptationMode,
    generate_adaptation,
    load_adaptation_context,
    make_target_prefix,
)
from novel2script.schemas import AdaptationBatchRun, BatchTargetRun
from novel2script.storage import find_latest_by_prefix, read_json, write_json
from novel2script.timing import Stopwatch, utc_run_id


TARGET_SPECS: dict[str, tuple[AdaptationMode, str]] = {
    "theatre_v1": ("theatre", "v1"),
    "theatre_v2": ("theatre", "v2"),
    "screen_v1": ("screen", "v1"),
    "screen_v2": ("screen", "v2"),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate multiple adaptation versions in one Python process."
    )
    parser.add_argument("chapters_file", help="Path to the chapter JSONL file.")
    parser.add_argument("--chapter-index", type=int, default=1, help="1-based chapter index.")
    parser.add_argument(
        "--targets",
        nargs="+",
        choices=tuple(TARGET_SPECS),
        default=list(TARGET_SPECS),
        help="Target versions to generate.",
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=int(os.getenv("N2S_BATCH_MAX_WORKERS", "4")),
        help="Maximum concurrent adaptation jobs.",
    )
    parser.add_argument(
        "--output-dir",
        default="data/adaptations",
        help="Directory where adaptation outputs are stored.",
    )
    return parser.parse_args()


def build_error_target_run(output_dir: Path, source_slug: str, chapter_index: int, target: str) -> BatchTargetRun:
    mode, prompt_version = TARGET_SPECS[target]
    run_path = find_latest_by_prefix(
        output_dir / "runs",
        make_target_prefix(source_slug, chapter_index, mode, prompt_version),
    )
    run_payload = read_json(run_path) if run_path else {}
    return BatchTargetRun(
        target=target,
        mode=mode,
        prompt_version=prompt_version,
        status="error",
        duration_ms=run_payload.get("duration_ms"),
        request_ms=run_payload.get("request_ms"),
        repair_request_ms=run_payload.get("repair_request_ms"),
        output_path=run_payload.get("output_path"),
        run_path=str(run_path) if run_path else None,
        error=str(run_payload.get("error") or "Generation failed"),
    )


def main() -> None:
    args = parse_args()
    chapters_file = Path(args.chapters_file)
    context = load_adaptation_context(
        chapters_file=chapters_file,
        chapter_index=args.chapter_index,
        output_dir=args.output_dir,
    )

    requested_targets = list(dict.fromkeys(args.targets))
    max_workers = max(1, min(args.max_workers, len(requested_targets)))
    batch_timer = Stopwatch.start()

    results_by_target: dict[str, BatchTargetRun] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {}
        for target in requested_targets:
            mode, prompt_version = TARGET_SPECS[target]
            future = executor.submit(generate_adaptation, context, mode, prompt_version)
            future_map[future] = target

        for future in as_completed(future_map):
            target = future_map[future]
            try:
                result = future.result()
                record = result.run_record
                mode, prompt_version = TARGET_SPECS[target]
                results_by_target[target] = BatchTargetRun(
                    target=target,
                    mode=mode,
                    prompt_version=prompt_version,
                    status=record.status,
                    duration_ms=record.duration_ms,
                    request_ms=record.request_ms,
                    repair_request_ms=record.repair_request_ms,
                    output_path=record.output_path,
                    run_path=str(result.run_path),
                    error=record.error,
                )
            except Exception:
                results_by_target[target] = build_error_target_run(
                    output_dir=Path(args.output_dir),
                    source_slug=context.chapter_payload["source_slug"],
                    chapter_index=context.chapter_index,
                    target=target,
                )

    batch_timer.stop()
    ordered_target_runs = [results_by_target[target] for target in requested_targets]
    success_count = sum(1 for item in ordered_target_runs if item.status == "success")
    error_count = len(ordered_target_runs) - success_count
    serial_estimate_ms = sum(item.duration_ms or 0 for item in ordered_target_runs)
    saved_ms = max(serial_estimate_ms - (batch_timer.duration_ms or 0), 0)
    speedup_ratio = None
    if batch_timer.duration_ms and batch_timer.duration_ms > 0 and serial_estimate_ms > 0:
        speedup_ratio = round(serial_estimate_ms / batch_timer.duration_ms, 2)

    if success_count == len(ordered_target_runs):
        status = "success"
    elif success_count == 0:
        status = "error"
    else:
        status = "partial"

    batch_record = AdaptationBatchRun(
        source_slug=context.chapter_payload["source_slug"],
        chapter_index=context.chapter_index,
        targets=requested_targets,
        max_workers=max_workers,
        status=status,
        started_at=batch_timer.started_at_iso,
        finished_at=batch_timer.finished_at_iso or batch_timer.started_at_iso,
        duration_ms=batch_timer.duration_ms or 0,
        serial_estimate_ms=serial_estimate_ms,
        saved_ms=saved_ms,
        speedup_ratio=speedup_ratio,
        target_runs=ordered_target_runs,
    )

    batch_dir = Path(args.output_dir) / "batches"
    batch_path = batch_dir / (
        f"{context.chapter_payload['source_slug']}_chapter{context.chapter_index:03d}_{utc_run_id()}.json"
    )
    write_json(batch_path, batch_record.model_dump())

    print(f"Saved batch record -> {batch_path}")
    print(f"Completed targets -> {success_count}/{len(ordered_target_runs)}")
    print(
        "Batch timing -> "
        f"serial_estimate_ms={serial_estimate_ms} "
        f"actual_ms={batch_timer.duration_ms or 0} "
        f"speedup_ratio={speedup_ratio or 1.0}"
    )

    if error_count == len(ordered_target_runs):
        raise RuntimeError("All adaptation targets failed.")


if __name__ == "__main__":
    main()
