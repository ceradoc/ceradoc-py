"""Shared CHAM conformance corpus (hanologyorg/cham-format conformance/cham).

The corpus lives in the specification repository and is consumed by
`@hanology/cham` and all ceradoc runtimes. Locate it through
`CHAM_CONFORMANCE_DIR` or a sibling `cham-format` checkout; in CI set
`REQUIRE_CHAM_CONFORMANCE=1` so a missing corpus fails instead of skipping.
"""

import json
import os
from pathlib import Path
import sys

import ceradoc

CRATE_ROOT = Path(__file__).resolve().parent.parent


def corpus_dir():
    configured = os.environ.get("CHAM_CONFORMANCE_DIR")
    if configured:
        return Path(configured)
    for candidate in (
        CRATE_ROOT / "cham-format" / "conformance" / "cham",
        CRATE_ROOT.parent / "cham-format" / "conformance" / "cham",
    ):
        if (candidate / "manifest.yaml").is_file():
            return candidate
    return None


def parse_manifest(text):
    cases = []
    current = None
    pending_code = None
    for line in text.splitlines():
        trimmed = line.strip()
        if not trimmed or trimmed.startswith("#"):
            continue
        if trimmed.startswith("- name: "):
            if current is not None:
                cases.append(current)
            current = {
                "name": trimmed[len("- name: "):].strip(),
                "path": "",
                "valid": True,
                "diagnostics": [],
            }
            pending_code = None
        elif current is not None:
            if trimmed.startswith("path: "):
                current["path"] = trimmed[len("path: "):].strip()
            elif trimmed.startswith("valid: "):
                current["valid"] = trimmed[len("valid: "):].strip() == "true"
            elif trimmed.startswith("- code: "):
                pending_code = trimmed[len("- code: "):].strip()
            elif trimmed.startswith("severity: "):
                if pending_code is not None:
                    current["diagnostics"].append(
                        {
                            "code": pending_code,
                            "severity": trimmed[len("severity: "):].strip(),
                        }
                    )
                    pending_code = None
    if current is not None:
        cases.append(current)
    return cases


def main() -> int:
    directory = corpus_dir()
    if directory is None:
        if os.environ.get("REQUIRE_CHAM_CONFORMANCE") == "1":
            print("CHAM conformance corpus not found; set CHAM_CONFORMANCE_DIR", file=sys.stderr)
            return 1
        print("skipping: CHAM conformance corpus not found")
        return 0

    cases = parse_manifest((directory / "manifest.yaml").read_text(encoding="utf-8"))
    if not cases:
        print("conformance manifest has no cases", file=sys.stderr)
        return 1

    core = ceradoc.Ceradoc()
    failures = []
    for case in cases:
        source = (directory / case["path"]).read_text(encoding="utf-8")
        actual = json.loads(core.validate_cham(source))
        has_error = any(d.get("severity") == "error" for d in actual)
        if has_error == case["valid"]:
            failures.append(
                f"{case['name']}: expected valid={case['valid']} but diagnostics={actual!r}"
            )
            continue
        for expected in case["diagnostics"]:
            if not any(
                d.get("code") == expected["code"] and d.get("severity") == expected["severity"]
                for d in actual
            ):
                failures.append(
                    f"{case['name']}: missing expected {expected['code']} "
                    f"{expected['severity']} in {actual!r}"
                )
    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        print(
            f"CHAM conformance corpus FAILED: {len(failures)} failure(s) "
            f"across {len(cases)} case(s)",
            file=sys.stderr,
        )
        return 1
    print(f"CHAM conformance corpus OK: {len(cases)}/{len(cases)} case(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
