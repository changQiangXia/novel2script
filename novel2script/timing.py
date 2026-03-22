from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_iso(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def utc_run_id() -> str:
    return utc_now().strftime("%Y%m%dT%H%M%S%fZ")


@dataclass
class Stopwatch:
    started_at: datetime = field(default_factory=utc_now)
    started_perf: float = field(default_factory=time.perf_counter)
    finished_at: datetime | None = None
    finished_perf: float | None = None

    @classmethod
    def start(cls) -> "Stopwatch":
        return cls()

    def stop(self) -> "Stopwatch":
        if self.finished_at is None:
            self.finished_at = utc_now()
            self.finished_perf = time.perf_counter()
        return self

    @property
    def duration_ms(self) -> int | None:
        if self.finished_perf is None:
            return None
        return int((self.finished_perf - self.started_perf) * 1000)

    @property
    def started_at_iso(self) -> str:
        return utc_iso(self.started_at)

    @property
    def finished_at_iso(self) -> str | None:
        if self.finished_at is None:
            return None
        return utc_iso(self.finished_at)
