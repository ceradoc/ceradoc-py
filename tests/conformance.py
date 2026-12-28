#!/usr/bin/env python3
"""Cross-runtime conformance runner over the sealed parity vector corpus (#670).

Replays every vector whose (format, layer) has a native lane
(`native_reach` in the corpus manifest) through the ceradoc-py binding:

- model:      the materialized model equals the sealed `.json`
              (a failure names the vector id and the diverging node path);
- canonical:  the canonical serialization (sorted-key compact JSON) equals
              the sealed canonical output;
- integrity:  the input and sealed files match the manifest checksums.

Reach is decided per layer, not per format: `parse` names the format-model
lane, `hub` the CoreModel lane and `mirror` the serializer-only CoreModel ->
Mirror lane. A lane without a native lane is reported
as "not covered", never as a pass — a parse-only format runs its
format-model vectors and has its hub vectors reported as not covered. The
coverage statement is generated from the manifest, and the manifest
reading, node-path diff and canonicalization are shared with the Rust,
Python and TypeScript runners through the binding's
`conformance_manifest` / `conformance_compare` / `conformance_canonical`
functions.

Usage:
    python tests/conformance.py --vectors /path/to/roundtrip/vectors
    python tests/conformance.py --ref main --report conformance-report.json
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request

import ceradoc

RUNTIME = "ceradoc-py"
CORPUS_REPO = "ceradoc/ceradoc-ruby"
CORPUS_URL = "https://codeload.github.com/{repo}/tar.gz/{ref}"
LAYERS = ("hub", "format-model", "mirror")
# The reach key that names each layer of `native_reach`.
REACH_KEY = {"format-model": "parse", "hub": "hub", "mirror": "mirror"}
# Formats whose vector inputs are container packages (ZIP bytes), not UTF-8 text.
BINARY_FORMATS = {"odt", "docx"}


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def first_byte_difference(actual, sealed):
    left = actual.encode("utf-8")
    right = sealed.encode("utf-8")
    common = min(len(left), len(right))
    for index in range(common):
        if left[index] != right[index]:
            return index
    return common


def fetch_corpus(reference):
    """Download ceradoc-ruby's roundtrip/vectors at `reference` into a temp dir.

    Returns (temp_root, vectors_dir); the caller removes temp_root.
    """
    if not reference or reference.startswith("-") or ".." in reference or any(
        ch.isspace() for ch in reference
    ):
        raise ValueError(f"invalid ref `{reference}`")
    root = tempfile.mkdtemp(prefix="ceradoc-conformance-")
    try:
        url = CORPUS_URL.format(repo=CORPUS_REPO, ref=reference)
        archive = os.path.join(root, "corpus.tar.gz")
        with urllib.request.urlopen(url, timeout=120) as response, open(archive, "wb") as out:
            shutil.copyfileobj(response, out)
        prefix = f"ceradoc-ruby-{reference.replace('/', '-')}/roundtrip/vectors/"
        found = False
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar.getmembers():
                if not member.isfile() or not member.name.startswith(prefix):
                    continue
                relative = member.name[len(prefix):]
                if not relative or relative.startswith("/") or ".." in relative.split("/"):
                    continue
                destination = os.path.join(root, "vectors", relative)
                os.makedirs(os.path.dirname(destination), exist_ok=True)
                source = tar.extractfile(member)
                with open(destination, "wb") as out:
                    shutil.copyfileobj(source, out)
                found = True
        vectors = os.path.join(root, "vectors")
        if not found or not os.path.isfile(os.path.join(vectors, "manifest.yml")):
            raise ValueError(
                f"corpus at {reference} does not contain roundtrip/vectors/manifest.yml"
            )
        return root, vectors
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def read_bytes(vectors_dir, relative, messages, kind):
    path = os.path.join(vectors_dir, relative)
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError as exc:
        messages.append(f"integrity: cannot read {kind} `{relative}`: {exc}")
        return None


def decode_text(data, relative, messages, kind):
    if data is None:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        messages.append(f"integrity: {kind} `{relative}` is not UTF-8: {exc}")
        return None


def check_checksum(messages, kind, relative, data, expected):
    if data is None:
        return
    actual = sha256_hex(data)
    if actual != expected:
        messages.append(
            f"integrity: sha256 mismatch for {kind} `{relative}` "
            f"(manifest {expected}, actual {actual})"
        )


def parse_hub(engine, fmt, input_data):
    """Parse one source format to the CoreModel hub JSON."""
    if fmt == "odt":
        return engine.parse_odt_to_core(input_data)
    if fmt == "docx":
        return engine.parse_docx_to_core(input_data)
    if fmt == "asciidoc":
        return engine.parse_to_core(input_data)
    if fmt == "markdown":
        return engine.parse_markdown_to_core(input_data)
    if fmt == "selagraph":
        return engine.parse_selagraph_to_core(input_data)
    if fmt == "latex":
        return engine.parse_latex_to_core(input_data)
    if fmt == "rst":
        return engine.parse_rst_to_core(input_data)
    if fmt == "html":
        return engine.parse_html_to_core(input_data)
    if fmt == "cham":
        return engine.parse_cham_to_core(input_data)
    raise ValueError(f"no native lane parse for hub/{fmt}")


def parse_model(engine, entry, input_data):
    layer = entry["layer"]
    fmt = entry["format"]
    if layer == "hub":
        return parse_hub(engine, fmt, input_data)
    if layer == "mirror":
        # Serializer-side lane: parse the source format to the hub, then
        # project the CoreModel through the engine's Mirror serializer.
        return engine.core_to_mirror(parse_hub(engine, fmt, input_data))
    if layer == "format-model":
        if fmt == "asciidoc":
            return engine.parse("document", input_data)
        if fmt == "markdown":
            return engine.parse_markdown(input_data)
        if fmt == "selagraph":
            return engine.parse_selagraph(input_data)
        if fmt == "latex":
            return engine.parse_latex(input_data)
        if fmt == "rst":
            return engine.parse_rst(input_data)
        if fmt == "cham":
            return engine.parse_cham(input_data)
    raise ValueError(f"no native lane parse for {layer}/{fmt}")


def check_model(engine, entry, input_data, sealed_text, messages):
    try:
        actual_text = parse_model(engine, entry, input_data)
    except Exception as exc:  # noqa: BLE001 - report, never crash the sweep
        messages.append(f"parse failed: {exc}")
        return
    try:
        report = json.loads(ceradoc.conformance_compare(sealed_text, actual_text))
    except Exception as exc:  # noqa: BLE001
        messages.append(f"compare failed: {exc}")
        report = None
    if report is not None and not report.get("equal"):
        messages.append(
            "model diverges at {path}: runtime={runtime} sealed={sealed}".format(
                path=report.get("path"),
                runtime=report.get("runtime"),
                sealed=report.get("sealed"),
            )
        )
    try:
        actual_canonical = ceradoc.conformance_canonical(actual_text)
        sealed_canonical = ceradoc.conformance_canonical(sealed_text)
    except Exception as exc:  # noqa: BLE001
        messages.append(f"canonicalization failed: {exc}")
        return
    if actual_canonical != sealed_canonical:
        offset = first_byte_difference(actual_canonical, sealed_canonical)
        messages.append(
            "canonical serialization differs from the sealed output at byte "
            f"{offset} (runtime {len(actual_canonical.encode('utf-8'))} bytes, "
            f"sealed {len(sealed_canonical.encode('utf-8'))} bytes)"
        )


def covers(native_reach, entry):
    """Whether the manifest declares a native lane for the entry's (format, layer)."""
    reach = native_reach.get(entry["format"])
    return bool(reach and reach.get(REACH_KEY[entry["layer"]]))


