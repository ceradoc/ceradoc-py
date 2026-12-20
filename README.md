# ceradoc-py

Python binding for the Ceradoc Rust engine (`ceradoc-rs`), built with pyo3
and maturin as the `ceradoc` distribution.

```python
import ceradoc

artifact = open("grammar/ceradoc-adoc.artifact.json", encoding="utf-8").read()
core = ceradoc.Ceradoc(artifact)
print(core.convert_asciidoc_to_markdown("= Title\n\nhello\n"))
```
