#!/usr/bin/env python3
"""Extract and apply the PES 2018 1.05 XEXP from its STFS title-update package."""
import hashlib
import pathlib
import struct
import subprocess
import sys

PACKAGE, BASE_XEX, OUTPUT_XEX, PATCHER = map(pathlib.Path, sys.argv[1:5])
BLOCK = 0x1000
PER_TABLE = 0xAA
PER_LEVEL1 = 0x70E4

def fail(message):
    raise SystemExit("PES 1.05 update: " + message)

data = PACKAGE.read_bytes()
if len(data) < 0xC000 or data[:4] not in (b"LIVE", b"PIRS"):
    fail("title update is not a valid Xbox 360 STFS package")
content_type = struct.unpack_from(">I", data, 0x344)[0]
if content_type != 0x000B0000:
    fail(f"package content type is not a Title Update (0x{content_type:08X})")
package_title_id = struct.unpack_from(">I", data, 0x360)[0]
if package_title_id != 0x4A3007D3:
    fail(f"package Title ID is not PES 2018 Europe (0x{package_title_id:08X})")
if ((struct.unpack_from(">I", data, 0x340)[0] + 0xFFF) & 0xF000) >> 12 != 0xB:
    fail("unsupported STFS layout")

def block_offset(block):
    tables = (block // PER_TABLE + 1 if block >= PER_TABLE else 0)
    tables += (block // PER_LEVEL1 + 1 if block >= PER_LEVEL1 else 0)
    return 0xC000 + (block + tables) * BLOCK

def read_block(block):
    if block < 0 or block > 0xFFFFFF:
        fail("STFS block index out of range")
    at = block_offset(block)
    if at + BLOCK > len(data):
        fail("STFS data block is truncated")
    raw = data[at:at + BLOCK]
    table_at = block_offset(block - block % PER_TABLE) - BLOCK + (block % PER_TABLE) * 0x18
    if table_at + 0x18 > len(data):
        fail("STFS hash table is truncated")
    expected = data[table_at:table_at + 20]
    if hashlib.sha1(raw).digest() != expected:
        fail(f"STFS block {block} failed SHA-1 validation")
    return raw

def read_chain(start, count, size):
    out = bytearray()
    block = start
    seen = set()
    for index in range(count):
        if block in seen:
            fail("STFS file block chain loops")
        seen.add(block)
        out.extend(read_block(block))
        if index + 1 < count:
            table_at = block_offset(block - block % PER_TABLE) - BLOCK + (block % PER_TABLE) * 0x18
            block = int.from_bytes(data[table_at + 0x15:table_at + 0x18], "big")
            if block == 0xFFFFFF:
                fail("STFS file block chain ends early")
    if len(out) < size:
        fail("STFS file is shorter than its directory entry")
    return bytes(out[:size])

table_blocks = int.from_bytes(data[0x37C:0x37E], "little")
table_start = int.from_bytes(data[0x37E:0x381], "little")
table = read_chain(table_start, table_blocks, table_blocks * BLOCK)
patch = None
for at in range(0, len(table) - 0x3F, 0x40):
    if table[at] == 0:
        break
    flags = table[at + 0x28]
    if flags & 0x80:
        continue
    name_len = flags & 0x3F
    name = table[at:at + name_len].decode("ascii", "strict")
    if name.lower() != "default.xexp":
        continue
    blocks = int.from_bytes(table[at + 0x29:at + 0x2C], "little")
    start = int.from_bytes(table[at + 0x2F:at + 0x32], "little")
    size = int.from_bytes(table[at + 0x34:at + 0x38], "big")
    patch = read_chain(start, blocks, size)
    break
if not patch or patch[:4] != b"XEX2":
    fail("package does not contain a valid default.xexp")
if not BASE_XEX.is_file() or BASE_XEX.read_bytes()[:4] != b"XEX2":
    fail("base default.xex is missing or invalid")

def xex_title_id(blob, label):
    if len(blob) < 0x18 or blob[:4] != b"XEX2":
        fail(f"{label} is not a valid XEX2 executable")
    count = struct.unpack_from(">I", blob, 0x14)[0]
    if 0x18 + count * 8 > len(blob):
        fail(f"{label} has a malformed XEX header")
    exec_info = None
    for i in range(count):
        key, value = struct.unpack_from(">II", blob, 0x18 + i * 8)
        if key == 0x00040006:
            exec_info = value
            break
    if exec_info is None or exec_info + 24 > len(blob):
        fail(f"{label} has no valid execution information")
    return struct.unpack_from(">I", blob, exec_info + 12)[0]

base_title_id = xex_title_id(BASE_XEX.read_bytes(), "base default.xex")
if base_title_id != package_title_id:
    fail(f"base XEX Title ID {base_title_id:08X} does not match package {package_title_id:08X}")

tmp_patch = OUTPUT_XEX.with_suffix(".xexp")
tmp_patch.write_bytes(patch)
result = subprocess.run([str(PATCHER), str(BASE_XEX), str(tmp_patch), str(OUTPUT_XEX)], text=True)
tmp_patch.unlink(missing_ok=True)
if result.returncode != 0:
    OUTPUT_XEX.unlink(missing_ok=True)
    fail("XEXP patcher rejected the base executable; update was not applied")
out = OUTPUT_XEX.read_bytes()
if out[:4] != b"XEX2" or len(out) < 0x18:
    fail("patched output is not a valid XEX2 executable")
count = struct.unpack_from(">I", out, 0x14)[0]
if 0x18 + count * 8 > len(out):
    fail("patched XEX header is malformed")
exec_info = None
for i in range(count):
    key, value = struct.unpack_from(">II", out, 0x18 + i * 8)
    if key == 0x00040006:
        exec_info = value
        break
if exec_info is None or exec_info + 24 > len(out):
    fail("patched XEX has no valid execution information")
version, title_id = struct.unpack_from(">II", out, exec_info + 4)[0], struct.unpack_from(">I", out, exec_info + 12)[0]
if title_id != 0x4A3007D3:
    fail(f"patched executable is not PES 2018 (title ID {title_id:08X})")
print(f"PES 1.05 XEXP applied: {len(out)} bytes; XEX version {version}; SHA-256 {hashlib.sha256(out).hexdigest()}")
