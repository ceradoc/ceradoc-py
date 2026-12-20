"""Full-vector Python cross-runtime parity (#390 deliverable 4).

Executes the sealed ceradoc-adoc artifact through the pyo3 Python wheel
against every Ruby-generated fixture under tests/fixtures/ and asserts
identical raw capture trees under the slice-to-string contract.
"""

import json
from pathlib import Path
import sys

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = CRATE_ROOT / "tests" / "fixtures"
ARTIFACT_PATH = CRATE_ROOT / "grammar" / "ceradoc-adoc.artifact.json"
TERMINAL_KEYS = frozenset({"value", "line", "column", "offset", "length"})


def normalize_terminals(value):
    if isinstance(value, list):
        return [normalize_terminals(item) for item in value]
    if isinstance(value, dict):
        if len(value) == 5 and TERMINAL_KEYS.issubset(value.keys()):
            return value.get("value")
        return {k: normalize_terminals(v) for k, v in value.items()}
    return value


def main() -> int:
    artifact_text = ARTIFACT_PATH.read_text(encoding="utf-8")
    core = ceradoc.Ceradoc(artifact_text)

    inputs = sorted(FIXTURES_DIR.glob("*.input.adoc"))
    assert len(inputs) > 100, f"expected > 100 fixtures, found {len(inputs)}"

    failures = []
    for input_path in inputs:
        name = input_path.name[: -len(".input.adoc")]
        expected = json.loads(
            (FIXTURES_DIR / f"{name}.raw.json").read_text(encoding="utf-8")
        )
        try:
            raw = json.loads(
                core.parse_shape("document", input_path.read_text(encoding="utf-8"))
            )
            actual = normalize_terminals(raw)
            if actual != expected:
                failures.append(name)
        except Exception as exc:  # pragma: no cover
            failures.append(f"{name} ({exc})")

    if failures:
        print(
            f"Python parity FAILED: {len(failures)} divergent fixtures: {failures}",
            file=sys.stderr,
        )
        return 1

    print(f"Python raw-tree parity OK: {len(inputs)}/{len(inputs)} sealed vectors match Ruby")

    # Inflated-tree parity (#541): parse (raw tree + native Rust bindings
    # hooks + schema materialization) equals the sealed format-model
    # vector JSON, frontmatter handling included.
    vectors_root = (
        CRATE_ROOT / "roundtrip" / "vectors" / "asciidoc" / "format-model"
    )
    vector_files = sorted(vectors_root.rglob("*.json"))
    assert len(vector_files) >= 100, f"expected the sealed vector set, found {len(vector_files)}"
    inflated_failures = []
    for json_path in vector_files:
        input_path = json_path.with_suffix(".input")
        name = json_path.relative_to(vectors_root).as_posix()
        try:
            actual = json.loads(core.parse("document", input_path.read_text(encoding="utf-8")))
            expected = json.loads(json_path.read_text(encoding="utf-8"))
            if actual != expected:
                inflated_failures.append(name)
        except Exception as exc:  # pragma: no cover
            inflated_failures.append(f"{name} ({exc})")
    if inflated_failures:
        print(
            f"Python inflated parity FAILED: {len(inflated_failures)} divergent vectors: "
            f"{inflated_failures[:10]}",
            file=sys.stderr,
        )
        return 1
    print(
        f"Python inflated-tree parity OK: {len(vector_files)}/{len(vector_files)} vectors match Ruby"
    )

    # Full-pipeline parity (#544): AsciiDoc -> CoreModel, AsciiDoc -> AsciiDoc,
    # CoreModel -> AsciiDoc, and AsciiDoc -> Markdown bytes-in/bytes-out.
    fixtures_dir = CRATE_ROOT / "tests" / "fixtures"
    roundtrip_expected = json.loads(
        (fixtures_dir / "adoc_roundtrip_expected.json").read_text(encoding="utf-8")
    )
    to_md_expected = json.loads(
        (fixtures_dir / "adoc_to_markdown_expected.json").read_text(encoding="utf-8")
    )
    hub_root = CRATE_ROOT / "roundtrip" / "vectors" / "asciidoc" / "hub"
    hub_files = sorted(hub_root.rglob("*.json"))
    assert len(hub_files) == 109, f"expected 109 hub vectors, found {len(hub_files)}"
    pipeline_failures = []
    for hub_path in hub_files:
        rel = hub_path.relative_to(hub_root).as_posix().removesuffix(".json")
        input_text = hub_path.with_suffix(".input").read_text(encoding="utf-8")
        expected_hub = json.loads(hub_path.read_text(encoding="utf-8"))
        try:
            actual_hub = json.loads(core.parse_to_core(input_text))
            if actual_hub != expected_hub:
                pipeline_failures.append(f"{rel}: parse_to_core differs")
                continue
            if core.to_adoc(input_text) != roundtrip_expected[rel]:
                pipeline_failures.append(f"{rel}: to_adoc differs")
                continue
            if core.serialize_core_to_adoc(json.dumps(expected_hub)) != roundtrip_expected[rel]:
                pipeline_failures.append(f"{rel}: serialize_core_to_adoc differs")
                continue
            if core.convert_asciidoc_to_markdown(input_text) != to_md_expected[rel]:
                pipeline_failures.append(f"{rel}: convert_asciidoc_to_markdown differs")
        except Exception as exc:  # pragma: no cover
            pipeline_failures.append(f"{rel}: {exc}")
    if pipeline_failures:
        print(
            f"Python full-pipeline parity FAILED: {len(pipeline_failures)} divergences: "
            f"{pipeline_failures[:10]}",
            file=sys.stderr,
        )
        return 1
    print(f"Python full-pipeline parity OK: {len(hub_files)}/{len(hub_files)} AsciiDoc vectors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
