//! The Python projection: pyo3 binding over the ceradoc-rs engine.
//! The wire between Python and Rust is JSON text, mirroring the WASM lane.

use std::collections::HashMap;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};
use serde_json::Value;

/// The sealed AsciiDoc artifact shipped with the package; used when no
/// artifact text is supplied to `Ceradoc()`.
const DEFAULT_ADOC_ARTIFACT: &str = include_str!("../grammar/ceradoc-adoc.artifact.json");

/// The sealed artifacts of the lanes that have no override: each lane parses
/// through its own grammar, so its engine is built from its own artifact.
const SELAGRAPH_ARTIFACT: &str = include_str!("../grammar/ceradoc-selagraph.artifact.json");
const LATEX_ARTIFACT: &str = include_str!("../grammar/ceradoc-latex.artifact.json");
const RST_ARTIFACT: &str = include_str!("../grammar/ceradoc-rst.artifact.json");
const CHAM_ARTIFACT: &str = include_str!("../grammar/ceradoc-cham.artifact.json");

fn parse_json(text: &str, what: &str) -> PyResult<Value> {
    serde_json::from_str(text).map_err(|e| PyValueError::new_err(format!("{what} json: {e}")))
}

fn to_json(value: &Value) -> PyResult<String> {
    serde_json::to_string(value).map_err(|e| PyValueError::new_err(e.to_string()))
}

/// A sealed artifact loaded once; parse from any entry.
#[pyclass]
struct Ceradoc {
    artifact: String,
}

#[pymethods]
impl Ceradoc {
    /// Load a sealed artifact's JSON text (the original sealed
    /// bytes — the engine verifies the byte checksum). When omitted, the
    /// bundled sealed AsciiDoc artifact is used.
    #[new]
    #[pyo3(signature = (artifact_json=None))]
    fn new(artifact_json: Option<String>) -> Self {
        Self {
            artifact: artifact_json
                .unwrap_or_else(|| DEFAULT_ADOC_ARTIFACT.replace("\r\n", "\n")),
        }
    }

    /// Parse + inflate through the embedded model-bindings table;
    /// returns the inflated tree as JSON text.
    fn parse(&self, entry: &str, input: &str) -> PyResult<String> {
        let value =
            ceradoc_core::parse(&self.artifact, entry, input).map_err(PyValueError::new_err)?;
        to_json(&value)
    }

    /// The raw capture tree as JSON text (the GrammarBackend surface).
    fn parse_shape(&self, entry: &str, input: &str) -> PyResult<String> {
        let value =
            ceradoc_core::parse_shape(&self.artifact, entry, input).map_err(PyValueError::new_err)?;
        to_json(&value)
    }

    /// Parse AsciiDoc input to the CoreModel hub JSON.
    fn parse_to_core(&self, input: &str) -> PyResult<String> {
        let engine = ceradoc_core::Engine::new(&self.artifact).map_err(PyValueError::new_err)?;
        let value = engine.parse_to_core(input).map_err(PyValueError::new_err)?;
        to_json(&value)
    }

    /// Parse AsciiDoc input to CoreModel and serialize back to AsciiDoc.
    fn to_adoc(&self, input: &str) -> PyResult<String> {
        let engine = ceradoc_core::Engine::new(&self.artifact).map_err(PyValueError::new_err)?;
        engine.to_adoc(input).map_err(PyValueError::new_err)
    }

    /// Serialize CoreModel hub JSON text to AsciiDoc text.
    fn serialize_core_to_adoc(&self, core_json: &str) -> PyResult<String> {
        let engine = ceradoc_core::Engine::new(&self.artifact).map_err(PyValueError::new_err)?;
        let core = parse_json(core_json, "core")?;
        engine
            .serialize_core_to_adoc(&core)
            .map_err(PyValueError::new_err)
    }

    /// Serialize CoreModel hub JSON text to AsciiDoc text without an artifact.
    fn serialize_core_to_asciidoc(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        ceradoc_core::adoc_serialize::adoc_to_adoc(&core).map_err(PyValueError::new_err)
    }

