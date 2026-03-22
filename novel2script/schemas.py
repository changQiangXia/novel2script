from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_genre_value(value: str) -> str:
    mapping = {
        "小说": "novel",
        "novel": "novel",
        "散文": "prose",
        "prose": "prose",
        "诗歌": "poetry",
        "诗": "poetry",
        "poetry": "poetry",
    }
    return mapping.get(str(value).strip().lower(), value)


def _normalize_unit_type_value(value: str) -> str:
    mapping = {
        "章节": "chapter",
        "chapter": "chapter",
        "分节": "section",
        "section": "section",
        "文本单元": "passage",
        "段落单元": "passage",
        "passage": "passage",
        "诗节": "stanza",
        "stanza": "stanza",
    }
    return mapping.get(str(value).strip().lower(), value)


def _normalize_segmentation_mode_value(value: str) -> str:
    mapping = {
        "章回切分": "chapter-headings",
        "章节标题切分": "chapter-headings",
        "chapter-headings": "chapter-headings",
        "分节切分": "section-headings",
        "分节标题切分": "section-headings",
        "section-headings": "section-headings",
        "段簇切分": "paragraph-clusters",
        "段落簇切分": "paragraph-clusters",
        "paragraph-clusters": "paragraph-clusters",
        "诗节切分": "stanza-clusters",
        "诗节集群": "stanza-clusters",
        "stanza-clusters": "stanza-clusters",
        "整篇处理": "full-text",
        "全文处理": "full-text",
        "full-text": "full-text",
    }
    return mapping.get(str(value).strip().lower(), value)


def _normalize_mode_value(value: str) -> str:
    raw = str(value).strip().lower()
    if raw == "theatre":
        return "theatre"
    if raw == "screen":
        return "screen"

    text = str(value).strip()
    if any(token in text for token in ("舞台", "戏剧")):
        return "theatre"
    if any(token in text for token in ("银幕", "影视", "影像")):
        return "screen"
    return value


class CharacterAnalysis(BaseModel):
    name: str
    role_in_chapter: str
    desire: str
    obstacle: str
    action: str
    change: str


class EventAnalysis(BaseModel):
    order: int = Field(ge=1)
    description: str
    conflict_level: int = Field(ge=1, le=5)
    location: str
    time_hint: str
    adaptation_value: str


class TheatreAdaptation(BaseModel):
    core_action: str
    playable_units: list[str]
    stage_space: str
    dialogue_pressure: str
    theatre_risks: list[str]


class ScreenAdaptation(BaseModel):
    sequence_goal: str
    visual_motifs: list[str]
    sound_strategy: str
    cinematic_scenes: list[str]
    screen_risks: list[str]


class AdaptationJudgment(BaseModel):
    keep: list[str]
    compress: list[str]
    reframe: list[str]


class GenreProfile(BaseModel):
    interpretive_axis: str
    speaker_position: str
    structural_driver: str
    image_system: list[str]
    rhythm_profile: str
    medium_bridge: str
    theatre_entry_points: list[str]
    screen_entry_points: list[str]
    transfer_risks: list[str]


class ChapterAnalysis(BaseModel):
    genre: Literal["novel", "prose", "poetry"]
    chapter_title: str
    source_slug: str
    chapter_index: int = Field(default=1, ge=1)
    unit_title: str
    unit_index: int = Field(default=1, ge=1)
    unit_type: Literal["chapter", "section", "passage", "stanza"]
    segmentation_mode: str
    summary: str
    dramatic_question: str
    themes: list[str]
    characters: list[CharacterAnalysis]
    events: list[EventAnalysis]
    genre_profile: GenreProfile
    theatre_adaptation: TheatreAdaptation
    screen_adaptation: ScreenAdaptation
    adaptation_judgment: AdaptationJudgment

    @field_validator("genre", mode="before")
    @classmethod
    def normalize_genre(cls, value: str) -> str:
        return _normalize_genre_value(value)

    @field_validator("unit_type", mode="before")
    @classmethod
    def normalize_unit_type(cls, value: str) -> str:
        return _normalize_unit_type_value(value)

    @field_validator("segmentation_mode", mode="before")
    @classmethod
    def normalize_segmentation_mode(cls, value: str) -> str:
        return _normalize_segmentation_mode_value(value)


