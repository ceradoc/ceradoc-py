"""LML model-schema lane parity for the Python binding (ceradoc-rs#33).

Replays the shared fixture ``tests/fixtures/lml_import.json`` — the Ceramics
LML schema and data document with the expected import / describe / fill /
materialize / validate / schema outputs — through the binding. JSON values
compare equal modulo key order; YAML and XML strings compare exactly.
"""

import json
from pathlib import Path

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = CRATE_ROOT / "tests" / "fixtures" / "lml_import.json"


def main() -> int:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    core = ceradoc.Ceradoc()
    lml = fixture["lml"]
    class_name = fixture["class_name"]
    data = json.dumps(fixture["data"])

    vocabulary = core.lml_import(lml)
    table = json.loads(vocabulary)
    assert table == fixture["import"], "vocabulary table"
    assert table["format"] == "ceradoc.lml.vocabulary/1"
    assert table["checksum"].startswith("sha256:")
    assert core.lml_import(lml) == vocabulary, "vocabulary table is deterministic"

    described = json.loads(core.lml_describe(vocabulary, class_name))
    assert described == fixture["describe"], "describe"

    filled = core.lml_fill(vocabulary, class_name, data)
    assert json.loads(filled) == fixture["fill"], "fill"

    materialized = core.lml_materialize(vocabulary, class_name, data, "json")
    assert json.loads(materialized) == fixture["materialize"]["json"]
    assert materialized == filled
    yaml_text = core.lml_materialize(vocabulary, class_name, data, "yaml")
    assert yaml_text == fixture["materialize"]["yaml"], "yaml"
    xml = core.lml_materialize(vocabulary, class_name, data, "xml")
    assert xml == fixture["materialize"]["xml"], "xml"

    for case in fixture["validate"]:
        target = case.get("class_name", class_name)
        diagnostics = json.loads(
            core.lml_validate(vocabulary, target, json.dumps(case["data"]))
        )
        assert diagnostics == case["diagnostics"], case["name"]

    schema = json.loads(core.lml_schema_json(vocabulary))
    assert schema == fixture["schema"], "schema"
    assert json.loads(core.lml_schema_json(vocabulary, class_name)) == schema

    # Error paths surface as ValueError.
    try:
        core.lml_import("not lml at all")
        raise AssertionError("malformed LML should raise")
    except ValueError as error:
        assert "parse/LML" in str(error), error
    for call in (
        lambda: core.lml_describe(vocabulary, "Nope"),
        lambda: core.lml_fill(vocabulary, "Nope", "{}"),
        lambda: core.lml_validate(vocabulary, class_name, "{"),
    ):
        try:
            call()
            raise AssertionError("expected ValueError")
        except ValueError:
            pass

    print("LML fixture parity OK: import / describe / fill / materialize / validate / schema")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