def evaluate(vectors_dir, engine):
    manifest_path = os.path.join(vectors_dir, "manifest.yml")
    try:
        with open(manifest_path, encoding="utf-8") as handle:
            manifest_text = handle.read()
    except OSError as exc:
        raise ValueError(f"cannot read {manifest_path}: {exc}") from exc
    try:
        manifest = json.loads(ceradoc.conformance_manifest(manifest_text))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"{manifest_path}: {exc}") from exc
    native_reach = manifest["native_reach"]
    if not any(covers(native_reach, entry) for entry in manifest["entries"]):
        raise ValueError(
            "manifest lists no vectors for a native lane (native_reach: "
            f"{json.dumps(native_reach, sort_keys=True)})"
        )

    per_lane = {}
    failures = []
    checked = passed = failed = 0
    for entry in manifest["entries"]:
        messages = []
        input_bytes = read_bytes(vectors_dir, entry["input"], messages, "input")
        sealed_bytes = read_bytes(
            vectors_dir, entry["sealed"]["json"], messages, "sealed json"
        )
        yaml_bytes = read_bytes(
            vectors_dir, entry["sealed"]["yaml"], messages, "sealed yaml"
        )
        if entry["format"] in BINARY_FORMATS:
            input_payload = input_bytes
        else:
            input_payload = decode_text(input_bytes, entry["input"], messages, "input")
        sealed_text = decode_text(
            sealed_bytes, entry["sealed"]["json"], messages, "sealed json"
        )
        check_checksum(messages, "input", entry["input"], input_bytes, entry["sha256"]["input"])
        check_checksum(
            messages,
            "sealed json",
            entry["sealed"]["json"],
            sealed_bytes,
            entry["sha256"]["json"],
        )
        check_checksum(
            messages,
            "sealed yaml",
            entry["sealed"]["yaml"],
            yaml_bytes,
            entry["sha256"]["yaml"],
        )

        # Coverage is decided per (format, layer), from the manifest.
        if covers(native_reach, entry):
            checked += 1
            if input_payload is not None and sealed_text is not None:
                check_model(engine, entry, input_payload, sealed_text, messages)
            counts = per_lane.setdefault((entry["format"], entry["layer"]), [0, 0])
            if messages:
                counts[1] += 1
                failed += 1
            else:
                counts[0] += 1
                passed += 1
        if messages:
            failures.append({"vector": entry["id"], "messages": messages})

    lanes = []
    for coverage in manifest["lanes"]:
        lane_passed, lane_failed = (
            per_lane.get((coverage["format"], coverage["layer"]), [0, 0])
            if coverage["covered"]
            else [0, 0]
        )
        lanes.append(
            {
                "format": coverage["format"],
                "layer": coverage["layer"],
                "covered": coverage["covered"],
                "vectors": coverage["vectors"],
                "passed": lane_passed,
                "failed": lane_failed,
            }
        )

    return {
        "runtime": RUNTIME,
        "vectors": vectors_dir,
        "schema": manifest["schema"],
        "native_reach": native_reach,
        "native_lane_formats": manifest["native_lane_formats"],
        "coverage": manifest["coverage"],
        "lanes": lanes,
        "entries": len(manifest["entries"]),
        "covered": checked,
        "uncovered": len(manifest["entries"]) - checked,
        "passed": passed,
        "failed": failed,
        "failures": failures,
        "result": "pass" if not failures else "fail",
    }


