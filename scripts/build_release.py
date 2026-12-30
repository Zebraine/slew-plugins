#!/usr/bin/env python3
"""Build the seven official guests and stage a schema 1 Slew repository."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = "wasm32-unknown-unknown"
REPOSITORY = "Zebraine/slew-plugins"
MANIFEST = "slew-plugins.json"
MODULES = (
    "course",
    "display",
    "input",
    "lumen-io",
    "ttl",
    "ttl-combinational",
    "ttl-sequential",
)


def build_guests(target_dir: Path, stage: Path) -> list[Path]:
    env = os.environ.copy()
    # Global flags take precedence over Cargo's target-specific flags.
    env.pop("RUSTFLAGS", None)
    env.pop("CARGO_ENCODED_RUSTFLAGS", None)
    home = env.get("CARGO_HOME") or Path.home() / ".cargo"
    env["CARGO_TARGET_WASM32_UNKNOWN_UNKNOWN_RUSTFLAGS"] = (
        f"--remap-path-prefix={home}=/cargo"
    )
    packages = [f"slew-{name}-plugin" for name in MODULES]
    cmd = ["cargo", "build", "--release", "--target", TARGET, "--locked"]
    for package in packages:
        cmd.extend(["-p", package])
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)

    paths = []
    for name, package in zip(MODULES, packages, strict=True):
        source = target_dir / TARGET / "release" / (package.replace("-", "_") + ".wasm")
        if not 1 <= source.stat().st_size <= 4 * 1024 * 1024:
            raise SystemExit(f"Invalid module size for {name}")
        paths.append(shutil.copyfile(source, stage / f"{name}.wasm"))
    return paths


def host_command(name: str, binary: str) -> list[str]:
    return [
        "cargo",
        "run",
        "--locked",
        "-p",
        f"slew-{name}-plugin",
        "--features",
        "host-check",
        "--bin",
        binary,
        "--",
    ]


def validate_name(value: str) -> None:
    if (
        not value.strip()
        or len(value.encode()) > 1024
        or any(unicodedata.category(char) == "Cc" for char in value)
    ):
        raise SystemExit(f"Invalid display name {value!r}")


def manifest_entry(path: Path, description: dict, tag: str | None) -> dict:
    name = path.stem
    if description["id"] != f"org.slew.{name}" or description["abi"] != 5:
        raise SystemExit(f"Unexpected Describe identity or ABI for {name}")
    validate_name(description["name"])
    data = path.read_bytes()
    url = (
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/{path.name}"
        if tag
        else path.name
    )
    entry = {
        "kind": "wasm",
        "id": description["id"],
        "version": description["version"],
        "name": description["name"],
        "abi": description["abi"],
        "filename": path.name,
        "url": url,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
        "min_slew_version": "0.8.0",
    }
    dictionary = ROOT / "plugins" / name / "locales" / "zh-CN.json"
    translations = json.loads(dictionary.read_bytes())
    if entry["name"] in translations:
        label = translations[entry["name"]]
        validate_name(label)
        entry["locales"] = {"zh-CN": label}
    return entry


def release_lock(entries: list[dict], tag: str) -> dict:
    locked = []
    for name, entry in zip(MODULES, entries, strict=True):
        filename = entry["filename"]
        locked.append(
            {
                "name": name,
                "id": entry["id"],
                "version": entry["version"],
                "abi": entry["abi"],
                "target_path": f"plugins/{name}/{filename}",
                "url": f"https://github.com/{REPOSITORY}/releases/download/{tag}/{filename}",
                "sha256": entry["sha256"],
                "size": entry["size"],
            }
        )
    return {"schema": 1, "repository": REPOSITORY, "tag": tag, "entries": locked}


def write_json(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("dist"))
    parser.add_argument(
        "--check", action="store_true", help="Run all dedicated host checks"
    )
    parser.add_argument(
        "--emit-lock", type=Path, help="Write a candidate Slew lockfile"
    )
    parser.add_argument(
        "--tag", help="Check the release tag against the workspace version"
    )
    args = parser.parse_args()
    out = args.out.resolve()
    if args.emit_lock:
        if not args.tag:
            parser.error("--emit-lock requires --tag")
        assets = [out / MANIFEST, *(out / f"{name}.wasm" for name in MODULES)]
        if args.emit_lock.resolve() in assets:
            parser.error("The lockfile must be separate from release assets")

    metadata = json.loads(
        subprocess.check_output(
            ["cargo", "metadata", "--no-deps", "--format-version=1", "--locked"],
            cwd=ROOT,
        )
    )
    if args.tag is not None and any(
        args.tag != "v" + package["version"] for package in metadata["packages"]
    ):
        parser.error("--tag must match the workspace version (vX.Y.Z)")

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        stage = Path(temporary)
        paths = build_guests(Path(metadata["target_directory"]), stage)
        # The pinned Wasmtime host validates the actual binaries before Describe.
        output = subprocess.check_output(
            [*host_command("course", "plugin-describe"), *paths], cwd=ROOT
        )
        entries = [
            manifest_entry(path, json.loads(line), args.tag)
            for path, line in zip(paths, output.splitlines(), strict=True)
        ]
        if args.check or args.emit_lock:
            for path in paths:
                cmd = host_command(path.stem, f"{path.stem}-plugin-check")
                subprocess.run([*cmd, path], cwd=ROOT, check=True)

        write_json(stage / MANIFEST, {"schema": 1, "entries": entries})
        for path in [*paths, stage / MANIFEST]:
            path.replace(out / path.name)
    if args.emit_lock:
        write_json(args.emit_lock, release_lock(entries, args.tag))


if __name__ == "__main__":
    main()