    /// AsciiDoc -> Markdown bytes-in/bytes-out conversion.
    fn convert_asciidoc_to_markdown(&self, input: &str) -> PyResult<String> {
        let engine = ceradoc_core::Engine::new(&self.artifact).map_err(PyValueError::new_err)?;
        engine
            .convert_asciidoc_to_markdown(input)
            .map_err(PyValueError::new_err)
    }

    /// Parse Markdown input into the Markdown format-model JSON.
    fn parse_markdown(&self, input: &str) -> PyResult<String> {
        to_json(&ceradoc_core::parse_markdown(input).map_err(PyValueError::new_err)?)
    }

    /// Parse Markdown input directly to the CoreModel hub JSON.
    fn parse_markdown_to_core(&self, input: &str) -> PyResult<String> {
        let format_model = ceradoc_core::parse_markdown(input).map_err(PyValueError::new_err)?;
        let core = ceradoc_core::md_to_core(&format_model).map_err(PyValueError::new_err)?;
        to_json(&core)
    }

    /// Transform Markdown format-model JSON to the CoreModel hub JSON.
    fn markdown_to_core(&self, format_model_json: &str) -> PyResult<String> {
        let format_model = parse_json(format_model_json, "markdown format model")?;
        to_json(&ceradoc_core::md_to_core(&format_model).map_err(PyValueError::new_err)?)
    }

    /// Transform CoreModel hub JSON to the Markdown format-model JSON.
    fn markdown_from_core(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        to_json(&ceradoc_core::md_from_core(&core).map_err(PyValueError::new_err)?)
    }

    /// Serialize Markdown format-model JSON to Markdown text.
    fn serialize_markdown(&self, format_model_json: &str) -> PyResult<String> {
        let format_model = parse_json(format_model_json, "markdown format model")?;
        ceradoc_core::serialize_md_model(&format_model).map_err(PyValueError::new_err)
    }

    /// Serialize CoreModel hub JSON to Markdown text.
    fn serialize_core_to_markdown(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        let format_model = ceradoc_core::md_from_core(&core).map_err(PyValueError::new_err)?;
        ceradoc_core::serialize_md_model(&format_model).map_err(PyValueError::new_err)
    }

    /// Markdown -> AsciiDoc bytes-in/bytes-out conversion.
    fn convert_markdown_to_asciidoc(&self, input: &str) -> PyResult<String> {
        let format_model = ceradoc_core::parse_markdown(input).map_err(PyValueError::new_err)?;
        let core = ceradoc_core::md_to_core(&format_model).map_err(PyValueError::new_err)?;
        ceradoc_core::adoc_serialize::adoc_to_adoc(&core).map_err(PyValueError::new_err)
    }

    /// Needs/provides view over CoreModel hub JSON text.
    fn needs_provides(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        to_json(&ceradoc_core::needs_provides(&core))
    }

    /// Needs/provides view over a single CoreModel node JSON subtree.
    fn node_needs_provides(&self, node_json: &str) -> PyResult<String> {
        let node = parse_json(node_json, "node")?;
        to_json(&ceradoc_core::node_needs_provides(&node))
    }

    // ---- Diff ----

    /// Semantic diff (#50, ceradoc-ruby#707): two CoreModel hub JSON texts
    /// in, the report `{"changes": [...]}` out — the same changes at the
    /// same paths as Ruby's `Ceradoc::Diff.compare`.
    ///
    /// Each change is `{"path", "kind", "element_class", "before",
    /// "after", "from_path"}` (nil/empty fields omitted); `kind` is one of
    /// `added`, `removed`, `changed` or `moved`. The `changes` collection
    /// is always present, empty when the documents are semantically equal.
    fn diff_core(&self, a_core_json: &str, b_core_json: &str) -> PyResult<String> {
        let report = ceradoc_core::diff_core_report(a_core_json, b_core_json)
            .map_err(PyValueError::new_err)?;
        to_json(&report)
    }

