# Sideplan

Sideplan is an offline command-line tool for recording a **declared** physical-release side sequence. It checks the arithmetic of tracks against the side-duration envelopes and reserves you supply, then builds a compact manufacturing-review layout.

It is not a mastering, cutting, or manufacturing predictor. It does not assume a universal vinyl duration limit, inspect masters, or say a record can be cut or pressed safely. Those are external, format- and material-specific decisions.

## What it does

- Loads one local TOML declaration of a release, its physical sides, and track sequence.
- Validates side IDs/numbers, track IDs, side references, duplicate/gapped positions, timecode syntax, and declared reserves.
- Calculates each side’s declared program capacity as `max_duration - reserve_seconds`.
- Compares only declared track durations to that declared capacity.
- Returns exit code `2` if a side exceeds its declared envelope or has no declared tracks.
- Builds a readable side plan, ordered side-sequence CSV, and JSON manifest with plan/artifact SHA-256 fingerprints.
- Keeps local plan/output paths out of generated artifacts and machine-readable output.

## What it never does

- Does not open, time, hash, decode, play, copy, rename, upload, or delete a master/audio file.
- Does not verify actual duration, running order, mastering, cutting level, groove spacing, pressing, manufacture, delivery, or release readiness.
- Does not impose a universal side duration or reserve. Every number comes from your own declaration.
- Does not contact a mastering engineer, cutting engineer, pressing plant, distributor, or any network service.

Every output begins with one of these statements:

```text
DECLARED SIDE PLAN - ACTUAL DURATION, MASTERING, CUTTING, PRESSING, MANUFACTURING, AND RELEASE-READINESS STATUS UNVERIFIED
```

```text
INCOMPLETE DECLARED SIDE PLAN - ONE OR MORE SIDES EXCEED THEIR DECLARED PROGRAM ENVELOPE OR HAVE NO DECLARED TRACKS; ACTUAL DURATION, MASTERING, CUTTING, PRESSING, MANUFACTURING, AND RELEASE-READINESS STATUS UNVERIFIED
```

## Install

Requires Python 3.11 or newer.

```bash
python3 -m pip install .
```

For development:

```bash
python3 -m pip install -e '.[dev]'
python3 -m pytest
```

## Create a side plan

Start from [examples/sideplan-example.toml](examples/sideplan-example.toml). It contains fictional data only.

```toml
[release]
title = "Example Release"
primary_artist = "Example Artist"
format_label = "12-inch record"
requirements_basis = "Declared side envelopes for an internal manufacturing-review draft; confirm actual masters and cutting requirements separately."

[[sides]]
id = "A"
number = 1
label = "Side A"
max_duration = "18:00"
reserve_seconds = 30 # optional, defaults to 0

[[tracks]]
id = "opening-signal"
side_id = "A"
position = 1
title = "Opening Signal"
duration = "09:30"
notes = "Optional declared context only."
```

All `sides` and `tracks` sections need at least one row. Side numbers are contiguous from `1`; track positions are contiguous from `1` on each side. IDs are case-insensitive references. A `filename` is intentionally not part of this tool: Sideplan does not inspect actual master files.

### Declared duration envelope

- `max_duration` and `duration` use `MM:SS` or `HH:MM:SS` and must be greater than zero.
- `reserve_seconds` is an optional non-negative integer and must be less than the side’s `max_duration`.
- For each side, `program_capacity = max_duration - reserve_seconds`.
- A side is locally `within_declared_envelope` when its declared track total is less than or equal to the declared capacity. That is arithmetic only, not cutting/pressing approval.

## Check without writing files

`check` validates the declaration and prints the side arithmetic. It creates no files.

```bash
sideplan check ./sides.toml
sideplan check ./sides.toml --json
```

The JSON includes the exact plan SHA-256 and no absolute plan path.

## Build a manufacturing-review bundle

`build` writes only to a **new** output directory and refuses to replace an existing one. It may build an explicitly incomplete plan so that the needed manual review is documented.

```bash
sideplan build ./sides.toml \
  --output ./reviews/example-release-sides
```

It creates:

- `SIDE_PLAN.md` — readable side totals, capacity, remaining time, sequence, and evidence boundary.
- `side-sequence.csv` — one canonical track row per side, with declared calculations repeated for review/filtering.
- `manifest.json` — structured declared values, side statuses, plan SHA-256, and hashes of the other artifacts.

For path-free machine-readable output:

```bash
sideplan build ./sides.toml \
  --output ./reviews/example-release-sides \
  --json
```

## Exit codes and interpretation

| Exit code | Meaning |
| ---: | --- |
| `0` | The local declaration is structurally consistent and each declared side has tracks within its declared envelope. This is not mastering/cutting/pressing proof. |
| `2` | The plan is structurally valid but at least one side is empty or exceeds its declared envelope. A review bundle can still be built. |
| `1` | The plan or output location is invalid; no new bundle is written. |

Before a separate cutting/manufacturing decision, confirm actual master duration/order, technical/mastering requirements, cutting guidance, manufacturing constraints, and the saved supplier/plant state independently.

## Test

```bash
python3 -m pytest
```

## License

[MIT](LICENSE)
