from __future__ import annotations

import json
import re
from dataclasses import dataclass

from openai import APIError, BadRequestError, OpenAI

from novel2script.config import settings


JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


@dataclass
class QwenResult:
    content: str
    model_used: str
    usage: dict[str, int | None]


class QwenClient:
    def __init__(self) -> None:
        if not settings.dashscope_api_key:
            raise RuntimeError(
                "Missing DASHSCOPE_API_KEY. Create .env.local from .env.local.example."
            )
        self._client = OpenAI(
            api_key=settings.dashscope_api_key,
            base_url=settings.dashscope_base_url,
        )

    def _request(self, model: str, system_prompt: str, user_prompt: str) -> QwenResult:
        response = self._client.chat.completions.create(
            model=model,
            temperature=settings.temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        usage = response.usage
        usage_payload = {
            "input_tokens": getattr(usage, "prompt_tokens", None),
            "output_tokens": getattr(usage, "completion_tokens", None),
            "total_tokens": getattr(usage, "total_tokens", None),
        }
        content = response.choices[0].message.content or ""
        return QwenResult(content=content, model_used=response.model or model, usage=usage_payload)

    def complete_json(self, system_prompt: str, user_prompt: str) -> QwenResult:
        try:
            return self._request(settings.qwen_text_model, system_prompt, user_prompt)
        except BadRequestError as exc:
            if not settings.qwen_fallback_model:
                raise
            message = str(exc).lower()
            if "model" not in message:
                raise
            return self._request(settings.qwen_fallback_model, system_prompt, user_prompt)
        except APIError:
            raise


def parse_json_payload(raw_text: str) -> dict:
    candidate = raw_text.strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        match = JSON_BLOCK_RE.search(candidate)
        if not match:
            raise
        return json.loads(match.group(0))