    // ---- Selagraph ----

    /// Parse Selagraph input into the Selagraph format-model JSON.
    fn parse_selagraph(&self, input: &str) -> PyResult<String> {
        let engine = selagraph_engine()?;
        to_json(&engine.parse("document", input).map_err(PyValueError::new_err)?)
    }

    /// Parse Selagraph input directly to the CoreModel hub JSON.
    fn parse_selagraph_to_core(&self, input: &str) -> PyResult<String> {
        let engine = selagraph_engine()?;
        to_json(&engine.parse_selagraph_to_core(input).map_err(PyValueError::new_err)?)
    }

    /// Serialize CoreModel hub JSON text to Selagraph text.
    fn serialize_core_to_selagraph(&self, core_json: &str) -> PyResult<String> {
        let engine = selagraph_engine()?;
        let core = parse_json(core_json, "core")?;
        engine
            .serialize_core_to_selagraph(&core)
            .map_err(PyValueError::new_err)
    }

    /// Selagraph -> Markdown bytes-in/bytes-out conversion.
    fn convert_selagraph_to_markdown(&self, input: &str) -> PyResult<String> {
        let engine = selagraph_engine()?;
        engine
            .convert_selagraph_to_markdown(input)
            .map_err(PyValueError::new_err)
    }

    /// Selagraph -> AsciiDoc bytes-in/bytes-out conversion.
    fn convert_selagraph_to_asciidoc(&self, input: &str) -> PyResult<String> {
        let engine = selagraph_engine()?;
        engine
            .convert_selagraph_to_asciidoc(input)
            .map_err(PyValueError::new_err)
    }

    /// Selagraph -> HTML bytes-in/bytes-out conversion. The engine compiles
    /// the HTML layer out on Windows, so the method is absent there, exactly
    /// as in the engine.
    #[cfg(not(target_os = "windows"))]
    fn convert_selagraph_to_html(&self, input: &str) -> PyResult<String> {
        let engine = selagraph_engine()?;
        engine
            .convert_selagraph_to_html(input)
            .map_err(PyValueError::new_err)
    }

    // ---- LaTeX ----

    /// Parse LaTeX input into the LaTeX format-model JSON.
    fn parse_latex(&self, input: &str) -> PyResult<String> {
        let engine = latex_engine()?;
        to_json(&engine.parse("document", input).map_err(PyValueError::new_err)?)
    }

    /// Parse LaTeX input directly to the CoreModel hub JSON.
    fn parse_latex_to_core(&self, input: &str) -> PyResult<String> {
        let engine = latex_engine()?;
        to_json(&engine.parse_latex_to_core(input).map_err(PyValueError::new_err)?)
    }

    /// Serialize CoreModel hub JSON text to LaTeX text.
    fn serialize_core_to_latex(&self, core_json: &str) -> PyResult<String> {
        let engine = latex_engine()?;
        let core = parse_json(core_json, "core")?;
        engine
            .serialize_core_to_latex(&core)
            .map_err(PyValueError::new_err)
    }

    /// LaTeX -> Markdown bytes-in/bytes-out conversion.
    fn convert_latex_to_markdown(&self, input: &str) -> PyResult<String> {
        let engine = latex_engine()?;
        engine
            .convert_latex_to_markdown(input)
            .map_err(PyValueError::new_err)
    }

    /// LaTeX -> AsciiDoc bytes-in/bytes-out conversion.
    fn convert_latex_to_asciidoc(&self, input: &str) -> PyResult<String> {
        let engine = latex_engine()?;
        engine
            .convert_latex_to_asciidoc(input)
            .map_err(PyValueError::new_err)
    }

    /// LaTeX -> HTML bytes-in/bytes-out conversion. The engine compiles the
    /// HTML layer out on Windows, so the method is absent there, exactly as
    /// in the engine.
    #[cfg(not(target_os = "windows"))]
    fn convert_latex_to_html(&self, input: &str) -> PyResult<String> {
        let engine = latex_engine()?;
        engine
            .convert_latex_to_html(input)
            .map_err(PyValueError::new_err)
    }

