"""HTML and Mirror lane parity for the Python binding (ceradoc-rs#31).

HTML has no format-model lane: the engine parses HTML through moxml-rs +
leptris-rs straight to the CoreModel hub and serializes the hub back.
Mirror is serializer-side only: `core_to_mirror` projects the CoreModel hub
to the ProseMirror-compatible Mirror node tree. The sealed vectors, when
present under ``roundtrip/vectors``, are replayed through the binding.
"""

import json
from pathlib import Path

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent
VECTORS_DIR = CRATE_ROOT / "roundtrip" / "vectors"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def hub_parser(core, fmt):
    return {
        "asciidoc": core.parse_to_core,
        "markdown": core.parse_markdown_to_core,
        "selagraph": core.parse_selagraph_to_core,
        "latex": core.parse_latex_to_core,
        "rst": core.parse_rst_to_core,
        "html": core.parse_html_to_core,
    }[fmt]


def main() -> int:
    core = ceradoc.Ceradoc()

    # HTML has no format-model lane: parse goes straight to the hub, and the
    # hub serializes back through the same moxml/leptris lane. Absent on
    # Windows, where the engine compiles the HTML layer out.
    if hasattr(core, "parse_html_to_core"):
        html = "<h1>Title</h1><p>Hello <strong>world</strong>.</p>"
        hub = json.loads(core.parse_html_to_core(html))
        assert hub["type"] == "DocumentElement", hub
        assert hub["title"] == "Title", hub
        paragraph = hub["children"][0]
        assert paragraph["type"] == "ParagraphBlock", paragraph
        assert paragraph["children"][1]["type"] == "BoldElement", paragraph
        rendered = core.core_to_html(core.parse_html_to_core(html))
        assert "<strong>world</strong>" in rendered, rendered

    # Mirror: serializer-side only, over any hub CoreModel.
    hub_json = core.parse_to_core("Some *bold* text.\n")
    mirror = json.loads(core.core_to_mirror(hub_json))
    assert mirror["type"] == "doc", mirror
    assert mirror["content"][0]["type"] == "paragraph", mirror
    marks = mirror["content"][0]["content"][1]["marks"]
    assert marks == [{"type": "strong"}], marks

    # Replay the sealed vectors when the vendored corpus carries them.
    html_root = VECTORS_DIR / "html" / "hub"
    if html_root.is_dir() and hasattr(core, "parse_html_to_core"):
        for sealed in sorted(html_root.glob("**/*.json")):
            source = sealed.with_suffix(".input").read_text(encoding="utf-8")
            expected = json.loads(sealed.read_text(encoding="utf-8"))
            actual = json.loads(core.parse_html_to_core(source))
            assert canonical(actual) == canonical(expected), sealed

    checked = 0
    for fmt in ("asciidoc", "markdown", "html"):
        root = VECTORS_DIR / fmt / "mirror"
        if not root.is_dir():
            continue
        parse_hub = hub_parser(core, fmt)
        for sealed in sorted(root.glob("**/*.json")):
            source = sealed.with_suffix(".input").read_text(encoding="utf-8")
            expected = json.loads(sealed.read_text(encoding="utf-8"))
            actual = json.loads(core.core_to_mirror(parse_hub(source)))
            assert canonical(actual) == canonical(expected), sealed
            checked += 1
    print(f"html/mirror lane parity OK ({checked} sealed mirror vectors replayed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