def print_report(report):
    print(
        "conformance: runtime={} vectors={} schema={} entries={}".format(
            report["runtime"],
            report["vectors"],
            report["schema"],
            report["entries"],
        )
    )
    print("native_reach ({}):".format(", ".join(report["native_lane_formats"])))
    for fmt, reach in report["native_reach"].items():
        line = "  {fmt}: parse={parse} hub={hub}".format(
            fmt=fmt,
            parse="yes" if reach["parse"] else "no",
            hub="yes" if reach["hub"] else "no",
        )
        if "mirror" in reach:
            line += " mirror=" + ("yes" if reach["mirror"] else "no")
        print(line)
    print("coverage:")
    for line in report["coverage"]:
        print(f"  {line}")
    for failure in report["failures"]:
        for message in failure["messages"]:
            print(f"FAIL {failure['vector']}: {message}")
    for lane in report["lanes"]:
        key = f"{lane['format']}/{lane['layer']}"
        if lane["covered"]:
            print(f"lane {key}: {lane['passed']} passed, {lane['failed']} failed")
        else:
            print(f"lane {key}: not covered ({lane['vectors']} vectors)")
    if report["result"] == "pass":
        print(
            "result: PASS — {}/{} native-lane vectors conform ({} not covered: no native lane)".format(
                report["passed"], report["covered"], report["uncovered"]
            )
        )
    elif report["failed"] == 0:
        print(
            "result: FAIL — {} vector(s) failed integrity checks ({} not covered: no native lane)".format(
                len(report["failures"]), report["uncovered"]
            )
        )
    else:
        print(
            "result: FAIL — {}/{} native-lane vectors failed ({} not covered: no native lane)".format(
                report["failed"], report["covered"], report["uncovered"]
            )
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Replay the sealed parity vector corpus through the ceradoc-py "
            "binding. Coverage is decided per (format, layer) from the "
            "manifest's native_reach; a lane without a native lane is "
            "reported as not covered, never as a pass."
        )
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--vectors",
        default=None,
        help="directory holding manifest.yml (default: roundtrip/vectors)",
    )
    source.add_argument(
        "--ref",
        default=None,
        help="fetch ceradoc-ruby's roundtrip/vectors at <ref> (commit, tag or branch)",
    )
    parser.add_argument(
        "--report", default=None, help="write the JSON report (drift artifact) to <path>"
    )
    args = parser.parse_args(argv)

    try:
        temp_root = None
        if args.ref is not None:
            temp_root, vectors_dir = fetch_corpus(args.ref)
        else:
            vectors_dir = args.vectors or "roundtrip/vectors"
        engine = ceradoc.Ceradoc()
        report = evaluate(vectors_dir, engine)
    except Exception as exc:  # noqa: BLE001
        print(f"conformance: {exc}", file=sys.stderr)
        return 2
    finally:
        if "temp_root" in locals() and temp_root is not None:
            shutil.rmtree(temp_root, ignore_errors=True)

    print_report(report)
    if args.report:
        try:
            with open(args.report, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
        except OSError as exc:
            print(f"conformance: cannot write report {args.report}: {exc}", file=sys.stderr)
            return 2
    return 0 if report["result"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