class GenreAssessment(BaseModel):
    genre_alignment_score: int = Field(ge=1, le=10)
    genre_verdict: str
    preserved_elements: list[str]
    distorted_elements: list[str]
    theatre_pressure_points: list[str]
    screen_pressure_points: list[str]


class AnalysisCritique(BaseModel):
    genre: Literal["novel", "prose", "poetry"]
    chapter_title: str
    source_slug: str
    chapter_index: int = Field(default=1, ge=1)
    unit_title: str | None = None
    unit_index: int | None = Field(default=None, ge=1)
    theatre_score: int = Field(ge=1, le=10)
    screen_score: int = Field(ge=1, le=10)
    structural_clarity_score: int = Field(ge=1, le=10)
    exposition_pressure_score: int = Field(ge=1, le=10)
    genre_assessment: GenreAssessment
    overall_verdict: str
    key_findings: list[str]
    theatre_findings: list[str]
    screen_findings: list[str]
    revision_actions: list[str]

    @field_validator("genre", mode="before")
    @classmethod
    def normalize_genre(cls, value: str) -> str:
        return _normalize_genre_value(value)


class AdaptationScene(BaseModel):
    scene_number: int = Field(ge=1)
    heading: str
    purpose: str
    conflict: str
    staging_or_visual_focus: str


class AdaptationDecisionLog(BaseModel):
    retain: list[str]
    compress: list[str]
    rewrite: list[str]


class TranslationActionLog(BaseModel):
    preserve: list[str]
    expand: list[str]
    shift: list[str]
    embody: list[str]


class GeneratedAdaptation(BaseModel):
    source_genre: Literal["novel", "prose", "poetry"]
    chapter_title: str
    source_slug: str
    chapter_index: int = Field(default=1, ge=1)
    mode: Literal["theatre", "screen"]
    prompt_version: str
    strategy_label: str
    strategy_focus: str
    adaptation_premise: str
    adaptation_thesis: str
    version_rationale: str
    signature_choice: str
    decision_log: AdaptationDecisionLog
    translation_actions: TranslationActionLog
    critique_response: list[str]
    tone_keywords: list[str]
    scene_outline: list[AdaptationScene]
    full_text: str
    production_notes: list[str]

    @field_validator("source_genre", mode="before")
    @classmethod
    def normalize_source_genre(cls, value: str) -> str:
        return _normalize_genre_value(value)

    @field_validator("mode", mode="before")
    @classmethod
    def normalize_mode(cls, value: str) -> str:
        return _normalize_mode_value(value)


class RunRecord(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    input_path: str
    output_path: str
    raw_output_path: str
    repair_output_path: str | None = None
    prompt_version: str
    model_requested: str
    model_used: str
    status: Literal["success", "error"]
    input_chars: int
    truncated: bool
    repair_attempted: bool = False
    started_at: str | None = None
    finished_at: str | None = None
    duration_ms: int | None = None
    request_ms: int | None = None
    repair_request_ms: int | None = None
    usage: dict[str, int | None]
    error: str | None = None


class BatchTargetRun(BaseModel):
    target: str
    mode: Literal["theatre", "screen"]
    prompt_version: str
    status: Literal["success", "error"]
    duration_ms: int | None = None
    request_ms: int | None = None
    repair_request_ms: int | None = None
    output_path: str | None = None
    run_path: str | None = None
    error: str | None = None


class AdaptationBatchRun(BaseModel):
    source_slug: str
    chapter_index: int
    targets: list[str]
    max_workers: int
    status: Literal["success", "partial", "error"]
    started_at: str
    finished_at: str
    duration_ms: int
    serial_estimate_ms: int
    saved_ms: int
    speedup_ratio: float | None = None
    target_runs: list[BatchTargetRun]