    // ---- reStructuredText ----

    /// Parse reStructuredText input into the RST format-model JSON.
    fn parse_rst(&self, input: &str) -> PyResult<String> {
        let engine = rst_engine()?;
        to_json(&engine.parse_rst(input).map_err(PyValueError::new_err)?)
    }

    /// Parse reStructuredText input directly to the CoreModel hub JSON.
    fn parse_rst_to_core(&self, input: &str) -> PyResult<String> {
        let engine = rst_engine()?;
        to_json(&engine.parse_rst_to_core(input).map_err(PyValueError::new_err)?)
    }

    /// Serialize CoreModel hub JSON text to reStructuredText text.
    fn serialize_core_to_rst(&self, core_json: &str) -> PyResult<String> {
        let engine = rst_engine()?;
        let core = parse_json(core_json, "core")?;
        engine
            .serialize_core_to_rst(&core)
            .map_err(PyValueError::new_err)
    }

    /// reStructuredText -> Markdown bytes-in/bytes-out conversion.
    fn convert_rst_to_markdown(&self, input: &str) -> PyResult<String> {
        let engine = rst_engine()?;
        engine
            .convert_rst_to_markdown(input)
            .map_err(PyValueError::new_err)
    }

    /// reStructuredText -> AsciiDoc bytes-in/bytes-out conversion.
    fn convert_rst_to_asciidoc(&self, input: &str) -> PyResult<String> {
        let engine = rst_engine()?;
        engine
            .convert_rst_to_asciidoc(input)
            .map_err(PyValueError::new_err)
    }

    /// reStructuredText -> HTML bytes-in/bytes-out conversion. The engine
    /// compiles the HTML layer out on Windows, so the method is absent there,
    /// exactly as in the engine.
    #[cfg(not(target_os = "windows"))]
    fn convert_rst_to_html(&self, input: &str) -> PyResult<String> {
        let engine = rst_engine()?;
        engine
            .convert_rst_to_html(input)
            .map_err(PyValueError::new_err)
    }

    // ---- HTML ----

    /// Parse HTML input straight to the CoreModel hub JSON through the
    /// engine's moxml-rs + leptris-rs lane (HTML has no format-model
    /// layer). The engine compiles the HTML layer out on Windows, so the
    /// method is absent there, exactly as in the engine.
    #[cfg(not(target_os = "windows"))]
    fn parse_html_to_core(&self, input: &str) -> PyResult<String> {
        to_json(&ceradoc_core::html::html_to_core(input).map_err(PyValueError::new_err)?)
    }

    /// Serialize CoreModel hub JSON text to HTML through the engine's
    /// moxml-rs + leptris-rs lane. Absent on Windows (see above).
    #[cfg(not(target_os = "windows"))]
    fn core_to_html(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        ceradoc_core::html::core_to_html(&core).map_err(PyValueError::new_err)
    }

    // ---- Mirror ----

    /// Serialize CoreModel hub JSON text to the Mirror node wire JSON
    /// (ProseMirror-compatible; the Rust port of Ruby
    /// `Ceradoc::Mirror.transform`). Mirror is serializer-side: there is
    /// no Mirror parse lane.
    fn core_to_mirror(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        to_json(&ceradoc_core::mirror::core_to_mirror(&core).map_err(PyValueError::new_err)?)
    }

    // ---- ODT and DOCX container lanes (ceradoc-rs#31) ----

    /// Parse an ODT package (ZIP bytes) into the CoreModel hub JSON.
    fn parse_odt_to_core(&self, input: &Bound<'_, PyBytes>) -> PyResult<String> {
        let value =
            ceradoc_core::odt_to_core(input.as_bytes()).map_err(PyValueError::new_err)?;
        to_json(&value)
    }

