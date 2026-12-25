"""Select historical FIRMS observations for initialization."""

import argparse
import csv
import hashlib
import json

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data/processed/firms"

INPUT = DATA / "nainital_mapped_observations.csv"

IGNITIONS = DATA / "nainital_initial_ignitions.csv"

PROVENANCE = (
    DATA / "nainital_initial_ignition_observations.csv"
)

MANIFEST = DATA / "nainital_ignition_manifest.json"

BURNABLE = frozenset({1, 2, 3, 4, 5, 8, 9, 10})

ROWS = 2456
COLS = 3782


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for block in iter(
            lambda: file.read(1048576), b""
        ):
            digest.update(block)

    return digest.hexdigest()


def parse_timestamp(value):
    timestamp = datetime.fromisoformat(value)

    require(
        timestamp.tzinfo is not None,
        "Timestamp must specify a timezone",
    )

    return timestamp.astimezone(timezone.utc)


def select(rows, start, end):
    counts = Counter()
    selected = []
    cells = defaultdict(list)

    for obs in rows:

        counts["raw"] += 1

        timestamp = parse_timestamp(
            obs["timestamp_utc"]
        )

        if obs["status"] != "domain_candidate":
            counts["rejected_mapping"] += 1
            continue

        require(
            obs["confidence"] in {"n", "h"}
            and obs["type"] == "0"
            and obs["domain"] == "1",
            "Inconsistent domain candidate",
        )

        row = int(obs["row"])
        col = int(obs["col"])
        fuel = int(obs["fuel_class"])

        require(
            0 <= row < ROWS
            and 0 <= col < COLS,
            "Candidate outside grid bounds",
        )

        require(
            1 <= fuel <= 10,
            "Invalid candidate fuel class",
        )

        if fuel not in BURNABLE:
            counts["nonburnable"] += 1
            continue

        counts["eligible_all_dates"] += 1

        if timestamp < start:
            counts["eligible_before_window"] += 1
            continue

        if timestamp >= end:
            counts["eligible_at_or_after_end"] += 1
            continue

        counts["selected_observations"] += 1

        selected.append(obs)

        cells[(row, col)].append(obs)

    counts["unique_ignition_cells"] = len(cells)

    counts["duplicate_cell_observations"] = (
        len(selected) - len(cells)
    )

    return counts, selected, cells


def test_selection():
    start = parse_timestamp(
        "2024-04-26T07:00:00+00:00"
    )

    end = parse_timestamp(
        "2024-04-26T09:00:00+00:00"
    )

    base = {
        "status": "domain_candidate",
        "confidence": "n",
        "type": "0",
        "domain": "1",
        "fuel_class": "1",
        "timestamp_utc": start.isoformat(),
        "row": "10",
        "col": "20",
    }

    def check(condition, label):
        require(condition, label)
        print("PASS:", label)

    counts, selected, cells = select(
        [base], start, end
    )

    check(
        len(cells) == 1,
        "Start boundary included",
    )

    counts, selected, cells = select(
        [{**base, "timestamp_utc": end.isoformat()}],
        start,
        end,
    )

    check(
        not cells,
        "End boundary excluded",
    )

    counts, selected, cells = select(
        [base, dict(base)], start, end
    )

    check(
        len(cells) == 1 and len(selected) == 2,
        "Duplicate ignition cell consolidated",
    )

    for code in (6, 7):

        counts, selected, cells = select(
            [{**base, "fuel_class": str(code)}],
            start,
            end,
        )

        check(
            not cells,
            f"Non-burnable fuel {code} rejected",
        )

    for code in sorted(BURNABLE):

        counts, selected, cells = select(
            [{**base, "fuel_class": str(code)}],
            start,
            end,
        )

        check(
            len(cells) == 1,
            f"Burnable fuel {code} accepted",
        )

    for status in (
        "low_confidence",
        "outside_grid",
        "excluded_domain",
        "non_vegetation",
    ):

        counts, selected, cells = select(
            [{**base, "status": status}],
            start,
            end,
        )

        check(
            not cells,
            f"Mapping rejection preserved: {status}",
        )

    for row, col in (
        (-1, 20),
        (ROWS, 20),
        (10, -1),
        (10, COLS),
    ):

        try:
            select(
                [{
                    **base,
                    "row": str(row),
                    "col": str(col),
                }],
                start,
                end,
            )

        except RuntimeError:
            print(
                "PASS: Invalid grid index rejected",
                row,
                col,
            )

        else:
            raise RuntimeError(
                "Out-of-bounds cell accepted"
            )

    print("All selection tests: PASS")


