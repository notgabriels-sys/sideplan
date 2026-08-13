"""Portable declared physical-release side-plan review artifacts."""

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from .service import SideAssessment, SidePlanAssessment, SideTrackAssessment


@dataclass(frozen=True)
class BundleFiles:
    report_path: Path
    sequence_path: Path
    manifest_path: Path


def write_bundle(*, assessment: SidePlanAssessment, output_dir: Path) -> BundleFiles:
    """Write one new local side-plan review bundle from declared values only."""
    _validate_output_dir(output_dir)
    output_dir.mkdir()
    report_path = output_dir / "SIDE_PLAN.md"
    sequence_path = output_dir / "side-sequence.csv"
    manifest_path = output_dir / "manifest.json"
    _write_report(assessment, report_path)
    _write_sequence_csv(assessment, sequence_path)
    _write_manifest(assessment, manifest_path, (report_path, sequence_path))
    return BundleFiles(
        report_path=report_path,
        sequence_path=sequence_path,
        manifest_path=manifest_path,
    )


def _validate_output_dir(output_dir: Path) -> None:
    if output_dir.exists():
        raise ValueError("output_dir must not already exist")
    if not output_dir.parent.is_dir():
        raise ValueError("output_dir parent must be an existing directory")


def _write_report(assessment: SidePlanAssessment, path: Path) -> None:
    plan = assessment.plan
    lines = [
        "# Declared physical-release side plan",
        "",
        "## Boundary",
        "",
        f"`{assessment.status}`",
        "",
        (
            "This is arithmetic over durations, reserves, and side limits supplied in this plan. "
            "It does not read or time audio, verify a master, evaluate a cut, establish pressing "
            "or manufacturing feasibility, or confirm any release-readiness state."
        ),
        "",
        "## Declared release context",
        "",
        f"- Title: {plan.title}",
        f"- Primary artist: {plan.primary_artist}",
        f"- Format label: {plan.format_label}",
        f"- Requirements basis: {plan.requirements_basis}",
        f"- Sides needing review: {assessment.problem_side_count}",
        f"- Plan SHA-256: `{assessment.plan_sha256}`",
        "",
        "## Declared side sequence",
        "",
    ]
    for side in assessment.sides:
        lines.extend(_side_markdown(side))
    lines.extend(
        [
            "## Before any separate cutting or manufacturing action",
            "",
            "- Confirm the actual selected master files, their duration, and their intended order separately.",
            "- Confirm technical/mastering/cutting/manufacturing requirements with the relevant engineer or plant independently.",
            "- Treat a side within its declared envelope as arithmetic only, not proof it is safe to cut or press.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def _side_markdown(side: SideAssessment) -> list[str]:
    lines = [
        f"### {side.number:02d}. {side.label}",
        "",
        f"- Side ID: `{side.identifier}`",
        f"- Declared side status: `{side.status}`",
        f"- Declared maximum duration: {_format_duration(side.max_duration_seconds)}",
        f"- Declared reserve: {side.reserve_seconds}s",
        f"- Declared program capacity: {_format_duration(side.program_capacity_seconds)}",
        f"- Declared track total: {_format_duration(side.program_duration_seconds)}",
        f"- Declared remaining: {_format_signed_duration(side.remaining_seconds)}",
        "",
        "| Position | Track ID | Title | Declared duration |",
        "| ---: | --- | --- | ---: |",
    ]
    if not side.tracks:
        lines.extend(["|  |  | No declared tracks |  |", ""])
        return lines
    for track in side.tracks:
        lines.append(
            "| "
            f"{track.position} | {_markdown_cell(track.identifier)} | "
            f"{_markdown_cell(track.title)} | {_format_duration(track.duration_seconds)} |"
        )
    lines.append("")
    return lines


def _write_sequence_csv(assessment: SidePlanAssessment, path: Path) -> None:
    fieldnames = [
        "side_number",
        "side_id",
        "side_label",
        "side_status",
        "declared_max_duration",
        "declared_reserve_seconds",
        "declared_program_capacity",
        "declared_program_duration",
        "remaining_seconds",
        "track_position",
        "track_id",
        "track_title",
        "declared_track_duration",
        "notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for side in assessment.sides:
            if not side.tracks:
                writer.writerow(_side_row(side))
                continue
            for track in side.tracks:
                writer.writerow(_side_row(side, track))


def _write_manifest(
    assessment: SidePlanAssessment, path: Path, artifacts: tuple[Path, Path]
) -> None:
    payload = {
        "status": assessment.status,
        "release": {
            "title": assessment.plan.title,
            "primary_artist": assessment.plan.primary_artist,
            "format_label": assessment.plan.format_label,
            "requirements_basis": assessment.plan.requirements_basis,
        },
        "problem_side_count": assessment.problem_side_count,
        "plan_sha256": assessment.plan_sha256,
        "sides": [_manifest_side(side) for side in assessment.sides],
        "artifacts": [artifact.name for artifact in artifacts],
        "artifact_sha256": {
            artifact.name: hashlib.sha256(artifact.read_bytes()).hexdigest()
            for artifact in artifacts
        },
    }
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _side_row(
    side: SideAssessment, track: SideTrackAssessment | None = None
) -> dict[str, object]:
    return {
        "side_number": side.number,
        "side_id": side.identifier,
        "side_label": side.label,
        "side_status": side.status,
        "declared_max_duration": _format_duration(side.max_duration_seconds),
        "declared_reserve_seconds": side.reserve_seconds,
        "declared_program_capacity": _format_duration(side.program_capacity_seconds),
        "declared_program_duration": _format_duration(side.program_duration_seconds),
        "remaining_seconds": side.remaining_seconds,
        "track_position": "" if track is None else track.position,
        "track_id": "" if track is None else track.identifier,
        "track_title": "" if track is None else track.title,
        "declared_track_duration": ""
        if track is None
        else _format_duration(track.duration_seconds),
        "notes": "" if track is None else track.notes,
    }


def _manifest_side(side: SideAssessment) -> dict[str, object]:
    return {
        "id": side.identifier,
        "number": side.number,
        "label": side.label,
        "status": side.status,
        "max_duration_seconds": side.max_duration_seconds,
        "reserve_seconds": side.reserve_seconds,
        "program_capacity_seconds": side.program_capacity_seconds,
        "program_duration_seconds": side.program_duration_seconds,
        "remaining_seconds": side.remaining_seconds,
        "tracks": [
            {
                "id": track.identifier,
                "position": track.position,
                "title": track.title,
                "duration_seconds": track.duration_seconds,
                "notes": track.notes,
            }
            for track in side.tracks
        ],
    }


def _format_duration(total_seconds: int) -> str:
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def _format_signed_duration(total_seconds: int) -> str:
    if total_seconds < 0:
        return f"-{_format_duration(-total_seconds)}"
    return _format_duration(total_seconds)


def _markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
