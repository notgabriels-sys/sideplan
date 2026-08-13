"""Command-line interface for declared physical-release side-plan review records."""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from .report import BundleFiles, write_bundle
from .service import SidePlanAssessment, assess


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sideplan",
        description="Validate declared physical-release side-duration envelopes locally.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "build"):
        subparser = subcommands.add_parser(command)
        subparser.add_argument("plan", type=Path, help="Path to a Sideplan TOML plan")
        subparser.add_argument(
            "--json",
            action="store_true",
            help="Print a path-free machine-readable declared side-plan record",
        )
        if command == "build":
            subparser.add_argument(
                "--output",
                type=Path,
                required=True,
                help="New local directory for side-plan review artifacts",
            )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Check or build a declared side plan without reading audio or contacting external systems."""
    args = build_parser().parse_args(argv)
    try:
        assessment = assess(args.plan)
        files: BundleFiles | None = None
        if args.command == "build":
            files = write_bundle(assessment=assessment, output_dir=args.output)
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}")
        return 1

    if args.json:
        payload = _as_json(assessment)
        if files is not None:
            payload["artifacts"] = [
                files.report_path.name,
                files.sequence_path.name,
                files.manifest_path.name,
            ]
        print(json.dumps(payload, sort_keys=True))
    else:
        if files is not None:
            print(f"Built {files.report_path}")
            print(f"Built {files.sequence_path}")
            print(f"Built {files.manifest_path}")
        _print_summary(assessment)
    return 2 if assessment.status.startswith("INCOMPLETE") else 0


def _print_summary(assessment: SidePlanAssessment) -> None:
    print(assessment.status)
    print(
        f"Declared release: {assessment.plan.primary_artist} - {assessment.plan.title}"
    )
    print(f"Format label: {assessment.plan.format_label}")
    print(f"Sides needing review: {assessment.problem_side_count}")
    for side in assessment.sides:
        print(
            f"{side.label}: state={side.status} "
            f"declared_remaining_seconds={side.remaining_seconds} tracks={len(side.tracks)}"
        )
    print(
        "No actual duration, mastering, cutting, pressing, manufacturing, or release-readiness "
        "state is verified."
    )


def _as_json(assessment: SidePlanAssessment) -> dict[str, object]:
    return {
        "status": assessment.status,
        "plan_sha256": assessment.plan_sha256,
        "release": {
            "title": assessment.plan.title,
            "primary_artist": assessment.plan.primary_artist,
            "format_label": assessment.plan.format_label,
            "requirements_basis": assessment.plan.requirements_basis,
        },
        "problem_side_count": assessment.problem_side_count,
        "sides": [
            {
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
            for side in assessment.sides
        ],
        "unverified": [
            "declared durations and envelopes are not actual audio-duration or master verification",
            "cutting, pressing, manufacturing, and release readiness are not verified",
            "no audio file, person, service, or platform was contacted or changed",
        ],
    }


if __name__ == "__main__":
    raise SystemExit(main())
