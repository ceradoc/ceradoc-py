//! The Python projection: pyo3 binding over the ceradoc-rs engine.
//! The wire is JSON text, mirroring the WASM lane.

#[cfg(feature = "python")]
mod imp {
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;

    /// A sealed artifact loaded once; parse from any entry.
    #[pyclass]
    struct Ceradoc {
        artifact: String,
    }

    #[pymethods]
    impl Ceradoc {
        /// Load a sealed artifact's JSON text (the original sealed
        /// bytes — the engine verifies the byte checksum).
        #[new]
        fn new(artifact_json: String) -> Self {
            Self { artifact: artifact_json }
        }

        /// Parse + inflate through the embedded model-bindings table;
        /// returns the inflated tree as JSON text.
        fn parse(&self, entry: &str, input: &str) -> PyResult<String> {
            let value = ceradoc_core::parse(&self.artifact, entry, input)
                .map_err(PyValueError::new_err)?;
            serde_json::to_string(&value).map_err(|e| PyValueError::new_err(e.to_string()))
        }

        /// Parse AsciiDoc input to the CoreModel hub JSON.
        fn parse_to_core(&self, input: &str) -> PyResult<String> {
            let engine = ceradoc_core::Engine::new(&self.artifact)
                .map_err(PyValueError::new_err)?;
            let value = engine
                .parse_to_core(input)
                .map_err(PyValueError::new_err)?;
            serde_json::to_string(&value).map_err(|e| PyValueError::new_err(e.to_string()))
        }

        /// Parse AsciiDoc input to CoreModel and serialize back to AsciiDoc.
        fn to_adoc(&self, input: &str) -> PyResult<String> {
            let engine = ceradoc_core::Engine::new(&self.artifact)
                .map_err(PyValueError::new_err)?;
            engine.to_adoc(input).map_err(PyValueError::new_err)
        }

        /// Serialize CoreModel hub JSON text to AsciiDoc text.
        fn serialize_core_to_adoc(&self, core_json: &str) -> PyResult<String> {
            let engine = ceradoc_core::Engine::new(&self.artifact)
                .map_err(PyValueError::new_err)?;
            let core: serde_json::Value =
                serde_json::from_str(core_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
            engine
                .serialize_core_to_adoc(&core)
                .map_err(PyValueError::new_err)
        }

        /// AsciiDoc -> Markdown bytes-in/bytes-out conversion.
        fn convert_asciidoc_to_markdown(&self, input: &str) -> PyResult<String> {
            let engine = ceradoc_core::Engine::new(&self.artifact)
                .map_err(PyValueError::new_err)?;
            engine
                .convert_asciidoc_to_markdown(input)
                .map_err(PyValueError::new_err)
        }

        /// The raw capture tree as JSON text.
        fn parse_shape(&self, entry: &str, input: &str) -> PyResult<String> {
            let value = ceradoc_core::parse_shape(&self.artifact, entry, input)
                .map_err(PyValueError::new_err)?;
            serde_json::to_string(&value).map_err(|e| PyValueError::new_err(e.to_string()))
        }
    }

    #[pymodule]
    fn ceradoc(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_class::<Ceradoc>()?;
        Ok(())
    }
}
