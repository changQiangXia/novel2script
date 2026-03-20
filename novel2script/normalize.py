from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, TypeVar

from opencc import OpenCC
from pydantic import BaseModel


_converter = OpenCC("t2s")

ModelT = TypeVar("ModelT", bound=BaseModel)


def to_simplified_text(text: str) -> str:
    return _converter.convert(text)


def normalize_value(value: Any) -> Any:
    if isinstance(value, str):
        return to_simplified_text(value)
    if isinstance(value, Mapping):
        return {key: normalize_value(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray, str)):
        return [normalize_value(item) for item in value]
    return value


def normalize_model_text(model: ModelT) -> ModelT:
    normalized = normalize_value(model.model_dump())
    return model.__class__.model_validate(normalized)
