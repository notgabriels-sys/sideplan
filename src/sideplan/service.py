"""Declared physical-release side-plan arithmetic and assessment views."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .config import PlannedTrack, ReleaseSide, SidePlan, load_plan_bytes

COMPLETE_STATUS = (
    "DECLARED SIDE PLAN - ACTUAL DURATION, MASTERING, CUTTING, PRESSING, "
    "MANUFACTURING, AND RELEASE-READINESS STATUS UNVERIFIED"
)
INCOMPLETE_STATUS = (
    "INCOMPLETE DECLARED SIDE PLAN - ONE OR MORE SIDES EXCEED THEIR DECLARED "
    "PROGRAM ENVELOPE OR HAVE NO DECLARED TRACKS; ACTUAL DURATION, MASTERING, "
    "CUTTING, PRESSING, MANUFACTURING, AND RELEASE-READINESS STATUS UNVERIFIED"
)
WITHIN_ENVELOPE = "within_declared_envelope"
EXCEEDS_ENVELOPE = "exceeds_declared_envelope"
NO_TRACKS_DECLARED = "no_tracks_declared"


@dataclass(frozen=True)
class SideTrackAssessment:
    identifier: str
    position: int
    title: str
    duration_seconds: int
    notes: str


@dataclass(frozen=True)
class SideAssessment:
    identifier: str
    number: int
    label: str
    max_duration_seconds: int
    reserve_seconds: int
    program_capacity_seconds: int
    program_duration_seconds: int
    remaining_seconds: int
    status: str
    tracks: tuple[SideTrackAssessment, ...]


@dataclass(frozen=True)
class SidePlanAssessment:
    plan: SidePlan
    plan_sha256: str
    status: str
    sides: tuple[SideAssessment, ...]

    @property
    def problem_side_count(self) -> int:
        return sum(side.status != WITHIN_ENVELOPE for side in self.sides)


def assess(plan_path: Path) -> SidePlanAssessment:
    """Calculate declared-side arithmetic without opening, timing, or altering audio files."""
    plan_bytes = plan_path.read_bytes()
    plan = load_plan_bytes(plan_bytes)
    tracks_by_side = _tracks_by_side(plan.tracks)
    sides = tuple(
        _assess_side(side, tracks_by_side.get(side.identifier.casefold(), ()))
        for side in sorted(plan.sides, key=lambda item: item.number)
    )
    incomplete = any(side.status != WITHIN_ENVELOPE for side in sides)
    return SidePlanAssessment(
        plan=plan,
        plan_sha256=hashlib.sha256(plan_bytes).hexdigest(),
        status=INCOMPLETE_STATUS if incomplete else COMPLETE_STATUS,
        sides=sides,
    )


def _tracks_by_side(
    tracks: tuple[PlannedTrack, ...],
) -> dict[str, tuple[SideTrackAssessment, ...]]:
    grouped: dict[str, list[SideTrackAssessment]] = {}
    for track in tracks:
        grouped.setdefault(track.side_id.casefold(), []).append(
            SideTrackAssessment(
                identifier=track.identifier,
                position=track.position,
                title=track.title,
                duration_seconds=track.duration_seconds,
                notes=track.notes,
            )
        )
    return {
        side_id: tuple(
            sorted(
                side_tracks,
                key=lambda item: (
                    item.position,
                    item.identifier.casefold(),
                    item.identifier,
                ),
            )
        )
        for side_id, side_tracks in grouped.items()
    }


def _assess_side(
    side: ReleaseSide, tracks: tuple[SideTrackAssessment, ...]
) -> SideAssessment:
    capacity = side.max_duration_seconds - side.reserve_seconds
    total_duration = sum(track.duration_seconds for track in tracks)
    remaining = capacity - total_duration
    if not tracks:
        status = NO_TRACKS_DECLARED
    elif remaining < 0:
        status = EXCEEDS_ENVELOPE
    else:
        status = WITHIN_ENVELOPE
    return SideAssessment(
        identifier=side.identifier,
        number=side.number,
        label=side.label,
        max_duration_seconds=side.max_duration_seconds,
        reserve_seconds=side.reserve_seconds,
        program_capacity_seconds=capacity,
        program_duration_seconds=total_duration,
        remaining_seconds=remaining,
        status=status,
        tracks=tracks,
    )
