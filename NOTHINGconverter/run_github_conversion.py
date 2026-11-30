#!/usr/bin/env python3
"""Batch-convert supported files from one ZIP or RAR Release asset."""
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT / "input"
WORK_DIR = ROOT / "batch_work"
OUTPUT_DIR = ROOT / "output"
sys.path.insert(0, str(ROOT))

import nothingconverter as engine  # noqa: E402

name = os.environ.get("NOTHING_INPUT", "").strip()
if not name or Path(name).name != name or Path(name).suffix.lower() not in (".zip", ".rar"):
    raise SystemExit("ERROR: Release asset must be one ZIP or RAR archive.")

archive = INPUT_DIR / name
if not archive.is_file():
    raise SystemExit(f"ERROR: archive not found: {archive}")

for folder in (WORK_DIR, OUTPUT_DIR):
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)

MAX_EXPANDED = 1024 * 1024 * 1024

if archive.suffix.lower() == ".zip":
    total_size = 0
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = PurePosixPath(info.filename)
            if rel.is_absolute() or ".." in rel.parts or not rel.parts:
                raise SystemExit(f"ERROR: unsafe path inside ZIP: {info.filename}")
            total_size += info.file_size
            if total_size > MAX_EXPANDED:
                raise SystemExit("ERROR: archive expands beyond the 1 GiB safety limit.")
            dest = WORK_DIR.joinpath(*rel.parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, dest.open("wb") as dst:
                shutil.copyfileobj(src, dst)
else:
    # 7-Zip handles a wider range of RAR variants than the previous unar-only path.
    # Keep unar as a fallback for archives that 7-Zip cannot read.
    extractors = []
    seven_zip = shutil.which("7zz") or shutil.which("7z")
    if seven_zip:
        extractors.append(("7-Zip", [seven_zip, "x", "-y", "-bd", f"-o{WORK_DIR}", str(archive)]))
    unar = shutil.which("unar")
    if unar:
        extractors.append(("unar", [unar, "-q", "-f", "-o", str(WORK_DIR), str(archive)]))
    if not extractors:
        raise SystemExit("ERROR: no RAR extractor is installed (7zz/7z or unar).")

    extraction_errors = []
    extracted = False
    for label, command in extractors:
        # Remove partial files from a failed extractor before trying the fallback.
        for child in WORK_DIR.iterdir():
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        result = subprocess.run(command, text=True, capture_output=True)
        if result.returncode == 0:
            print(f"RAR extraction succeeded with {label}.")
            extracted = True
            break
        detail = (result.stderr or result.stdout or "No extractor diagnostics.").strip()
        extraction_errors.append(f"{label} (exit {result.returncode}): {detail[-2500:]}")
        print(f"WARNING: {label} could not extract the archive; trying fallback if available.")

    if not extracted:
        raise SystemExit("ERROR: all available RAR extractors failed. The archive may be damaged, unsupported, or password-protected.\n" + "\n".join(extraction_errors))

    total_size = 0
    for p in WORK_DIR.rglob("*"):
        if p.is_symlink():
            raise SystemExit(f"ERROR: symlinks are not allowed inside archives: {p}")
        if p.is_file():
            try:
                p.resolve().relative_to(WORK_DIR.resolve())
            except ValueError:
                raise SystemExit(f"ERROR: unsafe extracted path: {p}")
            total_size += p.stat().st_size
            if total_size > MAX_EXPANDED:
                raise SystemExit("ERROR: archive expands beyond the 1 GiB safety limit.")

supported = set(engine.FILE_TYPES)
files = sorted(p for p in WORK_DIR.rglob("*") if p.is_file() and p.suffix.lower() in supported)
if not files:
    raise SystemExit("ERROR: archive contains no supported NOTHING file types.")

print(f"ARCHIVE: {name}")
print(f"SUPPORTED FILES FOUND: {len(files)}")
print("NOTICE: engine output is not proof of in-game compatibility.")

success = 0
failed = 0
for index, source in enumerate(files, 1):
    rel = source.relative_to(WORK_DIR)
    ext = source.suffix.lower()
    config = engine.FILE_TYPES[ext]
    mode = config["patch"]
    print(f"\n[{index}/{len(files)}] {rel} -> {config['out']} ({config['desc']})")

    if mode == "otd":
        print("SKIP: DDS-to-OTD requires ragebuilder.exe and is not enabled on hosted Actions.")
        failed += 1
        continue

    if mode is True and source.read_bytes()[:4] != engine.RSC7_MAGIC:
        print("SKIP: not RSC7; current engine would only rename/copy this file.")
        failed += 1
        continue

    try:
        ok = engine.process_file(str(source), failed_folder=None)
        if not ok:
            failed += 1
            continue

        target_dir = OUTPUT_DIR / rel.parent
        target_dir.mkdir(parents=True, exist_ok=True)
        if mode == "ytd":
            generated = source.parent / source.stem
            if not generated.is_dir():
                print("ERROR: YTD output folder was not created.")
                failed += 1
                continue
            dest = target_dir / generated.name
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(generated, dest)
        else:
            generated = source.with_suffix(config["out"])
            if not generated.is_file():
                print(f"ERROR: expected output missing: {generated.name}")
                failed += 1
                continue
            shutil.copy2(generated, target_dir / generated.name)
        success += 1
    except Exception as exc:
        print(f"ERROR: {exc}")
        failed += 1

print(f"\nBATCH RESULT: success={success}, failed_or_skipped={failed}, total={len(files)}")
if success == 0:
    raise SystemExit("No files were converted successfully.")
print("OUTPUT DIRECTORY:", OUTPUT_DIR)
for p in sorted(OUTPUT_DIR.rglob("*")):
    if p.is_file():
        print(f"OUTPUT_FILE: {p.relative_to(OUTPUT_DIR)} ({p.stat().st_size} bytes)")
