"""Strukturprüfung von JSON anhand der vorhandenen Datenmodelle."""

import math
from dataclasses import MISSING, fields, is_dataclass
from functools import lru_cache
from types import UnionType
from typing import Any, get_args, get_origin, get_type_hints


@lru_cache
def _field_types(model: type) -> dict:
    return get_type_hints(model)


def validate_json(value: Any, expected: Any, path: str) -> None:
    """Prüft vor der Konstruktion; wandelt Daten weder um noch stillschweigend um."""
    if expected is Any:
        return
    origin = get_origin(expected)
    args = get_args(expected)
    if origin is UnionType:
        for alternative in args:
            try:
                validate_json(value, alternative, path)
            except ValueError:
                continue
            return
        raise ValueError(f"Ungültiger Wert bei {path}.")
    if is_dataclass(expected):
        if not isinstance(value, dict):
            raise ValueError(f"{path} muss ein JSON-Objekt sein.")
        hints = _field_types(expected)
        unknown = value.keys() - hints.keys()
        if unknown:
            raise ValueError(f"Unbekannte Felder bei {path}: {sorted(unknown)}")
        for field in fields(expected):
            if field.name in value:
                validate_json(value[field.name], hints[field.name], f"{path}.{field.name}")
            elif field.default is MISSING and field.default_factory is MISSING:
                raise ValueError(f"Pflichtfeld fehlt: {path}.{field.name}")
        return
    if origin in {list, tuple, set}:
        if not isinstance(value, list):
            raise ValueError(f"{path} muss eine Liste sein.")
        for index, item in enumerate(value):
            validate_json(item, args[0], f"{path}[{index}]")
        return
    if origin is dict:
        if not isinstance(value, dict):
            raise ValueError(f"{path} muss ein JSON-Objekt sein.")
        for key, item in value.items():
            validate_json(key, args[0], f"{path}: Schlüssel")
            validate_json(item, args[1], f"{path}.{key}")
        return
    if expected is float:
        try:
            valid = type(value) in {int, float} and math.isfinite(value)
        except OverflowError:
            valid = False
    else:
        valid = type(value) is expected
    if not valid:
        raise ValueError(f"Ungültiger Datentyp bei {path}.")
