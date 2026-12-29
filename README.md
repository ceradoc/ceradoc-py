# ceradoc

Python binding for the Ceradoc document engine. It wraps the shared
`ceradoc-rs` Rust core through pyo3, exposing sealed-PARG AsciiDoc and
Markdown parsing, CoreModel hub transforms, serialization, and byte-exact
document conversion.

The package is published to PyPI as `ceradoc`, with precompiled wheels and no
Rust toolchain needed to install:

- **macOS:** universal2 (x86_64 + arm64)
- **Linux manylinux_2_28:** x86_64, aarch64, armv7l, i686, ppc64le, s390x
- **Linux musllinux_1_2:** x86_64, aarch64, armv7l, i686
- **Windows:** win_amd64, win_arm64

The other bindings are [`ceradoc-ruby`](https://github.com/ceradoc/ceradoc-ruby),
[`ceradoc-rs`](https://github.com/ceradoc/ceradoc-rs), and
[`ceradoc-ts`](https://github.com/ceradoc/ceradoc-ts).

## Install

```bash
pip install ceradoc
```

## Quick start

`Ceradoc()` loads the sealed AsciiDoc grammar artifact bundled with the
package, so there is nothing else to install or download:

```python
import json
import ceradoc

engine = ceradoc.Ceradoc()

# AsciiDoc -> CoreModel hub (JSON text)
core_json = engine.parse_to_core("= Title\n\nHello world.\n")
core = json.loads(core_json)
print(core["type"])  # "DocumentElement"

# AsciiDoc -> Markdown bytes-in/bytes-out
markdown = engine.convert_asciidoc_to_markdown("= Title\n\nHello world.\n")
print(markdown)  # "# Title\n\n\n\nHello world."

# Markdown -> format model / CoreModel -> Markdown text
source = "# Title\n\nHello world.\n"
md_model_json = engine.parse_markdown(source)
md_core_json = engine.parse_markdown_to_core(source)
print(engine.serialize_markdown(md_model_json))
print(engine.serialize_core_to_markdown(md_core_json))
```

JSON text is the wire between Python and the Rust engine; use `json.loads()`
on model-returning calls and `json.dumps()` when passing models back. To pin a
different sealed grammar artifact, pass its text explicitly:
`ceradoc.Ceradoc(artifact_json)`. The engine verifies the artifact checksum
before running.

## API

`ceradoc.Ceradoc(artifact_json=None)` (`Ceradoc()` uses the bundled AsciiDoc
artifact):

| Method | Input | Output |
| --- | --- | --- |
| `parse_shape(entry, input)` | grammar entry + source text | raw capture tree JSON |
| `parse(entry, input)` | grammar entry + source text | inflated format model JSON |
| `parse_to_core(input)` | AsciiDoc text | CoreModel hub JSON |
| `to_adoc(input)` | AsciiDoc text | AsciiDoc text |
| `serialize_core_to_adoc(core_json)` | CoreModel JSON | AsciiDoc text |
| `serialize_core_to_asciidoc(core_json)` | CoreModel JSON | AsciiDoc text (artifact-free) |
| `convert_asciidoc_to_markdown(input)` | AsciiDoc text | Markdown text |
| `parse_markdown(input)` | Markdown text | Markdown format-model JSON |
| `parse_markdown_to_core(input)` | Markdown text | CoreModel hub JSON |
| `markdown_to_core(format_model_json)` | Markdown format-model JSON | CoreModel hub JSON |
| `markdown_from_core(core_json)` | CoreModel hub JSON | Markdown format-model JSON |
| `serialize_markdown(format_model_json)` | Markdown format-model JSON | Markdown text |
| `serialize_core_to_markdown(core_json)` | CoreModel hub JSON | Markdown text |
| `convert_markdown_to_asciidoc(input)` | Markdown text | AsciiDoc text |

The four PARG-backed lanes each parse through their own grammar, so their
methods build the engine from the artifact bundled for that lane:

| Method | Input | Output |
| --- | --- | --- |
| `parse_selagraph(input)` | Selagraph text | Selagraph format-model JSON |
| `parse_selagraph_to_core(input)` | Selagraph text | CoreModel hub JSON |
| `serialize_core_to_selagraph(core_json)` | CoreModel JSON | Selagraph text |
| `convert_selagraph_to_markdown(input)` | Selagraph text | Markdown text |
| `convert_selagraph_to_asciidoc(input)` | Selagraph text | AsciiDoc text |
| `convert_selagraph_to_html(input)` | Selagraph text | HTML text |
| `parse_latex(input)` | LaTeX text | LaTeX format-model JSON |
| `parse_latex_to_core(input)` | LaTeX text | CoreModel hub JSON |
| `serialize_core_to_latex(core_json)` | CoreModel JSON | LaTeX text |
| `convert_latex_to_markdown(input)` | LaTeX text | Markdown text |
| `convert_latex_to_asciidoc(input)` | LaTeX text | AsciiDoc text |
| `convert_latex_to_html(input)` | LaTeX text | HTML text |
| `parse_rst(input)` | reStructuredText text | RST format-model JSON |
| `parse_rst_to_core(input)` | reStructuredText text | CoreModel hub JSON |
| `serialize_core_to_rst(core_json)` | CoreModel JSON | reStructuredText text |
| `convert_rst_to_markdown(input)` | reStructuredText text | Markdown text |
| `convert_rst_to_asciidoc(input)` | reStructuredText text | AsciiDoc text |
| `convert_rst_to_html(input)` | reStructuredText text | HTML text |
| `parse_cham(input)` | CHAM text | CHAM format-model JSON |
| `parse_cham_to_core(input)` | CHAM text | CoreModel hub JSON |
| `cham_to_core(format_model_json)` | CHAM format-model JSON | CoreModel hub JSON |
| `cham_from_core(core_json)` | CoreModel hub JSON | CHAM format-model JSON |
| `serialize_cham_model(format_model_json)` | CHAM format-model JSON | CHAM text |
| `serialize_core_to_cham(core_json)` | CoreModel JSON | CHAM text |
| `to_cham(input)` | CHAM text | CHAM text |
| `convert_cham_to_markdown(input)` | CHAM text | Markdown text |
| `convert_cham_to_asciidoc(input)` | CHAM text | AsciiDoc text |
| `convert_cham_to_html(input)` | CHAM text | HTML text |

HTML and Mirror (ceradoc/ceradoc-rs#31):

| Method | Input | Output |
| --- | --- | --- |
| `parse_html_to_core(input)` | HTML text | CoreModel hub JSON |
| `core_to_html(core_json)` | CoreModel JSON | HTML text |
| `core_to_mirror(core_json)` | CoreModel JSON | Mirror node JSON (ProseMirror-compatible) |

HTML has no format-model lane: the engine parses HTML straight to the
CoreModel hub through moxml-rs + leptris-rs and serializes the hub back with
the same lane. Mirror is serializer-side only — `core_to_mirror` projects the
CoreModel hub to the Mirror node tree and there is no Mirror parse lane.

The two container formats parse their OPC ZIP package directly to CoreModel
(ceradoc-rs#31); ODT is input-only, DOCX also serializes a package:

| Method | Input | Output |
| --- | --- | --- |
| `parse_odt_to_core(input)` | ODT package bytes | CoreModel hub JSON |
| `parse_docx_to_core(input)` | DOCX package bytes | CoreModel hub JSON |
| `core_to_docx(core_json)` | CoreModel hub JSON | DOCX package bytes |

The four `convert_*_to_html` methods, plus `parse_html_to_core` and
`core_to_html`, exist everywhere except Windows, where the engine compiles the
HTML layer out.

OSCAL catalog serialization (CoreModel hub JSON in, OSCAL text out):

| Method | Input | Output |
| --- | --- | --- |
| `oscal_from_core(core_json)` | CoreModel hub JSON | OSCAL catalog model JSON |
| `core_to_oscal(core_json, format=None, pretty=True, uuid=None)` | CoreModel hub JSON | OSCAL text (`"yaml"` default, `"json"`, `"xml"`) |

`core_to_oscal` mirrors `Ceradoc.serialize(core, to: :oscal, format:, pretty:,
uuid:)`: the catalog `uuid` is the explicit `uuid` when given, else read from
the document's `uuid` attribute, else seeded deterministically from the
document; `pretty` selects compact or indented JSON. OSCAL is a serializer-only
lane — there is no OSCAL parser.

All methods raise `ValueError` on invalid input or artifact/engine errors.

Batch conversion (#47, ceradoc-ruby#674):

| Method | Input | Output |
| --- | --- | --- |
| `convert_many(requests)` | list of `{"input", "from", "to"}` dicts | list of `{"ok": True, "output": ...}` or `{"ok": False, "error": {"code", "message"}}` dicts |

`convert_many` converts a batch of documents in one call and returns one
result per request, in request order. `from` and `to` name the five format
lanes (`asciidoc`, `markdown`, `selagraph`, `latex`, `rst`, matched
case-insensitively with the Ruby format catalog's aliases `adoc`,
`md`/`mdown`/`mkd`, `sel`, `tex`, `restructuredtext`); every pair of the five
is routed through the CoreModel hub. A request naming an unknown format is an
`unsupported_conversion` item error, a document the target lane cannot model
is a `conversion_failed` item error: a failing item is data, never an
exception. `html` stays a single-document lane and is not a batch format. A
malformed request (not a dict, or missing one of the three string fields)
raises `ValueError`.

Semantic diff (#50, ceradoc-ruby#707):

| Method | Input | Output |
| --- | --- | --- |
| `diff_core(a_core_json, b_core_json)` | two CoreModel hub JSON texts | report JSON: `{"changes": [...]}` |

`diff_core` compares two CoreModel documents by meaning and returns the
ordered changes — the same changes at the same paths as Ruby's
`Ceradoc::Diff.compare` (`ceradoc diff --format json`). Each change is
`{"path", "kind", "element_class", "before", "after", "from_path"}` with
`kind` one of `added`, `removed`, `changed` or `moved` (nil/empty fields are
omitted; `from_path` only for `moved`). The children of every container are
aligned with an LCS over element class + summary text + container-child
count: identical keys left out of order are `moved`, the remaining
same-class pairs in order are `changed`, the rest `added`/`removed`.
`changed` compares the element's own declared attributes with the volatile
`source_line` excluded, so a reformatted document has no changes. Paths are
`/`-separated `name[n]` segments in the query-selector spelling
(`section[1]/paragraph[2]`, `table[1]/table_row[2]/table_cell[1]`),
indexing the new document (`removed` indexes the old one). The `changes`
collection is always present, empty when the documents are semantically
equal. Invalid JSON raises `ValueError`.

LML model-schema lane (#33, ceradoc-ruby#635):

| Method | Input | Output |
| --- | --- | --- |
| `lml_import(lml_text)` | LML schema text | vocabulary table JSON (`format: "ceradoc.lml.vocabulary/1"`, `checksum`) |
| `lml_describe(import_json, class_name)` | vocabulary table, class name | one class's entry JSON |
| `lml_fill(import_json, class_name, data_json)` | vocabulary table, class, data JSON | hydrated JSON wire |
| `lml_materialize(import_json, class_name, data_json, format)` | as above + `json`/`yaml`/`toml`/`xml` | serialized instance |
| `lml_validate(import_json, class_name, data_json)` | vocabulary table, class, data JSON | diagnostics JSON list (`[]` when valid) |
| `lml_schema_json(import_json, root="")` | vocabulary table, schema root | the runtime's JSON Schema |

The lane delegates to the engine's LML runtime (lutaml-rs); no LML is parsed
in Python. Each diagnostic is `{"code", "severity", "message", "path",
"attribute"}` with stable codes (`unknown_class`, `unknown_attribute`,
`required_attribute`, `cardinality_violation`, `enum_violation`,
`pattern_mismatch`, `type_mismatch`). The shared fixture
`tests/fixtures/lml_import.json` is replayed by `tests/test_lml.py`.

Module-level conformance helpers (shared with the Rust and TypeScript
runners, #670):

| Function | Input | Output |
| --- | --- | --- |
| `conformance_manifest(manifest_yml)` | corpus `manifest.yml` text | manifest + generated coverage JSON |
| `conformance_compare(expected_json, actual_json)` | sealed + runtime model JSON | diff report JSON (first diverging node path) |
| `conformance_canonical(json_text)` | model JSON | sorted-key canonical JSON |

## Cross-runtime conformance

`tests/conformance.py` replays the sealed parity vector corpus from
`ceradoc-ruby` through the Python binding at each sealed layer (`hub`,
`format-model` and the serializer-only `mirror`). Coverage is decided per (format, layer) from the manifest's
`native_reach`, and a lane without a native lane is reported as "not
covered", never as a pass:

```bash
python tests/conformance.py --ref main --report conformance-report.json
python tests/conformance.py --vectors /path/to/ceradoc-ruby/roundtrip/vectors
```

`--ref <commit|tag|branch>` fetches `roundtrip/vectors/` from `ceradoc-ruby`
at that ref so every runtime tests the identical corpus. The coverage
statement is generated from the manifest's `native_reach` (`parse` names the
format-model lane, `hub` the CoreModel lane): a parse-only format runs its
format-model vectors and has its hub vectors reported as not covered. A
failure names the vector id and the diverging node path, and the JSON report
is the nightly drift artifact (`conformance-nightly.yml`).

## Development

```bash
maturin develop            # build and install the extension into the active venv
python tests/test_python_parity.py
python tests/conformance.py --ref main
maturin build --release    # build wheels
```

The parity suite runs the sealed AsciiDoc and Markdown vectors (raw trees,
inflated format models, CoreModel transforms, and serialization) through the
Python extension and asserts identical output to the Ruby-generated fixtures.
CI builds wheels for every listed platform and can publish them to PyPI via
trusted publishing.
