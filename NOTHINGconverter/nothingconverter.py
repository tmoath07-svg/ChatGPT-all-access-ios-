#!/usr/bin/env python3
"""
NOTHING Tool Ultimate Suite for GTA 5 PS4 v2.0
Includes: Advanced Model Converter, YTD Texture Extractor, DDS-to-OTD Builder, One-Click DLC Scanner & Extended Format Support
"""

import sys
import os
import glob
import gc
import struct
import zlib
import shutil
import time
import platform
import re
import shlex
import threading
import itertools
import math
import random
from pathlib import Path

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

# --- ANSI & COLOR PALETTES ---
def _supports_ansi():
    if os.environ.get('NO_COLOR'):
        return False
    if os.environ.get('TERM') == 'dumb':
        return False
    if sys.platform == 'win32':
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong(0)
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
            return True
        except Exception:
            return False
    try:
        return sys.stdout.isatty()
    except Exception:
        return False

ANSI = _supports_ansi()
RESET = '\033[0m' if ANSI else ''

BOLD = "\033[1m" if ANSI else ""
MAGENTA = "\033[95m" if ANSI else ""
CYAN = "\033[96m" if ANSI else ""
GREEN = "\033[92m" if ANSI else ""
YELLOW = "\033[93m" if ANSI else ""
RED = "\033[91m" if ANSI else ""
BLUE = "\033[94m" if ANSI else ""
PINK = "\033[38;5;213m" if ANSI else ""
ORANGE = "\033[38;5;208m" if ANSI else ""
PURPLE = "\033[38;5;135m" if ANSI else ""
TEAL = "\033[38;5;51m" if ANSI else ""

_PALETTE = [
    (255,  30,  30),
    (255, 140,   0),
    (255, 230,   0),
    ( 30, 220,  30),
    (  0, 180, 255),
    ( 80,  80, 255),
    (180,   0, 255),
    (255,   0, 180),
]

_CYAN = (0, 220, 220)

def _col(r, g, b, text):
    if not ANSI:
        return text
    return '\033[38;2;{};{};{}m{}{}'.format(r, g, b, text, RESET)

def cprint(text):
    print(_col(_CYAN[0], _CYAN[1], _CYAN[2], text))

def vprint(text, slot=0):
    if not ANSI:
        print(text)
        return
    r, g, b = _PALETTE[slot % len(_PALETTE)]
    print(_col(r, g, b, text))

def rdiv(char='─', width=26, slot=0):
    vprint(char * width, slot)

def term_width():
    return shutil.get_terminal_size(fallback=(80, 24)).columns

BANNER_WORD = "NOTHING"
BANNER_COLORS = [BLUE, RED, CYAN, BLUE, RED, PURPLE, ORANGE]

def print_banner_title():
    letters = ""
    for idx, ch in enumerate(BANNER_WORD):
        color = BANNER_COLORS[idx % len(BANNER_COLORS)]
        letters += f"{color}{BOLD}{ch}{RESET}"
    print()
    print(f"{BOLD}{letters}{RESET}")

# --- BOOT UP SCREEN / HEADER ---
def print_header():
    print_banner_title()
    print()
    cprint("╔════════════════════════════════════════════════════╗")
    cprint("║       GTA V & PS4 MODEL / TEXTURE TOOL SUITE       ║")
    cprint("╠════════════════════════════════════════════════════╣")
    cprint("║  _   _  ___ _____ _   _ _   _ _____ _   _ _____    ║")
    cprint("║ | \\ | |/ _ \\_   _| | | | \\ | |_   _| \\ | | ____|   ║")
    cprint("║ |  \\| | | | || | | |_| |  \\| | | | |  \\| |  _|     ║")
    cprint("║ | |\\  | |_| || | |  _  | |\\  | | | | |\\  | |___    ║")
    cprint("║ |_| \\_|\\___/ |_| |_| |_|_| \\_| |_| |_| |_|_____|    ║")
    cprint("╠════════════════════════════════════════════════════╣")
    cprint("║      🔥 SONY PLAYSTATION 4 & GTA 5 ENGINE 🔥       ║")
    cprint("╚════════════════════════════════════════════════════╝")

