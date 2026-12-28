"""OSCAL serializer parity over Ruby-sealed outputs
(`tests/fixtures/oscal_expected.json`).

The fixture carries ten CoreModel hub documents with the outputs Ruby's
`Ceradoc::Oscal` and `Ceradoc.serialize(core, to: :oscal, ...)` produced:

* `oscal_from_core(core)` returns the catalog model whose `uuid` matches
  Ruby's `Oscal.to_catalog(core).to_hash` (the deterministic catalog UUID is
  seeded on `"#{title}:#{document.to_json}"`);
* `core_to_oscal(core, "json", False|True)` equals Ruby's compact / pretty
  JSON byte for byte;
* `core_to_oscal(core, "yaml")` equals Ruby's default YAML output;
* `core_to_oscal(core, "xml")` equals Ruby's XML output;
* an explicit `uuid` overrides the seeded UUID;
* an unknown output format and an unprojectable CoreModel node raise
  `ValueError`.
"""

import json
from pathlib import Path
import sys

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = CRATE_ROOT / "tests" / "fixtures" / "oscal_expected.json"

EXPLICIT_UUID = "11111111-1111-5111-8111-111111111111"


def first_byte_difference(actual, expected):
    left, right = actual.encode("utf-8"), expected.encode("utf-8")
    index = next(
        (i for i, (a, b) in enumerate(zip(left, right)) if a != b),
        min(len(left), len(right)),
    )
    line = actual[: min(index, len(actual))].count("\n") + 1
    return (
        f"line {line} at byte {index}: "
        f"python={actual[index:index + 60]!r} "
        f"expected={expected[index:index + 60]!r}"
    )


def main() -> int:
    cases = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    engine = ceradoc.Ceradoc()
    failures = []
    checked = 0

    for name, entry in sorted(cases.items()):
        core_text = json.dumps(entry["core"])

        try:
            catalog = json.loads(engine.oscal_from_core(core_text))
            actual_uuid = catalog.get("uuid", "")
            if actual_uuid != entry["uuid"]:
                failures.append(
                    f"{name}: uuid python={actual_uuid!r} "
                    f"expected={entry['uuid']!r}"
                )
                continue
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name}: oscal_from_core failed: {exc}")
            continue

        outputs = [
            ("json_compact", ("json", False), "json_compact"),
            ("json_pretty", ("json", True), "json_pretty"),
            ("yaml", ("yaml", True), "yaml"),
            ("xml", ("xml", True), "xml"),
        ]
        if "json_pretty_explicit_uuid" in entry:
            outputs.append(
                (
                    "json_pretty_explicit_uuid",
                    ("json", True, EXPLICIT_UUID),
                    "json_pretty_explicit_uuid",
                )
            )
        for label, args, field in outputs:
            try:
                actual = engine.core_to_oscal(core_text, *args)
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{name}: {label} failed: {exc}")
                continue
            expected = entry[field]
            if actual != expected:
                failures.append(
                    f"{name}: {label} differs: "
                    f"{first_byte_difference(actual, expected)}"
                )
        checked += 1

    # Error surfaces: an unknown format and a node without a correspondence
    # hook are refused, never projected to an empty catalog.
    try:
        engine.core_to_oscal(
            json.dumps({"type": "DocumentElement", "children": []}), "toml", True
        )
        failures.append("unknown format was accepted")
    except ValueError as exc:
        if "Unsupported OSCAL output format" not in str(exc):
            failures.append(f"unknown format error changed: {exc}")

    try:
        engine.oscal_from_core(
            json.dumps({"type": "BoldElement", "children": []})
        )
        failures.append("unprojectable node was accepted")
    except ValueError as exc:
        if "Unsupported CoreModel node for OSCAL" not in str(exc):
            failures.append(f"unprojectable node error changed: {exc}")

    print(f"oscal: {checked}/{len(cases)} cases conform (model + json + yaml + xml)")
    if failures:
        print(f"\n{len(failures)} failure(s):", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("result: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