    /// Parse a DOCX package (ZIP bytes) into the CoreModel hub JSON.
    fn parse_docx_to_core(&self, input: &Bound<'_, PyBytes>) -> PyResult<String> {
        let value =
            ceradoc_core::docx_to_core(input.as_bytes()).map_err(PyValueError::new_err)?;
        to_json(&value)
    }

    /// Serialize CoreModel hub JSON text to DOCX package bytes.
    fn core_to_docx<'py>(
        &self,
        py: Python<'py>,
        core_json: &str,
    ) -> PyResult<Bound<'py, PyBytes>> {
        let core = parse_json(core_json, "core")?;
        let bytes = ceradoc_core::core_to_docx(&core).map_err(PyValueError::new_err)?;
        Ok(PyBytes::new_bound(py, &bytes))
    }

    // ---- CHAM ----

    /// Parse CHAM input into the CHAM format-model JSON.
    fn parse_cham(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        to_json(&engine.parse_cham(input).map_err(PyValueError::new_err)?)
    }

    /// Parse CHAM input directly to the CoreModel hub JSON.
    fn parse_cham_to_core(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        to_json(
            &engine
                .parse_cham_to_core(input)
                .map_err(PyValueError::new_err)?,
        )
    }

    /// Transform CHAM format-model JSON to the CoreModel hub JSON.
    fn cham_to_core(&self, format_model_json: &str) -> PyResult<String> {
        let format_model = parse_json(format_model_json, "cham format model")?;
        to_json(&ceradoc_core::cham_to_core(&format_model).map_err(PyValueError::new_err)?)
    }

    /// Transform CoreModel hub JSON to the CHAM format-model JSON.
    fn cham_from_core(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        to_json(&ceradoc_core::cham_from_core(&core).map_err(PyValueError::new_err)?)
    }

    /// Serialize CHAM format-model JSON to CHAM text.
    fn serialize_cham_model(&self, format_model_json: &str) -> PyResult<String> {
        let format_model = parse_json(format_model_json, "cham format model")?;
        ceradoc_core::cham_serialize::serialize_cham_model(&format_model)
            .map_err(PyValueError::new_err)
    }

    /// Serialize CoreModel hub JSON text to CHAM text.
    fn serialize_core_to_cham(&self, core_json: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        let core = parse_json(core_json, "core")?;
        engine
            .serialize_core_to_cham(&core)
            .map_err(PyValueError::new_err)
    }

    /// Parse CHAM input to CoreModel and serialize back to CHAM text.
    fn to_cham(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        engine.to_cham(input).map_err(PyValueError::new_err)
    }

    /// Validate CHAM input and return the diagnostics JSON list
    /// (`CHAM001`–`CHAM012`).
    fn validate_cham(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        to_json(&engine.validate_cham(input).map_err(PyValueError::new_err)?)
    }

    /// Load a CHAM piece folder from a directory path: the primary
    /// `text.cham.md` merged with secondary `*.cham.md` annotations,
    /// `part-*.cham.md` parts and nearest-ancestor `book.yaml` defaults
    /// (CHAM §04, §10, §18).
    fn load_cham_piece(&self, dir: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        to_json(
            &engine
                .load_cham_piece(std::path::Path::new(dir))
                .map_err(PyValueError::new_err)?,
        )
    }

    /// CHAM -> Markdown bytes-in/bytes-out conversion.
    fn convert_cham_to_markdown(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        engine
            .convert_cham_to_markdown(input)
            .map_err(PyValueError::new_err)
    }

    /// CHAM -> AsciiDoc bytes-in/bytes-out conversion.
    fn convert_cham_to_asciidoc(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        engine
            .convert_cham_to_asciidoc(input)
            .map_err(PyValueError::new_err)
    }

    /// CHAM -> HTML bytes-in/bytes-out conversion. The engine compiles the
    /// HTML layer out on Windows, so the method is absent there, exactly as
    /// in the engine.
    #[cfg(not(target_os = "windows"))]
    fn convert_cham_to_html(&self, input: &str) -> PyResult<String> {
        let engine = cham_engine()?;
        engine
            .convert_cham_to_html(input)
            .map_err(PyValueError::new_err)
    }

    // ---- OSCAL ----

    /// Project CoreModel hub JSON text to the OSCAL catalog model JSON
    /// (`Ceradoc::Oscal.to_catalog(core).to_hash`).
    fn oscal_from_core(&self, core_json: &str) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        to_json(&ceradoc_core::oscal_from_core(&core).map_err(PyValueError::new_err)?)
    }

    /// Serialize CoreModel hub JSON text to OSCAL text in the requested
    /// format (`"yaml"` default, `"json"` or `"xml"`).
    #[pyo3(signature = (core_json, format=None, pretty=true, uuid=None))]
    fn core_to_oscal(
        &self,
        core_json: &str,
        format: Option<&str>,
        pretty: bool,
        uuid: Option<&str>,
    ) -> PyResult<String> {
        let core = parse_json(core_json, "core")?;
        ceradoc_core::core_to_oscal(&core, format.unwrap_or("yaml"), pretty, uuid)
            .map_err(PyValueError::new_err)
    }

    // ---- LML model-schema lane (ceradoc-rs#33) ----

    /// Compile LML schema text into the sealed vocabulary table JSON
    /// (`format: "ceradoc.lml.vocabulary/1"`, with a `checksum`).
    fn lml_import(&self, lml_text: &str) -> PyResult<String> {
        ceradoc_core::lml_import(lml_text).map_err(PyValueError::new_err)
    }

    /// One class's definition from a vocabulary table JSON
    /// (`model.describe`).
    fn lml_describe(&self, import_json: &str, class_name: &str) -> PyResult<String> {
        ceradoc_core::lml_describe(import_json, class_name).map_err(PyValueError::new_err)
    }

    /// Hydrate an instance of the class from a data JSON (the metadata
    /// block / attribute map) and return its JSON wire.
    fn lml_fill(&self, import_json: &str, class_name: &str, data_json: &str) -> PyResult<String> {
        ceradoc_core::lml_fill(import_json, class_name, data_json)
            .map_err(PyValueError::new_err)
    }

    /// Fill an instance and serialize it through the model's own mappings
    /// as `json`, `yaml`, `toml` or `xml`.
    fn lml_materialize(
        &self,
        import_json: &str,
        class_name: &str,
        data_json: &str,
        format: &str,
    ) -> PyResult<String> {
        ceradoc_core::lml_materialize(import_json, class_name, data_json, format)
            .map_err(PyValueError::new_err)
    }

    /// Validate a data JSON against the imported class schema; returns the
    /// diagnostics JSON list, `[]` when valid.
    fn lml_validate(
        &self,
        import_json: &str,
        class_name: &str,
        data_json: &str,
    ) -> PyResult<String> {
        ceradoc_core::lml_validate(import_json, class_name, data_json)
            .map_err(PyValueError::new_err)
    }

    /// The runtime's JSON Schema for the imported vocabulary (`root` names
    /// the schema root; empty selects the inferred root).
    #[pyo3(signature = (import_json, root=""))]
    fn lml_schema_json(&self, import_json: &str, root: &str) -> PyResult<String> {
        ceradoc_core::lml_schema_json(import_json, root).map_err(PyValueError::new_err)
    }

    // ---- Batch ----

    /// Batch conversion (#47, ceradoc-ruby#674): one result per request, in
    /// request order.
    ///
    /// Each request is a dict with `input`, `from` and `to` (the six format
    /// lanes `asciidoc`, `markdown`, `selagraph`, `latex`, `rst`, `cham`, matched
    /// case-insensitively with the Ruby format catalog's aliases). Each
    /// result is `{"ok": True, "output": ...}` or
    /// `{"ok": False, "error": {"code": ..., "message": ...}}`: a failing
    /// item is data, never an exception.
    fn convert_many(&self, py: Python<'_>, requests: &Bound<'_, PyAny>) -> PyResult<Vec<PyObject>> {
        let mut batch = Vec::new();
        for (index, item) in requests.iter()?.enumerate() {
            let request: HashMap<String, String> = item?.extract().map_err(|_| {
                PyValueError::new_err(format!(
                    "request {index}: expected a dict with string 'input', 'from' and 'to'"
                ))
            })?;
            let field = |key: &str| {
                request.get(key).cloned().ok_or_else(|| {
                    PyValueError::new_err(format!("request {index}: missing {key:?}"))
                })
            };
            batch.push(ceradoc_core::ConvertRequest::new(
                field("input")?,
                field("from")?,
                field("to")?,
            ));
        }
        let artifact = self.artifact.as_str();
        let results =
            py.allow_threads(|| ceradoc_core::convert_many_with_artifact(&batch, Some(artifact)));
        let mut out = Vec::with_capacity(results.len());
        for result in results {
            let item = PyDict::new_bound(py);
            item.set_item("ok", result.ok)?;
            if let Some(output) = result.output {
                item.set_item("output", output)?;
            }
            if let Some(error) = result.error {
                let error_dict = PyDict::new_bound(py);
                error_dict.set_item("code", error.code)?;
                error_dict.set_item("message", error.message)?;
                item.set_item("error", error_dict)?;
            }
            out.push(item.into_any().unbind());
        }
        Ok(out)
    }
}