GTAV1_LE         = struct.pack('<Q', 0x7755555555996996)
PS4_LE           = struct.pack('<Q', 8598872888530528406)
RSC7_MAGIC       = b'RSC7'
RSC7_HEADER_SIZE = 16

# --- DDS / D3D CONSTANTS & HELPERS FOR YTD ---
DDS_MAGIC  = b"DDS "
FMT_DXT1=0x31545844; FMT_DXT3=0x33545844; FMT_DXT5=0x35545844
FMT_ATI1=0x31495441; FMT_ATI2=0x32495441; FMT_BC7=0x20374342
FMT_A8R8G8B8=21; FMT_A1R5G5B5=25; FMT_A4R4G4B4=26

def u8 (d,o): return struct.unpack_from("<B",d,o)[0]
def u16(d,o): return struct.unpack_from("<H",d,o)[0]
def u32(d,o): return struct.unpack_from("<I",d,o)[0]
def u64(d,o): return struct.unpack_from("<Q",d,o)[0]
def ptr_off(p): return p & 0x0FFFFFFF

def cstring(data, off, maxlen=256):
    end = data.find(b'\x00', off, off+maxlen)
    return (data[off:end] if end!=-1 else data[off:off+maxlen]).decode("latin-1","replace")

def decode_rsc7_size(flag):
    base = (
          ((flag >> 17) & 0x7f)
        + (((flag >> 11) & 0x3f) << 1)
        + (((flag >>  7) & 0x0f) << 2)
        + (((flag >>  5) & 0x03) << 3)
        + (((flag >>  4) & 0x01) << 4)
    )
    return base * (0x2000 << (flag & 0xF))

def decompress_payload(data):
    if not data:
        return b""
    for wbits in (15, -15, 31):
        try:
            return zlib.decompress(data, wbits)
        except (zlib.error, ValueError, EOFError):
            pass
    return data

def decompress_ytd_rsc7(raw):
    if not raw:
        raise ValueError("Empty file (0 bytes)")
    if len(raw) < 16:
        raise ValueError(f"File is too small for an RSC7 header ({len(raw)} bytes)")
    if raw[:4] != RSC7_MAGIC:
        raise ValueError(f"Not an RSC7 file")
    virt_flags = u32(raw, 8)
    virt_size  = decode_rsc7_size(virt_flags)
    dec = decompress_payload(raw[16:])
    if not dec:
        raise ValueError("RSC7 payload is empty")
    if virt_size > 512 * 1024 * 1024:
        raise ValueError(f"Invalid virtual size: {virt_size:,} bytes")
    virt = dec[:virt_size]
    if len(virt) < virt_size:
        virt = virt.ljust(virt_size, b'\x00')
    phys = dec[virt_size:]
    return virt, phys

_BLK = {FMT_DXT1:(4,4,8), FMT_ATI1:(4,4,8), FMT_DXT3:(4,4,16), FMT_DXT5:(4,4,16), FMT_ATI2:(4,4,16), FMT_BC7:(4,4,16)}
_BPP = {FMT_A8R8G8B8:32, FMT_A1R5G5B5:16, FMT_A4R4G4B4:16}

