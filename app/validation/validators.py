import math
import re
from typing import Any

from app.core.errors import APIError

IDENTIFIER_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
RESERVED_NODE_PROPERTIES = set()
RESERVED_REL_PROPERTIES = {"source_id", "target_id", "type"}
MAX_PROPERTIES = 100
MAX_STRING_LENGTH = 16_384


def validate_identifier(value: str, description: str = "identifier") -> str:
    if not isinstance(value, str) or not IDENTIFIER_RE.fullmatch(value):
        raise ValueError(
            f"Invalid {description}. Use 1-64 characters, start with a letter, "
            "and contain only letters, numbers, and underscores."
        )
    if value == "GraphNode":
        raise ValueError("'GraphNode' is reserved for internal use")
    return value


def validate_labels(labels: list[str]) -> list[str]:
    if not labels:
        raise ValueError("At least one label is required")
    if len(labels) != len(set(labels)):
        raise ValueError("Labels must be unique")
    return [validate_identifier(label, "label") for label in labels]


def _validate_value(value: Any, path: str) -> None:
    # Neo4j properties support primitive values and homogeneous lists of primitives,
    # not nested maps, nulls, or arbitrary nested JSON.
    if value is None:
        raise ValueError(f"{path}: null values are not supported; omit the property instead")
    if isinstance(value, bool) or isinstance(value, (str, int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{path}: NaN and infinity are not supported")
        if isinstance(value, str) and len(value) > MAX_STRING_LENGTH:
            raise ValueError(f"{path}: string exceeds {MAX_STRING_LENGTH} characters")
        return
    if isinstance(value, list):
        if not value:
            return
        if any(item is None or isinstance(item, (dict, list)) for item in value):
            raise ValueError(f"{path}: arrays must contain only non-null primitive values")
        types = {type(item) for item in value}
        if len(types) > 1 and not types.issubset({int, float}):
            raise ValueError(f"{path}: arrays must contain values of a compatible type")
        for index, item in enumerate(value):
            _validate_value(item, f"{path}[{index}]")
        return
    raise ValueError(f"{path}: unsupported value type {type(value).__name__}")


def validate_properties(
    properties: dict[str, Any],
    reserved_keys: set[str] | None = None,
) -> dict[str, Any]:
    if len(properties) > MAX_PROPERTIES:
        raise ValueError(f"At most {MAX_PROPERTIES} properties are allowed")
    reserved = reserved_keys if reserved_keys is not None else set() # <--- Changed to set()
    for key, value in properties.items():
        if not isinstance(key, str) or not key or len(key) > 128:
            raise ValueError("Property names must be non-empty strings of at most 128 characters")
        if key in reserved:
            raise ValueError(f"'{key}' is a reserved property")
        _validate_value(value, key)
    return properties