/// The Selagraph lane's engine, built from the artifact bundled for it.
fn selagraph_engine() -> PyResult<ceradoc_core::Engine> {
    ceradoc_core::Engine::new(SELAGRAPH_ARTIFACT).map_err(PyValueError::new_err)
}

/// The LaTeX lane's engine, built from the artifact bundled for it.
fn latex_engine() -> PyResult<ceradoc_core::Engine> {
    ceradoc_core::Engine::new(LATEX_ARTIFACT).map_err(PyValueError::new_err)
}

/// The reStructuredText lane's engine, built from the artifact bundled for it.
fn rst_engine() -> PyResult<ceradoc_core::Engine> {
    ceradoc_core::Engine::new(RST_ARTIFACT).map_err(PyValueError::new_err)
}

/// The CHAM lane's engine, built from the artifact bundled for it.
fn cham_engine() -> PyResult<ceradoc_core::Engine> {
    ceradoc_core::Engine::new(CHAM_ARTIFACT).map_err(PyValueError::new_err)
}

/// Parse the sealed vector corpus manifest (`manifest.yml`) and return its
/// JSON projection: schema, `native_reach` (per format, a `parse` and a
/// `hub` flag), the derived `native_lane_formats`, the generated per-layer
/// coverage statement, and the vector entries (#670, ceradoc-ruby#689).
#[pyfunction]
fn conformance_manifest(manifest_yml: &str) -> PyResult<String> {
    ceradoc_core::conformance::manifest_json(manifest_yml).map_err(PyValueError::new_err)
}

/// Compare a runtime's materialized model with the sealed model; returns
/// the JSON diff report (`{"equal":true}` or the first diverging node path)
/// (#670).
#[pyfunction]
fn conformance_compare(expected_json: &str, actual_json: &str) -> PyResult<String> {
    ceradoc_core::conformance::compare_json(expected_json, actual_json)
        .map_err(PyValueError::new_err)
}

/// Canonical form of a model JSON text: sorted-key compact JSON, the
/// shared canonical output every runtime compares against the sealed
/// vectors (#670).
#[pyfunction]
fn conformance_canonical(json_text: &str) -> PyResult<String> {
    ceradoc_core::conformance::canonical_json(json_text).map_err(PyValueError::new_err)
}

#[pymodule]
fn ceradoc(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(conformance_manifest, m)?)?;
    m.add_function(wrap_pyfunction!(conformance_compare, m)?)?;
    m.add_function(wrap_pyfunction!(conformance_canonical, m)?)?;
    m.add_class::<Ceradoc>()?;
    Ok(())
}
