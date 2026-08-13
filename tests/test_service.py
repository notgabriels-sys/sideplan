"""Tests for declared physical-release side-plan assessments."""

import hashlib
import importlib


def test_side_assessment_module_is_available():
    """The package exposes an assessment layer separate from TOML parsing."""
    try:
        module = importlib.import_module("sideplan.service")
    except ModuleNotFoundError:
        module = None

    assert module is not None


def test_assessment_calculates_declared_side_envelopes_and_flags_overruns(tmp_path):
    """Only declared durations and reserves determine local side-plan status."""
    plan_path = tmp_path / "sides.toml"
    plan_path.write_text(
        """
[release]
title = "Example Release"
primary_artist = "Example Artist"
format_label = "12-inch record"
requirements_basis = "Declared side envelopes for a manufacturing-review draft."

[[sides]]
id = "B"
number = 2
label = "Side B"
max_duration = "10:00"

[[sides]]
id = "A"
number = 1
label = "Side A"
max_duration = "10:00"
reserve_seconds = 30

[[tracks]]
id = "a-second"
side_id = "A"
position = 2
title = "A Second"
duration = "04:30"

[[tracks]]
id = "a-first"
side_id = "A"
position = 1
title = "A First"
duration = "05:00"

[[tracks]]
id = "b-first"
side_id = "B"
position = 1
title = "B First"
duration = "10:30"
""".lstrip(),
        encoding="utf-8",
    )
    service = importlib.import_module("sideplan.service")
    assess = getattr(service, "assess", None)

    assert callable(assess)
    assessment = assess(plan_path)
    assert assessment.status.startswith("INCOMPLETE DECLARED SIDE PLAN")
    assert assessment.problem_side_count == 1
    assert assessment.plan_sha256 == hashlib.sha256(plan_path.read_bytes()).hexdigest()
    assert [side.identifier for side in assessment.sides] == ["A", "B"]
    side_a, side_b = assessment.sides
    assert side_a.program_capacity_seconds == 570
    assert side_a.program_duration_seconds == 570
    assert side_a.remaining_seconds == 0
    assert side_a.status == "within_declared_envelope"
    assert [track.identifier for track in side_a.tracks] == ["a-first", "a-second"]
    assert side_b.program_capacity_seconds == 600
    assert side_b.program_duration_seconds == 630
    assert side_b.remaining_seconds == -30
    assert side_b.status == "exceeds_declared_envelope"


def test_assessment_marks_a_declared_side_without_tracks_incomplete(tmp_path):
    """An explicitly declared empty side cannot look ready for a complete sequence review."""
    plan_path = tmp_path / "sides.toml"
    plan_path.write_text(
        """
[release]
title = "Example Release"
primary_artist = "Example Artist"
format_label = "12-inch record"
requirements_basis = "Declared side envelopes for a manufacturing-review draft."

[[sides]]
id = "A"
number = 1
label = "Side A"
max_duration = "10:00"

[[sides]]
id = "B"
number = 2
label = "Side B"
max_duration = "10:00"

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "05:00"
""".lstrip(),
        encoding="utf-8",
    )
    service = importlib.import_module("sideplan.service")

    assessment = service.assess(plan_path)

    assert assessment.status.startswith("INCOMPLETE DECLARED SIDE PLAN")
    assert assessment.problem_side_count == 1
    assert assessment.sides[1].status == "no_tracks_declared"
