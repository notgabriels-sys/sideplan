"""Typed loading for declared physical-release side plans."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class PlanValidationError(ValueError):
    """A declared side plan is incomplete or cannot be interpreted safely."""


@dataclass(frozen=True)
class ReleaseSide:
    identifier: str
    number: int
    label: str
    max_duration_seconds: int
    reserve_seconds: int


@dataclass(frozen=True)
class PlannedTrack:
    identifier: str
    side_id: str
    position: int
    title: str
    duration_seconds: int
    notes: str


@dataclass(frozen=True)
class SidePlan:
    title: str
    primary_artist: str
    format_label: str
    requirements_basis: str
    sides: tuple[ReleaseSide, ...]
    tracks: tuple[PlannedTrack, ...]


def load_plan(path: Path) -> SidePlan:
    """Load one UTF-8 TOML declaration into typed physical-release side records."""
    return load_plan_bytes(path.read_bytes())


def load_plan_bytes(contents: bytes) -> SidePlan:
    """Load exact plan bytes so callers can retain a source fingerprint."""
    try:
        data = tomllib.loads(contents.decode("utf-8"))
    except UnicodeDecodeError as error:
        raise PlanValidationError("plan must be UTF-8 encoded TOML") from error
    release = _section(data, "release")
    plan = SidePlan(
        title=_non_empty_string(release, "title", "release.title"),
        primary_artist=_non_empty_string(
            release, "primary_artist", "release.primary_artist"
        ),
        format_label=_non_empty_string(release, "format_label", "release.format_label"),
        requirements_basis=_non_empty_string(
            release, "requirements_basis", "release.requirements_basis"
        ),
        sides=tuple(
            _side(item, index) for index, item in enumerate(_records(data, "sides"))
        ),
        tracks=tuple(
            _track(item, index) for index, item in enumerate(_records(data, "tracks"))
        ),
    )
    _validate_unique_side_ids(plan.sides)
    _validate_side_numbers(plan.sides)
    _validate_side_reserves(plan.sides)
    _validate_unique_track_ids(plan.tracks)
    _validate_track_references(plan)
    _validate_track_positions(plan.tracks)
    return plan


def _side(item: Any, index: int) -> ReleaseSide:
    name = f"sides[{index}]"
    return ReleaseSide(
        identifier=_non_empty_string(item, "id", f"{name}.id"),
        number=_positive_integer(item, "number", f"{name}.number"),
        label=_non_empty_string(item, "label", f"{name}.label"),
        max_duration_seconds=_duration_seconds(
            item, "max_duration", f"{name}.max_duration"
        ),
        reserve_seconds=_optional_nonnegative_integer(
            item, "reserve_seconds", f"{name}.reserve_seconds"
        ),
    )


def _track(item: Any, index: int) -> PlannedTrack:
    name = f"tracks[{index}]"
    return PlannedTrack(
        identifier=_non_empty_string(item, "id", f"{name}.id"),
        side_id=_non_empty_string(item, "side_id", f"{name}.side_id"),
        position=_positive_integer(item, "position", f"{name}.position"),
        title=_non_empty_string(item, "title", f"{name}.title"),
        duration_seconds=_duration_seconds(item, "duration", f"{name}.duration"),
        notes=_optional_string(item, "notes", f"{name}.notes"),
    )


def _records(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = data.get(key)
    if not isinstance(value, list) or not value:
        raise PlanValidationError(f"{key} must contain at least one TOML table")
    if not all(isinstance(item, dict) for item in value):
        raise PlanValidationError(f"{key} must be a list of TOML tables")
    return value


def _section(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise PlanValidationError(f"{key} must be a TOML table")
    return value


def _non_empty_string(section: Any, key: str, name: str) -> str:
    if not isinstance(section, dict) or key not in section:
        raise PlanValidationError(f"{name} is required")
    value = section[key]
    if not isinstance(value, str) or not value.strip():
        raise PlanValidationError(f"{name} must be a non-empty string")
    return value.strip()


def _optional_string(section: Any, key: str, name: str) -> str:
    if key not in section:
        return ""
    value = section[key]
    if not isinstance(value, str):
        raise PlanValidationError(f"{name} must be a string")
    return value.strip()


def _positive_integer(section: Any, key: str, name: str) -> int:
    if not isinstance(section, dict) or key not in section:
        raise PlanValidationError(f"{name} is required")
    value = section[key]
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise PlanValidationError(f"{name} must be a positive integer")
    return value


def _optional_nonnegative_integer(section: Any, key: str, name: str) -> int:
    if key not in section:
        return 0
    value = section[key]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise PlanValidationError(f"{name} must be a non-negative integer")
    return value


def _duration_seconds(section: Any, key: str, name: str) -> int:
    value = _non_empty_string(section, key, name)
    parts = value.split(":")
    if len(parts) == 2:
        minutes_text, seconds_text = parts
        if not minutes_text.isdecimal() or not _two_digit_time_component(seconds_text):
            raise PlanValidationError(f"{name} must use MM:SS or HH:MM:SS")
        seconds = int(minutes_text) * 60 + int(seconds_text)
    elif len(parts) == 3:
        hours_text, minutes_text, seconds_text = parts
        if (
            not hours_text.isdecimal()
            or not _two_digit_time_component(minutes_text)
            or not _two_digit_time_component(seconds_text)
        ):
            raise PlanValidationError(f"{name} must use MM:SS or HH:MM:SS")
        seconds = int(hours_text) * 3600 + int(minutes_text) * 60 + int(seconds_text)
    else:
        raise PlanValidationError(f"{name} must use MM:SS or HH:MM:SS")
    if seconds <= 0:
        raise PlanValidationError(f"{name} must be greater than zero")
    return seconds


def _two_digit_time_component(value: str) -> bool:
    return bool(re.fullmatch(r"[0-5][0-9]", value))


def _validate_unique_side_ids(sides: tuple[ReleaseSide, ...]) -> None:
    seen: set[str] = set()
    for side in sides:
        normalized = side.identifier.casefold()
        if normalized in seen:
            raise PlanValidationError("duplicate side id after case normalization")
        seen.add(normalized)


def _validate_side_numbers(sides: tuple[ReleaseSide, ...]) -> None:
    actual = sorted(side.number for side in sides)
    expected = list(range(1, len(sides) + 1))
    if actual != expected:
        raise PlanValidationError("side numbers must be contiguous from 1")


def _validate_side_reserves(sides: tuple[ReleaseSide, ...]) -> None:
    for side in sides:
        if side.reserve_seconds >= side.max_duration_seconds:
            raise PlanValidationError(
                "side reserve_seconds must be less than its max_duration"
            )


def _validate_unique_track_ids(tracks: tuple[PlannedTrack, ...]) -> None:
    seen: set[str] = set()
    for track in tracks:
        normalized = track.identifier.casefold()
        if normalized in seen:
            raise PlanValidationError("duplicate track id after case normalization")
        seen.add(normalized)


def _validate_track_references(plan: SidePlan) -> None:
    side_ids = {side.identifier.casefold() for side in plan.sides}
    for track in plan.tracks:
        if track.side_id.casefold() not in side_ids:
            raise PlanValidationError("track names an undeclared side id")


def _validate_track_positions(tracks: tuple[PlannedTrack, ...]) -> None:
    positions_by_side: dict[str, list[int]] = {}
    for track in tracks:
        side_id = track.side_id.casefold()
        positions = positions_by_side.setdefault(side_id, [])
        if track.position in positions:
            raise PlanValidationError("duplicate track position on a declared side")
        positions.append(track.position)
    for positions in positions_by_side.values():
        actual = sorted(positions)
        expected = list(range(1, len(actual) + 1))
        if actual != expected:
            raise PlanValidationError(
                "track positions on each declared side must be contiguous from 1"
            )
