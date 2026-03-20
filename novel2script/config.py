from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_env() -> None:
    for name in (".env.local", ".env"):
        env_path = PROJECT_ROOT / name
        if env_path.exists():
            load_dotenv(env_path, override=False)


_load_env()


@dataclass(frozen=True)
class Settings:
    dashscope_api_key: str | None
    dashscope_base_url: str
    qwen_text_model: str
    qwen_fallback_model: str | None
    max_input_chars: int
    temperature: float

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            dashscope_api_key=os.getenv("DASHSCOPE_API_KEY"),
            dashscope_base_url=os.getenv(
                "DASHSCOPE_BASE_URL",
                "https://dashscope.aliyuncs.com/compatible-mode/v1",
            ),
            qwen_text_model=os.getenv("QWEN_TEXT_MODEL", "qwen3.5-plus"),
            qwen_fallback_model=os.getenv("QWEN_FALLBACK_MODEL", "qwen-plus") or None,
            max_input_chars=int(os.getenv("N2S_MAX_INPUT_CHARS", "12000")),
            temperature=float(os.getenv("N2S_TEMPERATURE", "0.2")),
        )


settings = Settings.from_env()

