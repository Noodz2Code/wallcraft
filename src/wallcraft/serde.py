"""Tolerant conversion between dataclasses and plain JSON data.

Unknown keys are ignored, missing keys take defaults and invalid values fall back to the
field default, so an old or hand-edited settings file never prevents the app from starting.
"""

from __future__ import annotations

import types
from dataclasses import MISSING, fields, is_dataclass
from enum import Enum
from typing import Any, Union, get_args, get_origin, get_type_hints

_DROP = object()


def _field_default(f) -> Any:
    if f.default is not MISSING:
        return f.default
    if f.default_factory is not MISSING:  # type: ignore[misc]
        return f.default_factory()  # type: ignore[misc]
    return None


def _coerce(tp: Any, value: Any, default: Any) -> Any:
    origin = get_origin(tp)
    try:
        if origin in (Union, types.UnionType):
            if value is None:
                return None if type(None) in get_args(tp) else default
            for arg in get_args(tp):
                if arg is type(None):
                    continue
                result = _coerce(arg, value, _DROP)
                if result is not _DROP:
                    return result
            return default
        if is_dataclass(tp):
            return from_dict(tp, value) if isinstance(value, dict) else default
        if isinstance(tp, type) and issubclass(tp, Enum):
            return tp(value)
        if origin is list:
            if not isinstance(value, list):
                return default
            (item_tp,) = get_args(tp)
            items = (_coerce(item_tp, v, _DROP) for v in value)
            return [v for v in items if v is not _DROP]
        if origin is dict:
            if not isinstance(value, dict):
                return default
            _, val_tp = get_args(tp)
            out = {}
            for k, v in value.items():
                cv = _coerce(val_tp, v, _DROP)
                if cv is not _DROP:
                    out[str(k)] = cv
            return out
        if tp is bool:
            return value if isinstance(value, bool) else default
        if tp is int:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return default
            return int(value)
        if tp is float:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return default
            return float(value)
        if tp is str:
            return value if isinstance(value, str) else default
    except (TypeError, ValueError):
        return default
    return value


def from_dict(cls: type, data: dict) -> Any:
    hints = get_type_hints(cls)
    kwargs = {}
    for f in fields(cls):
        if f.name in data:
            kwargs[f.name] = _coerce(hints[f.name], data[f.name], _field_default(f))
    return cls(**kwargs)


def to_dict(obj: Any) -> Any:
    if is_dataclass(obj):
        return {f.name: to_dict(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, list):
        return [to_dict(v) for v in obj]
    if isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    return obj