def write_csv(path, fields, rows):

    temporary = path.with_suffix(".csv.tmp")

    with temporary.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file, fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(rows)

    temporary.replace(path)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--start",
        default="2024-04-26T07:00:00+00:00",
    )

    parser.add_argument(
        "--end",
        default="2024-04-26T09:00:00+00:00",
    )

    parser.add_argument(
        "--self-test",
        action="store_true",
    )

    args = parser.parse_args()

    if args.self_test:
        test_selection()
        return

    start = parse_timestamp(args.start)
    end = parse_timestamp(args.end)

    require(start < end, "Invalid time window")

    with INPUT.open(
        encoding="utf-8", newline=""
    ) as file:

        observations = list(csv.DictReader(file))

    counts, selected, cells = select(
        observations, start, end
    )

    require(
        counts["raw"] == 10803,
        "Unexpected source observation count",
    )

    require(
        counts["eligible_all_dates"] == 4937,
        "Unexpected burnable observation count",
    )

    require(bool(cells), "No ignition cells selected")

    require(
        counts["raw"]
        == counts["rejected_mapping"]
        + counts["nonburnable"]
        + counts["eligible_all_dates"],
        "Spatial filtering accounting mismatch",
    )

    require(
        counts["eligible_all_dates"]
        == counts["eligible_before_window"]
        + counts["selected_observations"]
        + counts["eligible_at_or_after_end"],
        "Temporal filtering accounting mismatch",
    )

    for cell, records in cells.items():

        require(
            len({
                record["fuel_class"]
                for record in records
            }) == 1,
            f"Inconsistent fuel class: {cell}",
        )

    ignition_rows = [
        {"row": row, "col": col}
        for row, col in sorted(cells)
    ]

    write_csv(
        IGNITIONS,
        ["row", "col"],
        ignition_rows,
    )

    write_csv(
        PROVENANCE,
        list(selected[0]),
        selected,
    )

    metadata = {
        "experiment": "003",
        "study_area": "Nainital district",
        "crs": "EPSG:32644",
        "grid_rows": ROWS,
        "grid_cols": COLS,
        "initialization_window_start_utc":
            start.isoformat(),
        "initialization_window_end_exclusive_utc":
            end.isoformat(),
        "simulation_reference_time_utc":
            end.isoformat(),
        "accepted_confidence": ["n", "h"],
        "accepted_fire_type": 0,
        "accepted_domain": 1,
        "burnable_fuel_codes": sorted(BURNABLE),
        "initial_arrival_timestep": 0,
        "physical_timestep_minutes": None,
        "initialization_method":
            "one representative cell per detection",
        "experiment_scope":
            "district-wide multi-source correctness baseline",
        "counts": dict(counts),
        "input_file": str(INPUT.relative_to(ROOT)),
        "input_sha256": sha256(INPUT),
        "ignitions_sha256": sha256(IGNITIONS),
        "provenance_sha256": sha256(PROVENANCE),
    }

    temporary = MANIFEST.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    temporary.replace(MANIFEST)

    print("========== IGNITION SELECTION SUMMARY ==========")

    print("Window start UTC:", start)
    print("Window end UTC (exclusive):", end)

    for key, value in sorted(counts.items()):
        print(f"{key:35s}: {value}")

    print("\n========== SELECTED SATELLITES ==========")

    print(Counter(
        obs["satellite"] for obs in selected
    ))

    print("\n========== SELECTED FUEL CLASSES ==========")

    print(Counter(
        obs["fuel_class"] for obs in selected
    ))

    print("\n========== SELECTED GEOGRAPHICAL EXTENT ==========")

    for key in ("latitude", "longitude"):

        values = [
            float(obs[key]) for obs in selected
        ]

        print(key, min(values), "to", max(values))

    print("\n========== GENERATED FILES ==========")

    for path in (IGNITIONS, PROVENANCE, MANIFEST):

        print(path.relative_to(ROOT))
        print("SHA256:", sha256(path))

    print("\nFiltering accounting: PASS")

    print("HISTORICAL IGNITION SELECTION PASSED")


if __name__ == "__main__":
    main()
