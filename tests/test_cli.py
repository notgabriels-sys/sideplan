"""Tests for the declared physical-release side-plan command-line interface."""

import hashlib
import importlib
import json


def test_side_cli_module_is_available():
    """The package exposes a command-line entrypoint module."""
    try:
        module = importlib.import_module("sideplan.cli")
    except ModuleNotFoundError:
        module = None

    assert module is not None


def test_check_reports_an_over_capacity_side_plan_without_writing(tmp_path, capsys):
    """An envelope overrun is non-successful and path-free without output artifacts."""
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
duration = "10:30"
""".lstrip(),
        encoding="utf-8",
    )
    cli = importlib.import_module("sideplan.cli")
    main = getattr(cli, "main", None)

    assert callable(main)
    code = main(["check", str(plan_path), "--json"])

    payload = json.loads(capsys.readouterr().out)
    assert code == 2
    assert payload["status"].startswith("INCOMPLETE DECLARED SIDE PLAN")
    assert payload["plan_sha256"] == hashlib.sha256(plan_path.read_bytes()).hexdigest()
    assert payload["problem_side_count"] == 1
    assert payload["sides"][0]["status"] == "exceeds_declared_envelope"
    assert str(plan_path) not in json.dumps(payload)


def test_build_writes_an_incomplete_side_plan_bundle_and_returns_two(tmp_path, capsys):
    """An incomplete side layout remains non-successful after its review bundle is written."""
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
duration = "10:30"
""".lstrip(),
        encoding="utf-8",
    )
    output = tmp_path / "side-review"
    cli = importlib.import_module("sideplan.cli")

    code = cli.main(["build", str(plan_path), "--output", str(output), "--json"])

    payload = json.loads(capsys.readouterr().out)
    assert code == 2
    assert payload["artifacts"] == [
        "SIDE_PLAN.md",
        "side-sequence.csv",
        "manifest.json",
    ]
    assert output.joinpath("SIDE_PLAN.md").is_file()
    assert output.joinpath("side-sequence.csv").is_file()
    assert output.joinpath("manifest.json").is_file()
    assert str(output) not in json.dumps(payload)
