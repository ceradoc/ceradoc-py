"""Semantic diff parity (#50, ceradoc-ruby#707): `diff_core` replays the
shared diff fixture the Rust engine and TypeScript runtime use.

The fixture (`tests/fixtures/diff_semantic.json`, copied from ceradoc-rs)
carries two Ruby-parsed CoreModel documents and the report `ceradoc diff
--format json` emitted: all four change kinds (added, removed, changed,
moved) at the Ruby paths, with the volatile `source_line` ignored.
"""

import json
from pathlib import Path
import sys

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = CRATE_ROOT / "tests" / "fixtures" / "diff_semantic.json"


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
    a_text, b_text = fixture["a"]["input"], fixture["b"]["input"]
    a_core, b_core = fixture["a"]["core"], fixture["b"]["core"]
    expected = fixture["report"]

    engine = ceradoc.Ceradoc()

    # 1. The shared fixture replays: the CoreModel documents in, Ruby's
    #    report out.
    report = json.loads(engine.diff_core(json.dumps(a_core), json.dumps(b_core)))
    if report != expected:
        print(
            f"diff fixture parity FAILED: {first_difference(report, expected)}",
            file=sys.stderr,
        )
        return 1
    print(f"Python diff fixture parity OK: {len(expected['changes'])} changes")

    # 2. The same report from the source texts through the binding, and the
    #    parsed CoreModel documents equal the fixture's.
    parsed_a = json.loads(engine.parse_to_core(a_text))
    parsed_b = json.loads(engine.parse_to_core(b_text))
    if parsed_a != a_core or parsed_b != b_core:
        print(
            "diff: parse_to_core diverged from the fixture's CoreModel "
            f"documents: {first_difference(parsed_a, a_core) or first_difference(parsed_b, b_core)}",
            file=sys.stderr,
        )
        return 1
    from_text = json.loads(engine.diff_core(json.dumps(parsed_a), json.dumps(parsed_b)))
    if from_text != expected:
        print(
            f"diff: report from source text diverged: {first_difference(from_text, expected)}",
            file=sys.stderr,
        )
        return 1

    # 3. A document against itself: the changes collection is on the wire,
    #    empty.
    equal = json.loads(engine.diff_core(json.dumps(a_core), json.dumps(a_core)))
    if equal != {"changes": []}:
        print(
            f"diff: equal documents did not report an empty changes list: {equal!r}",
            file=sys.stderr,
        )
        return 1

    # 4. All four kinds are in the fixture report.
    kinds = {change["kind"] for change in report["changes"]}
    missing = {"added", "removed", "changed", "moved"} - kinds
    if missing:
        print(
            f"diff: fixture report is missing kinds {sorted(missing)}",
            file=sys.stderr,
        )
        return 1

    # 5. Invalid input raises ValueError (not a crash).
    for bad, what in (("not json", "invalid JSON"), ("[", "truncated JSON")):
        try:
            engine.diff_core(bad, json.dumps(b_core))
        except ValueError:
            continue
        print(f"diff: {what} did not raise ValueError", file=sys.stderr)
        return 1

    print("Python semantic diff OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
