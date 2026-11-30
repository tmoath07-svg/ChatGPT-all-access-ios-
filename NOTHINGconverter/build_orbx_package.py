#!/usr/bin/env python3
"""Build a PS4/Orbx DLC package for the devesx-ls16 vehicle using NeoGen."""
from __future__ import annotations
import datetime
import importlib.util
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ENGINE_DIR = ROOT / "NOTHINGconverter"
INPUT_DIR = ENGINE_DIR / "input"
OUTPUT_DIR = ENGINE_DIR / "output"
WORK_DIR = ENGINE_DIR / "batch_work"
PACKAGE_DIR = ENGINE_DIR / "orbx-package"
VEHICLE = "devesx-ls16"
AUDIO_NAME = "lg124srt8thndrc"
AUDIO_PACK = "dlc_lg124srt8thndrc"

def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)

def load_neogen(home: Path):
    path = home / "NeoGen.py"
    require(path.is_file(), f"NeoGen.py missing: {path}")
    spec = importlib.util.spec_from_file_location("neogen_engine", path)
    require(spec is not None and spec.loader is not None, "Could not load NeoGen.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    source_archive = Path(os.environ["SOURCE_RAR"]).resolve()
    neogen_home = Path(os.environ["NEOGEN_HOME"]).resolve()
    require(source_archive.is_file(), f"Source archive missing: {source_archive}")
    require(neogen_home.is_dir(), f"NeoGen folder missing: {neogen_home}")

    # Reuse the tested converter pipeline, preserving all original metadata separately.
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    archive_copy = INPUT_DIR / source_archive.name
    if source_archive.resolve() != archive_copy.resolve():
        shutil.copy2(source_archive, archive_copy)
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["NOTHING_INPUT"] = archive_copy.name
    result = subprocess.run(
        [sys.executable, str(ENGINE_DIR / "run_github_conversion.py")],
        cwd=ROOT, env=env, text=True
    )
    require(result.returncode == 0, "NOTHING conversion stage failed; see logs above.")

    source_root = WORK_DIR / VEHICLE
    stream = source_root / "stream"
    data = source_root / "data"
    require(stream.is_dir() and data.is_dir(), "Expected source stream/ and data/ folders were not found.")

    converted_root = OUTPUT_DIR / VEHICLE / "stream"
    oft_files = sorted(converted_root.glob("*.oft"))
    dds_files = sorted((OUTPUT_DIR / VEHICLE).rglob("*.dds"))
    require(len(oft_files) == 2, f"Expected 2 OFT model files, found {len(oft_files)}.")
    require(len(dds_files) > 0, f"No DDS textures were generated.")
    for name in ("vehicles.meta", "handling.meta", "carvariations.meta", "carcols.meta"):
        require((data / name).is_file(), f"Required vehicle metadata missing: {name}")

    neogen = load_neogen(neogen_home)
    rpf_dir, mode_override, wine_bin = neogen.load_rpf_builder_settings()
    tex_dir, _, _ = neogen.load_texture_builder_settings()
    mode = neogen.detect_mode(mode_override)
    require(mode == "windows", f"Expected native Windows runner, got {mode!r}.")
    require(neogen.check_ragebuilder(rpf_dir, "rpf_builder_dir"), "NeoGen RPF builder dependencies are incomplete.")
    require(neogen.check_ragebuilder(tex_dir, "texture_builder_dir"), "NeoGen OTD builder dependencies are incomplete.")

    if PACKAGE_DIR.exists():
        shutil.rmtree(PACKAGE_DIR)
    package_root = PACKAGE_DIR / VEHICLE
    vehicles_stage = ENGINE_DIR / "vehicles-rpf-input"
    textures_stage = ENGINE_DIR / "textures-for-otd"
    for folder in (vehicles_stage, textures_stage):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)

    for model in oft_files:
        shutil.copy2(model, vehicles_stage / model.name)
    for tex in dds_files:
        shutil.copy2(tex, textures_stage / tex.name)

    # Build the Orbis texture dictionary from all 91 extracted DDS textures.
    print(f"BUILD OTD: {len(dds_files)} DDS -> {VEHICLE}.otd")
    otd_ok = neogen.run_texture_builder(
        str(textures_stage), VEHICLE, str(vehicles_stage), tex_dir, mode, wine_bin
    )
    otd_path = vehicles_stage / f"{VEHICLE}.otd"
    require(otd_ok and otd_path.is_file() and otd_path.stat().st_size > 0,
            "NeoGen did not produce the required OTD texture dictionary.")

    # Build the nested encrypted vehicles.rpf.
    platform_vehicle_dir = package_root / "ps4" / "levels" / "gta5" / "vehicles"
    platform_vehicle_dir.mkdir(parents=True, exist_ok=True)
    vehicles_rpf = platform_vehicle_dir / "vehicles.rpf"
    require(neogen.build_single_rpf(str(vehicles_stage), str(vehicles_rpf), rpf_dir, mode, wine_bin),
            "NeoGen failed to build vehicles.rpf.")
    require(neogen._rpf_enc_flag(str(vehicles_rpf)) == neogen.ENC_AES,
            "vehicles.rpf was created but its header is not AES encrypted.")

    # Preserve the source META files at the paths expected by the DLC content manifest.
    common_data = package_root / "common" / "data"
    common_data_gta5 = common_data / "levels" / "gta5"
    common_data_gta5.mkdir(parents=True, exist_ok=True)
    shutil.copy2(data / "vehicles.meta", common_data_gta5 / "vehicles.meta")
    for name in ("handling.meta", "carvariations.meta", "carcols.meta"):
        shutil.copy2(data / name, common_data / name)
    present_meta = ["vehicles.meta", "handling.meta", "carvariations.meta", "carcols.meta"]

    # Preserve the custom vehicle audio files in the PS4 DLC platform tree.
    audio_config_src = source_root / "audioconfig"
    audio_sfx_src = source_root / "sfx" / AUDIO_PACK
    audio_config_dst = package_root / "ps4" / "audio" / "config"
    audio_sfx_dst = package_root / "ps4" / "audio" / "sfx" / AUDIO_PACK
    audio_config_dst.mkdir(parents=True, exist_ok=True)
    audio_sfx_dst.mkdir(parents=True, exist_ok=True)
    audio_files = sorted(audio_config_src.glob("*.rel"))
    awc_files = sorted(audio_sfx_src.glob("*.awc"))
    require(len(audio_files) >= 2, "Expected custom audio .rel files were not found.")
    require(len(awc_files) >= 1, "Expected custom AWC sound pack was not found.")
    for f in audio_files:
        shutil.copy2(f, audio_config_dst / f.name)
    for f in awc_files:
        shutil.copy2(f, audio_sfx_dst / f.name)

    timestamp = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    content = neogen._build_vehicle_content_xml(VEHICLE, present_meta, ["vehicles.rpf"], [])
    audio_entries = []
    audio_enable = []
    audio_types = {
        f"audio/config/{AUDIO_NAME}_game.dat": "AUDIO_GAMEDATA",
        f"audio/config/{AUDIO_NAME}_sounds.dat": "AUDIO_SOUNDDATA",
        f"audio/sfx/{AUDIO_PACK}": "AUDIO_WAVEPACK",
    }
    for relpath, filetype in audio_types.items():
        full = f"dlc_{VEHICLE}:/%PLATFORM%/{relpath}"
        audio_entries.append(
            "    <Item><filename>" + full + "</filename><fileType>" + filetype +
            "</fileType><overlay value=\"true\" /><disabled value=\"true\" />"
            "<persistent value=\"false\" /></Item>"
        )
        audio_enable.append("        <Item>" + full + "</Item>")
    content = content.replace("  </dataFiles>", "\n".join(audio_entries) + "\n  </dataFiles>")
    content = content.replace("</filesToEnable>", "\n".join(audio_enable) + "\n</filesToEnable>")
    (package_root / "content.xml").write_text(content, encoding="utf-8")
    (package_root / "setup2.xml").write_text(
        neogen._build_vehicle_setup2_xml(VEHICLE, timestamp), encoding="utf-8"
    )

    # Package the complete DLC tree into its outer AES-encrypted dlc.rpf.
    final_dlc = PACKAGE_DIR / VEHICLE / "dlc.rpf"
    require(neogen.build_single_rpf(str(package_root), str(final_dlc), rpf_dir, mode, wine_bin),
            "NeoGen failed to build the outer dlc.rpf.")
    require(neogen._rpf_enc_flag(str(final_dlc)) == neogen.ENC_AES,
            "dlc.rpf was created but its header is not AES encrypted.")

    # Re-open both archives with NeoGen's own extractor and verify their contents.
    validation = ENGINE_DIR / "validation"
    if validation.exists():
        shutil.rmtree(validation)
    outer_extract = validation / "outer"
    neogen.extract_single_rpf(str(final_dlc), str(outer_extract))
    extracted_vehicles = outer_extract / "ps4" / "levels" / "gta5" / "vehicles" / "vehicles.rpf"
    require(extracted_vehicles.is_file(), "Outer RPF validation could not find nested vehicles.rpf.")
    inner_extract = validation / "vehicles"
    neogen.extract_single_rpf(str(extracted_vehicles), str(inner_extract))
    require((inner_extract / f"{VEHICLE}.otd").is_file(), "OTD missing after RPF round-trip validation.")
    for model in oft_files:
        require((inner_extract / model.name).is_file(), f"Model missing after RPF round-trip: {model.name}")
    for name in present_meta:
        rel = Path("common/data/levels/gta5/vehicles.meta") if name == "vehicles.meta" else Path("common/data") / name
        require((outer_extract / rel).is_file(), f"Metadata missing after outer RPF round-trip: {name}")
    require(len(list((outer_extract / "ps4" / "audio" / "sfx" / AUDIO_PACK).glob("*.awc"))) == len(awc_files),
            "Audio AWC files did not survive outer RPF round-trip.")

    install = PACKAGE_DIR / "INSTALL-ORBX.txt"
    install.write_text(
        "Copy the devesx-ls16 folder into:\n"
        "/data/orbx/gta/rpf/dlc_addon/\n\n"
        "The final path must be:\n"
        "/data/orbx/gta/rpf/dlc_addon/devesx-ls16/dlc.rpf\n\n"
        "Built with NeoGen Windows Terminal. Both nested RPF archives were reopened and checked.\n",
        encoding="utf-8"
    )
    report = [
        "BUILD RESULT: SUCCESS",
        f"Vehicle: {VEHICLE}",
        f"Models: {len(oft_files)} OFT",
        f"Textures: {len(dds_files)} DDS -> 1 OTD",
        f"Audio config: {len(audio_files)} REL",
        f"Audio waves: {len(awc_files)} AWC",
        "Metadata: vehicles.meta, handling.meta, carvariations.meta, carcols.meta",
        f"vehicles.rpf AES flag: 0x{neogen._rpf_enc_flag(str(vehicles_rpf)):08X}",
        f"dlc.rpf AES flag: 0x{neogen._rpf_enc_flag(str(final_dlc)):08X}",
        f"dlc.rpf size: {final_dlc.stat().st_size}",
        "Validation: outer and nested RPF extracted successfully; model/OTD/META/audio checked.",
    ]
    (PACKAGE_DIR / "BUILD-REPORT.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
