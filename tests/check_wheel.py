"""Packaging gate: verify the built wheel ships the extension and type stubs."""

import glob
import sys
import zipfile


def main() -> int:
    wheels = sorted(glob.glob("dist/*.whl"))
    if not wheels:
        print("no wheel found under dist/", file=sys.stderr)
        return 1
    wheel = wheels[0]
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
    required = [
        "ceradoc/__init__.py",
        "ceradoc/__init__.pyi",
        "ceradoc/py.typed",
    ]
    for path in required:
        if path not in names:
            print(f"{wheel}: missing required file {path}", file=sys.stderr)
            return 1
    if not any(
        name.startswith("ceradoc/ceradoc") and name.endswith((".so", ".pyd"))
        for name in names
    ):
        print(f"{wheel}: missing compiled extension module", file=sys.stderr)
        return 1
    print(f"Python wheel contents OK: {wheel} ({len(names)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
