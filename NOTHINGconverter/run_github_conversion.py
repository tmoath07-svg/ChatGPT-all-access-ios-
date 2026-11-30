#!/usr/bin/env python3
"""Non-interactive GitHub Actions entry point for the existing NOTHING engine."""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT / "input"
OUTPUT_DIR = ROOT / "output"
sys.path.insert(0, str(ROOT))

import nothingconverter as engine  # noqa: E402

name = os.environ.get("NOTHING_INPUT", "").strip()
if not name or Path(name).name != name:
    raise SystemExit("ERROR: supply a file name only, not a path.")

source = INPUT_DIR / name
if not source.is_file():
    raise SystemExit(f"ERROR: input file not found: {source}")

ext = source.suffix.lower()
if ext not in engine.FILE_TYPES:
    raise SystemExit(f"ERROR: unsupported extension: {ext}")

config = engine.FILE_TYPES[ext]
mode = config["patch"]

# DDS-to-OTD invokes a bundled Windows executable. Keep it out of this
# hosted workflow until its runtime and binary provenance are validated.
if mode == "otd":
    raise SystemExit("ERROR: .dds -> .otd is not enabled in hosted Actions yet; it requires ragebuilder.exe.")

# Prevent the engine's current fallback from reporting a renamed non-RSC7
# model as a successful conversion.
if mode is True:
    raw = source.read_bytes()
    if raw[:4] != engine.RSC7_MAGIC:
        raise SystemExit("ERROR: this file does not start with RSC7. The current engine would only rename/copy it, so no output was produced.")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
for item in OUTPUT_DIR.iterdir():
    if item.is_dir():
        shutil.rmtree(item)
    else:
        item.unlink()

print(f"INPUT: {source.name}")
print(f"MODE: {config['desc']}")
print("WARNING: this runs the repository's current conversion logic; it does not prove in-game compatibility.")

ok = engine.process_file(str(source), failed_folder=None)
if not ok:
    raise SystemExit("CONVERSION FAILED. See log above.")

if mode == "ytd":
    generated = source.parent / source.stem
    if not generated.is_dir():
        raise SystemExit("ERROR: engine reported success but no extracted texture folder exists.")
    shutil.copytree(generated, OUTPUT_DIR / generated.name)
else:
    generated = source.with_suffix(config["out"])
    if not generated.is_file():
        raise SystemExit(f"ERROR: engine reported success but output is missing: {generated.name}")
    shutil.copy2(generated, OUTPUT_DIR / generated.name)

print("RESULT: output copied to NOTHINGconverter/output/")
for p in sorted(OUTPUT_DIR.rglob("*")):
    if p.is_file():
        print(f"OUTPUT_FILE: {p.relative_to(OUTPUT_DIR)} ({p.stat().st_size} bytes)")
