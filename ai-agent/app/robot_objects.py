from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


ROBOT_OBJECT_CATALOG_PATH = Path(__file__).resolve().parent / "data" / "robot_objects.yaml"


@dataclass(frozen=True)
class RobotObjectDefinition:
    canonical_name: str
    object_id: str
    display_name: str
    category: str
    max_weight_gram: int | None
    aliases: tuple[str, ...]

    def policy_item(self) -> dict[str, Any]:
        return {
            "objectId": self.object_id,
            "displayName": self.display_name,
            "robotObjectName": self.canonical_name,
            "aliases": list(self.aliases),
            "category": self.category,
            "maxWeightGram": self.max_weight_gram,
            "handoverAllowed": True,
        }


@lru_cache(maxsize=1)
def robot_object_catalog() -> tuple[RobotObjectDefinition, ...]:
    data = _load_catalog_data(ROBOT_OBJECT_CATALOG_PATH)
    objects = data.get("objects", [])
    if not isinstance(objects, list):
        return ()

    definitions: list[RobotObjectDefinition] = []
    for item in objects:
        if not isinstance(item, dict):
            continue
        name = _clean(item.get("name"))
        object_id = _clean(item.get("objectId") or item.get("object_id"))
        display_name = _clean(item.get("displayName") or item.get("display_name"))
        if not name or not object_id or not display_name:
            continue
        aliases = tuple(
            alias
            for alias in [_clean(value) for value in _as_list(item.get("aliases"))]
            if alias
        )
        definitions.append(
            RobotObjectDefinition(
                canonical_name=name,
                object_id=object_id,
                display_name=display_name,
                category=_clean(item.get("category")) or "UNKNOWN",
                max_weight_gram=_as_int(item.get("maxWeightGram") or item.get("max_weight_gram")),
                aliases=_unique((name, display_name, *aliases)),
            )
        )
    return tuple(definitions)


def robot_object_names() -> tuple[str, ...]:
    return tuple(item.canonical_name for item in robot_object_catalog())


def robot_object_policy_items() -> list[dict[str, Any]]:
    return [item.policy_item() for item in robot_object_catalog()]


def match_robot_object(value: Any) -> RobotObjectDefinition | None:
    text = _normalize(value)
    if not text:
        return None
    compact_text = _compact(text)
    candidates = [
        (item, alias, _normalize(alias), _compact(alias))
        for item in robot_object_catalog()
        for alias in item.aliases
    ]

    for item, _alias, normalized_alias, compact_alias in candidates:
        if text == normalized_alias or compact_text == compact_alias:
            return item

    for item, _alias, normalized_alias, compact_alias in sorted(
        candidates,
        key=lambda candidate: len(candidate[1]),
        reverse=True,
    ):
        if len(compact_alias) < 2:
            continue
        if normalized_alias in text or compact_alias in compact_text:
            return item
    return None


def canonical_robot_object_name(value: Any) -> str | None:
    match = match_robot_object(value)
    return match.canonical_name if match else None


def robot_object_display_name(value: Any) -> str | None:
    match = match_robot_object(value)
    return match.display_name if match else None


def robot_object_policy_candidate(value: Any) -> str:
    match = match_robot_object(value)
    if match:
        return match.display_name
    return _clean(value)


def robot_object_alias_map(*, use_display_name: bool = True) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    for item in robot_object_catalog():
        target = item.display_name if use_display_name else item.canonical_name
        for alias in item.aliases:
            alias_map[alias] = target
    return alias_map


def _load_catalog_data(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"objects": []}
    return _parse_catalog_yaml(path.read_text(encoding="utf-8"))


def _parse_catalog_yaml(text: str) -> dict[str, Any]:
    objects: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    in_objects = False

    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped == "objects:":
            in_objects = True
            continue
        if not in_objects:
            continue
        if stripped.startswith("- "):
            if current:
                objects.append(current)
            current = {}
            stripped = stripped[2:].strip()
            if stripped:
                key, value = _split_key_value(stripped)
                current[key] = _parse_scalar(value)
            continue
        if current is None:
            continue
        key, value = _split_key_value(stripped)
        current[key] = _parse_scalar(value)

    if current:
        objects.append(current)
    return {"objects": objects}


def _split_key_value(line: str) -> tuple[str, str]:
    if ":" not in line:
        return line, ""
    key, value = line.split(":", 1)
    return key.strip(), value.strip()


def _parse_scalar(value: str) -> Any:
    if value.startswith("[") and value.endswith("]"):
        return json.loads(value)
    if value.isdigit():
        return int(value)
    return value.strip("\"'")


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _as_int(value: Any) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _clean(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def _normalize(value: Any) -> str:
    return _clean(value).lower()


def _compact(value: Any) -> str:
    return _normalize(value).replace(" ", "")


def _unique(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        if value and value not in result:
            result.append(value)
    return tuple(result)