def mip_bytes(w, h, fmt):
    bi = _BLK.get(fmt)
    if bi:
        bw,bh,bpb = bi
        return max(1,(w+bw-1)//bw) * max(1,(h+bh-1)//bh) * bpb
    return max(1,w) * max(1,h) * (_BPP.get(fmt,32)//8)

def extract_pixels(phys, off, w, h, mips, fmt):
    total = 0; cw,ch = w,h
    for _ in range(max(mips,1)):
        total += mip_bytes(cw,ch,fmt); cw=max(1,cw>>1); ch=max(1,ch>>1)
    avail = len(phys) - off
    return phys[off:off+min(total,avail)] if avail>0 else b''

def build_dds(tex):
    w,h,mips,fmt,px = tex["width"],tex["height"],tex["mips"],tex["fmt"],tex["pixels"]
    bi = _BLK.get(fmt)
    DDPF_FOURCC=0x04; DDPF_RGB=0x40; DDPF_ALPHAPIXELS=0x01
    DDSD_CAPS=0x1; DDSD_HEIGHT=0x2; DDSD_WIDTH=0x4; DDSD_PITCH=0x8
    DDSD_PIXELFORMAT=0x1000; DDSD_MIPMAPCOUNT=0x20000; DDSD_LINEARSIZE=0x80000
    DDSCAPS_COMPLEX=0x8; DDSCAPS_TEXTURE=0x1000; DDSCAPS_MIPMAP=0x400000
    if bi:
        _,_,bpb = bi
        pitch = max(1,(w+3)//4) * max(1,(h+3)//4) * bpb
        pff=DDPF_FOURCC; fcc=fmt; bits=r=g=b=a=0
        ddsd=DDSD_CAPS|DDSD_HEIGHT|DDSD_WIDTH|DDSD_PIXELFORMAT|DDSD_LINEARSIZE
    else:
        bpp=_BPP.get(fmt,32); pitch=max(1,(w*bpp+7)//8)
        pff=DDPF_RGB|DDPF_ALPHAPIXELS; fcc=0; bits=bpp
        r,g,b,a=(0x00FF0000,0x0000FF00,0x000000FF,0xFF000000) if bpp==32 else (0x7C00,0x03E0,0x001F,0x8000)
        ddsd=DDSD_CAPS|DDSD_HEIGHT|DDSD_WIDTH|DDSD_PIXELFORMAT|DDSD_PITCH
    if mips>1: ddsd|=DDSD_MIPMAPCOUNT
    caps=DDSCAPS_TEXTURE|(DDSCAPS_MIPMAP|DDSCAPS_COMPLEX if mips>1 else 0)
    pf =struct.pack("<IIIIIIII",32,pff,fcc,bits,r,g,b,a)
    hdr=struct.pack("<IIIIIII",124,ddsd,h,w,pitch,1,mips)
    hdr+=b'\x00'*44+pf+struct.pack("<IIII",caps,0,0,0)+b'\x00'*4
    return DDS_MAGIC+hdr+px

def parse_ytd(virt, phys):
    textures = []
    tex_arr_ptr = u64(virt, 0x30)
    tex_count   = u16(virt, 0x38)
    if tex_count == 0 or tex_count > 4096:
        return textures
    arr_off = ptr_off(tex_arr_ptr)
    for i in range(tex_count):
        try:
            tex_ptr = u64(virt, arr_off + i*8)
            if tex_ptr == 0: continue
            tb = ptr_off(tex_ptr)
            name_ptr = u64(virt, tb + 0x28)
            name = cstring(virt, ptr_off(name_ptr)) if name_ptr else f"tex_{i}"
            name = name.strip('\x00').strip() or f"tex_{i}"
            safe = "".join(c for c in name if c.isalnum() or c in "._-") or f"tex_{i}"
            width  = u16(virt, tb + 0x50)
            height = u16(virt, tb + 0x52)
            mips   = u8 (virt, tb + 0x54)
            fmt    = u32(virt, tb + 0x58)
            pix_ptr = u64(virt, tb + 0x70)
            pixels  = extract_pixels(phys, ptr_off(pix_ptr), width, height, mips, fmt)
            textures.append({"name":safe, "width":width, "height":height, "mips":max(mips,1), "fmt":fmt, "pixels":pixels})
        except:
            pass
    return textures

def check_folder_size(unpacked_folder):
    total_bytes = 0
    for run_dir, dirs, files in os.walk(unpacked_folder):
        for f in files:
            if f.lower().endswith('.dds'):
                try: total_bytes += os.path.getsize(os.path.join(run_dir, f))
                except OSError: pass
    total_mb = total_bytes / (1024 * 1024)
    if total_mb > 130:
        vprint(f"    [!] WARNING: Total texture size ({total_mb:.2f} MB) is above 130 MB.", SLOT_WARN)
        try: answer = input(f"{YELLOW}    Continue and leave this YTD skipped? [Y/N]: {RESET}").strip().lower()
        except: answer = 'n'
        if answer in ('y','yes'):
            return 'skip'
        return 'stop'
    return 'ok'

def process_ytd_file(filepath):
    try:
        raw = Path(filepath).read_bytes()
        virt, phys = decompress_ytd_rsc7(raw)
        textures = parse_ytd(virt, phys)
        if not textures:
            vprint("    [WARN] No textures found in YTD", SLOT_WARN)
            return False
        out_dir = Path(filepath).parent / Path(filepath).stem
        out_dir.mkdir(parents=True, exist_ok=True)
        ok = 0
        for tex in textures:
            if not tex["pixels"]: continue
            name = tex["name"]
            if not name.lower().endswith(".dds"): name += ".dds"
            dest = out_dir / name
            dest.write_bytes(build_dds(tex))
            ok += 1
            
        size_status = check_folder_size(str(out_dir))
        if size_status in ('skip', 'stop'):
            if out_dir.exists(): shutil.rmtree(out_dir)
            return False

        vprint("    [YTD EXTRACTED] Saved {} texture(s) to folder: {}".format(ok, out_dir.name), SLOT_SAVED)
        return True
    except Exception as e:
        vprint("    [ERROR] YTD Extraction failed: {}".format(e), SLOT_ERR)
        return False

# --- DDS TO OTD BUILDER LOGIC (NOTHING TOOL) ---
REQUIRED_DLLS = ["xg.dll", "zlib.dll", "zlib1.dll"]

def process_otd_builder(filepath):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(script_dir, "texture_input")
    output_file = os.path.join(script_dir, "texture.otd")
    ragebuilder = os.path.join(script_dir, "ragebuilder.exe")
    lua_script = os.path.join(script_dir, "texture_builder.lua")

    os.makedirs(input_dir, exist_ok=True)

    if filepath and os.path.isfile(filepath):
        shutil.copy2(filepath, input_dir)
        vprint(f"    [INPUT] Copied {os.path.basename(filepath)} to texture_input/", SLOT_FILE)

    missing = []
    if not os.path.isfile(ragebuilder): missing.append("ragebuilder.exe")
    if not os.path.isfile(lua_script): missing.append("texture_builder.lua")
    for dll in REQUIRED_DLLS:
        if not os.path.isfile(os.path.join(script_dir, dll)): missing.append(dll)

    if missing:
        vprint("    [ERROR] Missing OTD builder dependencies:", SLOT_ERR)
        for m in missing:
            vprint(f"      - {m}", SLOT_ERR)
        return False

    textures = []
    for ext in ("*.dds", "*.DDS", "*.png", "*.PNG"):
        textures += glob.glob(os.path.join(input_dir, ext))

    if not textures:
        vprint("    [WARN] No textures found in texture_input/", SLOT_WARN)
        return False

    try:
        if platform.system() == "Windows":
            os.system(f'"{ragebuilder}" "{lua_script}"')
        else:
            wine = shutil.which("wine") or shutil.which("wine64")
            if wine:
                os.system(f'{wine} "{ragebuilder}" "{lua_script}"')

        if os.path.isfile(output_file):
            size = os.path.getsize(output_file)
            vprint(f"    [SAVED] texture.otd created successfully ({size:,} bytes)", SLOT_SAVED)
            return True
        return False
    except Exception as e:
        vprint(f"    [ERROR] OTD Building failed: {e}", SLOT_ERR)
        return False

# --- CORE CONVERSION LOGIC FOR MODELS & EXTENDED TYPES ---
FILE_TYPES = {
    '.yft':  {'out': '.oft',  'patch': True,  'desc': 'Fragment model'},
    '.ydr':  {'out': '.odr',  'patch': True,  'desc': 'Drawable model'},
    '.ydd':  {'out': '.odd',  'patch': True,  'desc': 'Drawable dictionary'},
    '.ypt':  {'out': '.opt',  'patch': True,  'desc': 'Particle effect'},
    '.ybn':  {'out': '.obn',  'patch': True,  'desc': 'Collision bounds'},
    '.ybd':  {'out': '.obd',  'patch': True,  'desc': 'Bounds dictionary'},
    '.yld':  {'out': '.old',  'patch': True,  'desc': 'Cloth data'},
    '.yed':  {'out': '.oed',  'patch': True,  'desc': 'Expression dictionary'},
    '.yfd':  {'out': '.ofd',  'patch': True,  'desc': 'Frame filter dictionary'},
    '.ynd':  {'out': '.ond',  'patch': True,  'desc': 'Path nodes'},
    '.ynv':  {'out': '.onv',  'patch': True,  'desc': 'Navigation mesh'},
    '.yvr':  {'out': '.ovr',  'patch': True,  'desc': 'Vehicle records'},
    '.ywr':  {'out': '.owr',  'patch': True,  'desc': 'Waypoint recordings'},
    '.ypdb': {'out': '.opdb', 'patch': True,  'desc': 'Pose matching database'},
    '.ycd':  {'out': '.ocd',  'patch': False, 'desc': 'Animation clips'},
    '.ymap': {'out': '.omap', 'patch': False, 'desc': 'Map placement'},
    '.ytyp': {'out': '.otyp', 'patch': False, 'desc': 'Archetype definition'},
    '.ymt':  {'out': '.omt',  'patch': False, 'desc': 'Metadata file'},
    '.ymf':  {'out': '.omf',  'patch': False, 'desc': 'Manifest file'},
    '.ytd':  {'out': '.dds',  'patch': 'ytd', 'desc': 'Texture extractor (.ytd to .dds)'},
    '.dds':  {'out': '.otd',  'patch': 'otd', 'desc': 'NOTHING Tool: Texture builder (.dds to .otd)'},
}

REVERSE_TYPES = {cfg['out']: {'out': ext, 'patch': cfg['patch'], 'desc': cfg['desc']} for ext, cfg in FILE_TYPES.items() if cfg['patch'] is not False and cfg['patch'] not in ('ytd', 'otd')}
FILE_TYPES.update(REVERSE_TYPES)

SLOT_FILE  = 4
SLOT_SAVED = 2
SLOT_FIX   = 1
SLOT_OK    = 3
SLOT_WARN  = 0
SLOT_ERR   = 0
SLOT_SKIP  = 7

def decompress_rsc7(data):
    header     = data[:RSC7_HEADER_SIZE]
    compressed = data[RSC7_HEADER_SIZE:]
    try:
        decompressed = zlib.decompress(compressed, -15)
    except zlib.error as e:
        raise ValueError("Decompression failed: {}".format(e))
    return header, decompressed

def recompress_rsc7(header, decompressed):
    raw_deflate = zlib.compress(decompressed, level=9)[2:-4]
    return header + raw_deflate

def atomic_write(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(data)
        if tmp.stat().st_size != len(data):
            raise IOError("Output size verification failed")
        tmp.replace(path)
        return True
    finally:
        try:
            if tmp.exists(): tmp.unlink()
        except: pass

def record_failed_file(path, failed_folder):
    path = Path(path)
    if not path.is_file(): return
    try:
        failed_folder.mkdir(parents=True, exist_ok=True)
        target = failed_folder / path.name
        if target.exists():
            stem, suffix = path.stem, path.suffix
            n = 2
            while target.exists():
                target = failed_folder / f"{stem}_{n}{suffix}"
                n += 1
        shutil.copy2(path, target)
    except Exception as e:
        vprint(f"    [WARN] Could not archive failed file: {e}", SLOT_WARN)

def process_file(filepath, file_index=0, failed_folder=None):
    basename = os.path.basename(filepath)
    ext      = os.path.splitext(filepath)[1].lower()

    if ext not in FILE_TYPES:
        vprint("  ⏩ [SKIP] Unsupported Format ➔ {}".format(basename), SLOT_SKIP)
        return False

    config   = FILE_TYPES[ext]
    do_patch = config['patch']
    desc     = config['desc']

    vprint("  🎯 [TARGET] {} ➔ [{}]".format(basename, desc), SLOT_FILE)

    if do_patch == 'ytd':
        success = process_ytd_file(filepath)
        if not success and failed_folder: record_failed_file(filepath, failed_folder)
        return success
    if do_patch == 'otd':
        success = process_otd_builder(filepath)
        if not success and failed_folder: record_failed_file(filepath, failed_folder)
        return success

    out_ext  = config['out']
    out_path = os.path.splitext(filepath)[0] + out_ext

    if not do_patch:
        try:
            shutil.copy2(filepath, out_path)
            vprint("    💾 [SAVED SUCCESS] ➔ {}".format(os.path.basename(out_path)), SLOT_SAVED)
            return True
        except Exception as e:
            vprint("    ❌ [ERROR FAILED] ➔ {}".format(e), SLOT_ERR)
            if failed_folder: record_failed_file(filepath, failed_folder)
            return False

    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except Exception as e:
        vprint("    ❌ [READ ERROR] ➔ {}".format(e), SLOT_ERR)
        if failed_folder: record_failed_file(filepath, failed_folder)
        return False

    if data[:4] != RSC7_MAGIC:
        vprint("    ⚠️ [WARNING] Not RSC7 - Fast Renaming Only", SLOT_WARN)
        try:
            shutil.copy2(filepath, out_path)
            vprint("    💾 [SAVED SUCCESS] ➔ {}".format(os.path.basename(out_path)), SLOT_SAVED)
            return True
        except Exception as e:
            vprint("    ❌ [ERROR FAILED] ➔ {}".format(e), SLOT_ERR)
            if failed_folder: record_failed_file(filepath, failed_folder)
            return False

    try:
        header, decompressed = decompress_rsc7(data)
    except ValueError as e:
        vprint("    ❌ [DECOMPRESS ERROR] ➔ {}".format(e), SLOT_ERR)
        if failed_folder: record_failed_file(filepath, failed_folder)
        return False

    count = decompressed.count(GTAV1_LE)
    if count > 0:
        decompressed = decompressed.replace(GTAV1_LE, PS4_LE)
        vprint("    ⚡ [PATCHED] Replaced {}x GTAV1 ➔ PS4 Bytes!".format(count), SLOT_FIX)
    else:
        count_ps4 = decompressed.count(PS4_LE)
        if count_ps4 > 0:
            decompressed = decompressed.replace(PS4_LE, GTAV1_LE)
            vprint("    ⚡ [PATCHED] Replaced {}x PS4 ➔ GTAV1 Bytes!".format(count_ps4), SLOT_FIX)
        else:
            vprint("    ✨ [PERFECT] Already Optimized!", SLOT_OK)

    output = recompress_rsc7(header, decompressed)

    try:
        if atomic_write(out_path, output):
            vprint("    🎉 [SAVED] {} ({:,} Bytes)".format(os.path.basename(out_path), len(output)), SLOT_SAVED)
            return True
        else:
            raise IOError("Atomic write failed")
    except Exception as e:
        vprint("    ❌ [SAVE ERROR] ➔ {}".format(e), SLOT_ERR)
        if failed_folder: record_failed_file(filepath, failed_folder)
        return False

def run_vehicle_dlc_one_click(target_dir, failed_folder):
    vprint("\n🚀 [ONE-CLICK DLC/VEHICLE] Starting automated folder processing...", SLOT_OK)
    supported_exts = set(FILE_TYPES.keys())
    converted_count = 0
    
    for root, dirs, files in os.walk(target_dir):
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in supported_exts:
                filepath = os.path.join(root, file)
                if process_file(filepath, failed_folder=failed_folder):
                    converted_count += 1

    vprint(f"\n🎉 [ONE-CLICK COMPLETE] Successfully converted {converted_count} resource(s) inside folder!", SLOT_SAVED)

def collect_files(paths, failed_folder):
    files = []
    supported_exts = set(FILE_TYPES.keys())
    for path in paths:
        expanded = glob.glob(path)
        if not expanded:
            expanded = [path]
        for p in expanded:
            if os.path.isdir(p):
                print(f"\n📁 Detected directory input: {p}")
                choice = input("Do you want to run [1] Standard File Queue or [2] One-Click DLC/Vehicle Folder Scan? (1/2): ").strip()
                if choice == "2":
                    run_vehicle_dlc_one_click(p, failed_folder)
                    sys.exit(0)
                
                for root, dirs, filenames in os.walk(p):
                    for fname in filenames:
                        if os.path.splitext(fname)[1].lower() in supported_exts:
                            files.append(os.path.join(root, fname))
            elif os.path.isfile(p):
                files.append(p)
            else:
                vprint("⚠️ [NOT FOUND] ➔ {}".format(p), SLOT_WARN)
    return files

def _fmt_elapsed(seconds):
    if seconds < 60:
        return "{:.3f}s".format(seconds)
    m = int(seconds // 60)
    s = seconds % 60
    return "{}m {:.3f}s".format(m, s)

def main():
    if sys.platform == 'win32':
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            os.system("")
        except Exception:
            pass

    print_header()

    rdiv('─', 26, slot=5)
    vprint("   🚀 STATUS: ENGINE ONLINE • NOTHING TOOL SUITE (MODELS + YTD + DDS-TO-OTD + DLC)", slot=6)
    rdiv('─', 26, slot=5)
    vprint("   🎨 SUPPORTED FORMATS & FEATURES MATRIX:", slot=3)
    vprint("    🖥️ .yft/.oft  [Fragment model]", slot=4)
    vprint("    🖥️ .ydr/.odr  [Drawable model]", slot=4)
    vprint("    🖥️ .ydd/.odd  [Drawable dictionary]", slot=4)
    vprint("    🖥️ .ypt/.opt  [Particle effect]", slot=4)
    vprint("    🖥️ .ybn/.obn  [Collision bounds]", slot=4)
    vprint("    🖥️ .ybd/.obd  [Bounds dictionary]", slot=4)
    vprint("    🖥️ .yld/.old  [Cloth data]", slot=4)
    vprint("    🖥️ .yed/.oed  [Expression dictionary]", slot=4)
    vprint("    🖥️ .yfd/.ofd  [Frame filter dictionary]", slot=4)
    vprint("    🖥️ .ynd/.ond  [Path nodes]", slot=4)
    vprint("    🖥️ .ynv/.onv  [Navigation mesh]", slot=4)
    vprint("    🖥️ .yvr/.ovr  [Vehicle records]", slot=4)
    vprint("    🖥️ .ywr/.owr  [Waypoint recordings]", slot=4)
    vprint("    🖥️ .ypdb/.opdb [Pose matching database]", slot=4)
    vprint("    🖥️ .ycd/.ocd  [Animation clips]", slot=4)
    vprint("    🖥️ .ymap/.omap [Map placement]", slot=4)
    vprint("    🖥️ .ytyp/.otyp [Archetype definition]", slot=4)
    vprint("    🖥️ .ymt/.omt  [Metadata file]", slot=4)
    vprint("    🖥️ .ymf/.omf  [Manifest file]", slot=4)
    vprint("    🖥️ .ytd  ➔ 🎮 .dds   [Texture extractor]", slot=4)
    vprint("    🖥️ .dds  ➔ 🎮 .otd   [NOTHING Tool: Texture builder]", slot=4)
    vprint("    🚀 FOLDER ➔ 🎮 DLC CARS  [One-Click DLC Convert / Folder Scan]", slot=2)
    rdiv('─', 26, slot=5)
    print()

    script_dir = Path(__file__).resolve().parent
    failed_folder = script_dir / "Conversion failed ❌"

    if len(sys.argv) < 2:
        user_input = input(f"{YELLOW}Enter folder/file path(s) (space or comma separated), or drag & drop:{RESET} ")
        if user_input.strip():
            import shlex
            try:
                args = shlex.split(user_input)
            except Exception:
                args = [user_input.strip()]
        else:
            vprint("❌ [FATAL] No input files specified! Pass model, .ytd, .dds or a DLC folder.", SLOT_ERR)
            sys.exit(1)
    else:
        args = sys.argv[1:]

    files = collect_files(args, failed_folder)

    if not files:
        sys.exit(0)

    vprint("📦 Target Queue: Loaded {} item(s) for processing!".format(len(files)), slot=6)
    print()
    rdiv('─', 26, slot=5)

    start_time = time.perf_counter()
    success = failed = 0

    for idx, filepath in enumerate(files):
        if process_file(filepath, file_index=idx, failed_folder=failed_folder):
            success += 1
        else:
            failed += 1
        rdiv('─', 35, slot=(idx + 2) % 8)

    elapsed_str = _fmt_elapsed(time.perf_counter() - start_time)

    print()
    rdiv('─', 26, slot=3)
    vprint("  🎉 BATCH COMPLETE! Processed: 🟢 {}, Failed: 🔴 {}".format(success, failed), slot=2)
    vprint("  ⏱️ Total Execution Time: {}".format(elapsed_str), slot=1)
    rdiv('─', 26, slot=3)

if __name__ == "__main__":
    main()