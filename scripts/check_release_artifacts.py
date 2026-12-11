"""Inspect the six RC1 distributions without extracting or executing their contents."""

import hashlib
import json
import sys
import tarfile
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    "fednow_iso20022": ("0.1.0", "MIT"),
    "fednow_iso20022_schemas": ("1.0.0", "MIT AND LicenseRef-SWIFTStandards"),
    "fednow_simulator": ("0.1.0", "MIT"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(directory):
    expected = {
        f"{name}-{version}{suffix}"
        for name, (version, _) in PACKAGES.items()
        for suffix in (".tar.gz", "-py3-none-any.whl")
    }
    paths = [p for p in directory.iterdir() if p.name != ".gitignore"]
    ignore = directory / ".gitignore"
    require(not ignore.exists() or ignore.read_text().strip() == "*", "Unexpected ignore file")
    require({p.name for p in paths} == expected, "Expected exactly six artifacts")
    records = []
    for path in sorted(paths):
        package = next(n for n in PACKAGES if path.name.startswith(n + "-"))
        version, license_expression = PACKAGES[package]
        if path.suffix == ".whl":
            with zipfile.ZipFile(path) as archive:
                require(
                    len(archive.namelist()) == len(set(archive.namelist())), "Duplicate ZIP path"
                )
                content = {n: archive.read(n) for n in archive.namelist() if not n.endswith("/")}
            metadata_names = [n for n in content if n.endswith(".dist-info/METADATA")]
        else:
            with tarfile.open(path) as archive:
                members = archive.getmembers()
                require(
                    not any(m.issym() or m.islnk() or m.isdev() for m in members), "Archive link"
                )
                require(len(members) == len({m.name for m in members}), "Duplicate tar path")
                content = {m.name: archive.extractfile(m).read() for m in members if m.isfile()}
            metadata_names = [n for n in content if n.count("/") == 1 and n.endswith("/PKG-INFO")]
        for name in content:
            parts = PurePosixPath(name).parts
            require(not name.startswith("/") and ".." not in parts, "Unsafe archive path")
            require(
                not {".git", ".venv", "__pycache__", ".env", "credentials.json"} & set(parts),
                f"Unintended file: {name}",
            )
            require(not name.endswith((".pyc", ".pem", ".key")), f"Unintended file: {name}")
        require(len(metadata_names) == 1, "Missing or duplicate package metadata")
        metadata = BytesParser().parsebytes(content[metadata_names[0]])
        require(metadata["Name"].replace("-", "_") == package, "Package name")
        require(metadata["Version"] == version, "Package version")
        require(metadata["Requires-Python"] == ">=3.12", "Python version constraint")
        require(metadata["License-Expression"] == license_expression, "License expression")
        require(bool(metadata.get_payload().strip()), "Missing long description")
        dependencies = metadata.get_all("Requires-Dist", [])
        if package == "fednow_iso20022_schemas":
            require(not dependencies, "Schema package must be standard-library-only")
        elif package == "fednow_simulator":
            require(dependencies == ["fednow-iso20022==0.1.0"], "Simulator dependency pin")
        else:
            require(
                sorted(dependencies) == ["fednow-iso20022-schemas==1.0.0", "lxml<7,>=5.3"],
                "SDK dependencies",
            )
        require(
            any(n.endswith("/LICENSE") and b"MIT License" in b for n, b in content.items()),
            "Missing original-code MIT notice",
        )
        if package == "fednow_iso20022_schemas":
            manifest_path = (
                ROOT / "packages/iso-schemas/src/fednow_iso20022_schemas/data/manifest.json"
            )
            manifest = json.loads(manifest_path.read_bytes())
            found = [b for n, b in content.items() if n.endswith("/data/manifest.json")]
            require(found == [manifest_path.read_bytes()], "Schema provenance changed")
            for name, details in manifest["assets"].items():
                matches = [b for n, b in content.items() if n.endswith("/data/" + name)]
                require(
                    len(matches) == 1
                    and hashlib.sha256(matches[0]).hexdigest() == details["sha256"],
                    f"Schema/license hash: {name}",
                )
        records.append(
            {
                "file": path.name,
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "package": metadata["Name"],
                "version": version,
                "license_expression": license_expression,
                "dependencies": dependencies,
            }
        )
    return records


if __name__ == "__main__":
    require(len(sys.argv) == 2, "Usage: check_release_artifacts.py DIST_DIRECTORY")
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
