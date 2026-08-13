"""Tests for portable declared physical-release side-plan artifacts."""

import csv
import hashlib
import importlib
import json

import pytest

from sideplan.service import assess


def test_side_report_module_is_available():
    """The package exposes a report writer separate from assessment logic."""
    try:
        module = importlib.import_module("sideplan.report")
    except ModuleNotFoundError:
        module = None

    assert module is not None


def test_writes_an_explicitly_incomplete_declared_side_plan_bundle(tmp_path):
    """An over-capacity side is documented rather than presented as manufacturing-ready."""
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
reserve_seconds = 30

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "06:00"

[[tracks]]
id = "closing-signal"
side_id = "A"
position = 2
title = "Closing Signal"
duration = "04:00"
notes = "Declared duration only."
""".lstrip(),
        encoding="utf-8",
    )
    assessment = assess(plan_path)
    report = importlib.import_module("sideplan.report")
    write_bundle = getattr(report, "write_bundle", None)

    assert callable(write_bundle)
    output = tmp_path / "side-review"
    files = write_bundle(assessment=assessment, output_dir=output)
    assert files.report_path.name == "SIDE_PLAN.md"
    assert files.sequence_path.name == "side-sequence.csv"
    assert files.manifest_path.name == "manifest.json"

    rendered = files.report_path.read_text(encoding="utf-8")
    assert assessment.status in rendered
    assert "Side A" in rendered
    assert "-00:30" in rendered
    assert "Opening Signal" in rendered
    assert str(plan_path) not in rendered

    with files.sequence_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[1] == {
        "side_number": "1",
        "side_id": "A",
        "side_label": "Side A",
        "side_status": "exceeds_declared_envelope",
        "declared_max_duration": "10:00",
        "declared_reserve_seconds": "30",
        "declared_program_capacity": "09:30",
        "declared_program_duration": "10:00",
        "remaining_seconds": "-30",
        "track_position": "2",
        "track_id": "closing-signal",
        "track_title": "Closing Signal",
        "declared_track_duration": "04:00",
        "notes": "Declared duration only.",
    }

    manifest = json.loads(files.manifest_path.read_text(encoding="utf-8"))
    assert manifest["status"] == assessment.status
    assert manifest["plan_sha256"] == hashlib.sha256(plan_path.read_bytes()).hexdigest()
    assert manifest["artifacts"] == ["SIDE_PLAN.md", "side-sequence.csv"]
    assert str(plan_path) not in json.dumps(manifest)


def test_refuses_to_replace_an_existing_side_plan_review_directory(tmp_path):
    """A build must not overwrite a prior declared physical-release plan."""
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

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "05:00"
""".lstrip(),
        encoding="utf-8",
    )
    output = tmp_path / "existing-side-review"
    output.mkdir()
    report = importlib.import_module("sideplan.report")

    with pytest.raises(ValueError, match="must not already exist"):
        report.write_bundle(assessment=assess(plan_path), output_dir=output)

    assert list(output.iterdir()) == []
