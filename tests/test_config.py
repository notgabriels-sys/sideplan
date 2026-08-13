"""Tests for the declared physical-release side-plan loader."""

import importlib

import pytest


def test_side_plan_loader_module_is_available():
    """The package exposes a dedicated loader for one declared side plan."""
    try:
        module = importlib.import_module("sideplan.config")
    except ModuleNotFoundError:
        module = None

    assert module is not None


def test_loads_a_declared_two_side_sequence_with_duration_envelopes(tmp_path):
    """One local TOML declaration becomes typed sides, tracks, and exact seconds."""
    plan_path = tmp_path / "sides.toml"
    plan_path.write_text(
        """
[release]
title = "Example Release"
primary_artist = "Example Artist"
format_label = "12-inch record"
requirements_basis = "Declared side envelopes for a manufacturing-review draft; confirm the actual cut separately."

[[sides]]
id = "A"
number = 1
label = "Side A"
max_duration = "18:00"
reserve_seconds = 30

[[sides]]
id = "B"
number = 2
label = "Side B"
max_duration = "18:00"

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "06:00"
notes = "Declared duration only."

[[tracks]]
id = "closing-signal"
side_id = "B"
position = 1
title = "Closing Signal"
duration = "07:30"
""".lstrip(),
        encoding="utf-8",
    )
    config = importlib.import_module("sideplan.config")
    load_plan = getattr(config, "load_plan", None)
    load_plan_bytes = getattr(config, "load_plan_bytes", None)

    assert callable(load_plan)
    assert callable(load_plan_bytes)
    plan = load_plan(plan_path)
    assert plan.title == "Example Release"
    assert plan.format_label == "12-inch record"
    assert [
        (side.identifier, side.number, side.max_duration_seconds, side.reserve_seconds)
        for side in plan.sides
    ] == [
        ("A", 1, 1080, 30),
        ("B", 2, 1080, 0),
    ]
    assert [
        (track.identifier, track.side_id, track.position, track.duration_seconds)
        for track in plan.tracks
    ] == [
        ("opening-signal", "A", 1, 360),
        ("closing-signal", "B", 1, 450),
    ]
    assert load_plan_bytes(plan_path.read_bytes()) == plan


def test_rejects_a_track_assigned_to_an_undeclared_side(tmp_path):
    """Every planned track must name a side declared in the same plan."""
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
max_duration = "18:00"

[[tracks]]
id = "opening-signal"
side_id = "B"
position = 1
title = "Opening Signal"
duration = "06:00"
""".lstrip(),
        encoding="utf-8",
    )
    config = importlib.import_module("sideplan.config")

    with pytest.raises(config.PlanValidationError, match="undeclared side"):
        config.load_plan(plan_path)


def test_rejects_duplicate_track_positions_on_one_side(tmp_path):
    """A side sequence cannot place two declared tracks at the same position."""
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
max_duration = "18:00"

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "06:00"

[[tracks]]
id = "closing-signal"
side_id = "A"
position = 1
title = "Closing Signal"
duration = "07:30"
""".lstrip(),
        encoding="utf-8",
    )
    config = importlib.import_module("sideplan.config")

    with pytest.raises(config.PlanValidationError, match="duplicate track position"):
        config.load_plan(plan_path)


def test_rejects_noncontiguous_track_positions_on_one_side(tmp_path):
    """A declared side sequence needs positions that begin at one without gaps."""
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
max_duration = "18:00"

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "06:00"

[[tracks]]
id = "closing-signal"
side_id = "A"
position = 3
title = "Closing Signal"
duration = "07:30"
""".lstrip(),
        encoding="utf-8",
    )
    config = importlib.import_module("sideplan.config")

    with pytest.raises(config.PlanValidationError, match="contiguous"):
        config.load_plan(plan_path)


def test_rejects_a_reserve_that_consumes_the_entire_declared_side_envelope(tmp_path):
    """A side plan needs positive declared capacity after its own reserve."""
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
reserve_seconds = 600

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "05:00"
""".lstrip(),
        encoding="utf-8",
    )
    config = importlib.import_module("sideplan.config")

    with pytest.raises(config.PlanValidationError, match="reserve_seconds"):
        config.load_plan(plan_path)
