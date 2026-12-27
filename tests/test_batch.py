"""Batch conversion parity (#47, ceradoc-ruby#674): `convert_many` replays
the shared mixed-batch fixture the Rust engine and TypeScript runtime use.

The fixture (`tests/fixtures/batch_mixed.json`, copied from ceradoc-rs)
carries good items on several format lanes plus an unknown target format,
with the exact per-item results: same order, same ok/output and error
code/message.
"""

import json
from pathlib import Path
import sys

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = CRATE_ROOT / "tests" / "fixtures" / "batch_mixed.json"


def first_difference(actual, expected, path="$"):
    """The first diverging value of two JSON trees, with its path."""
    if actual == expected:
        return None
    if isinstance(actual, dict) and isinstance(expected, dict):
        for key in sorted(set(actual) | set(expected)):
            if key not in actual or key not in expected:
                return (
                    f"{path}.{key}: python={actual.get(key, '<missing>')!r} "
                    f"expected={expected.get(key, '<missing>')!r}"
                )
            diff = first_difference(actual[key], expected[key], f"{path}.{key}")
            if diff:
                return diff
        return None
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            return f"{path}: length {len(actual)} != {len(expected)}"
        for index, (item, want) in enumerate(zip(actual, expected)):
            diff = first_difference(item, want, f"{path}[{index}]")
            if diff:
                return diff
        return None
    return f"{path}: python={actual!r} expected={expected!r}"


def main() -> int:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    requests = fixture["requests"]
    expected = fixture["results"]

    core = ceradoc.Ceradoc()

    results = core.convert_many(requests)
    if results != expected:
        print(
            f"batch fixture parity FAILED: {first_difference(results, expected)}",
            file=sys.stderr,
        )
        return 1
    print(f"Python batch fixture parity OK: {len(requests)}/{len(requests)} items")

    # An empty batch converts nothing and returns an empty list.
    if core.convert_many([]) != []:
        print("batch: empty request list did not return []", file=sys.stderr)
        return 1

    # A failing item is data: the good items around it still convert, in
    # request order.
    mixed = core.convert_many(
        [requests[0], requests[4], requests[1]]
    )
    if mixed != [expected[0], expected[4], expected[1]]:
        print(
            "batch: per-item failure did not stay isolated: "
            f"{first_difference(mixed, [expected[0], expected[4], expected[1]])}",
            file=sys.stderr,
        )
        return 1

    # Format aliases resolve to the same lanes as the canonical names.
    aliased = core.convert_many(
        [{"input": requests[0]["input"], "from": "adoc", "to": "md"}]
    )
    if aliased != [expected[0]]:
        print(
            f"batch: format alias diverged: {first_difference(aliased, [expected[0]])}",
            file=sys.stderr,
        )
        return 1

    # A batch item's output equals the single-document conversion.
    single = core.convert_asciidoc_to_markdown(requests[0]["input"])
    if results[0].get("output") != single:
        print(
            "batch: asciidoc -> markdown output differs from "
            "convert_asciidoc_to_markdown",
            file=sys.stderr,
        )
        return 1

    # A malformed request raises ValueError (not an item error).
    for bad_request, what in (
        (["not", "a", "dict"], "non-dict request"),
        ([{"input": "= T\n", "from": "asciidoc"}], "missing `to`"),
        ([{"input": "= T\n", "from": 1, "to": "markdown"}], "non-string field"),
    ):
        try:
            core.convert_many(bad_request)
        except ValueError:
            continue
        print(f"batch: {what} did not raise ValueError", file=sys.stderr)
        return 1

    print("Python batch conversion OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
