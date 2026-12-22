#!/usr/bin/env python3
"""Install verified PES105 PPC symbol aliases into the upstream build."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "upstream"
MAPPING = UPSTREAM / "ppc" / "ppc_func_mapping.cpp"
CMAKE = UPSTREAM / "CMakeLists.txt"
HEADER = UPSTREAM / "runtime" / "kox_symbol_aliases.h"

ALIASES = {
    "82417C38": "82427C38",
    "824164B8": "824264B8",
    "8242CCF8": "8243CCF8",
    "824198E0": "824298E0",
    "824170F8": "824270F8",
}

if not MAPPING.is_file():
    raise SystemExit(f"Generated mapping file missing: {MAPPING}")
mapping = MAPPING.read_text(encoding="utf-8")
for old, new in ALIASES.items():
    target = re.compile(rf"\{{\s*0x{new}\s*,\s*sub_{new}\s*\}}", re.I)
    if len(target.findall(mapping)) != 1:
        raise SystemExit(f"Expected exactly one generated mapping entry for sub_{new}")
    if re.search(rf"\bsub_{old}\b", mapping, re.I):
        raise SystemExit(f"Stale symbol sub_{old} unexpectedly exists in generated mapping")

lines = [
    "#pragma once",
    "// KOX PES 1.05 compatibility aliases; targets validated in ppc_func_mapping.cpp.",
]
for old, new in ALIASES.items():
    lines += [f"#define sub_{old} sub_{new}", f"#define __imp__sub_{old} __imp__sub_{new}"]
HEADER.parent.mkdir(parents=True, exist_ok=True)
HEADER.write_text("\n".join(lines) + "\n", encoding="utf-8")

cmake = CMAKE.read_text(encoding="utf-8")
ppc_anchor = 'target_compile_options(ppc_recomp PRIVATE -include "${CMAKE_SOURCE_DIR}/runtime/mmio_hook.h")'
ppc_add = ppc_anchor + '''
target_compile_options(ppc_recomp PRIVATE
    "SHELL:-include ${CMAKE_SOURCE_DIR}/runtime/kox_symbol_aliases.h")'''
if "runtime/kox_symbol_aliases.h" not in cmake:
    if cmake.count(ppc_anchor) != 1:
        raise SystemExit("Unexpected ppc_recomp compile-option anchor")
    cmake = cmake.replace(ppc_anchor, ppc_add, 1)

runtime_anchor = 'target_compile_options(pes17 PRIVATE $<$<COMPILE_LANGUAGE:CXX>:SHELL:-include cstdint>)'
runtime_add = runtime_anchor + '''
target_compile_options(pes17 PRIVATE
    $<$<COMPILE_LANGUAGE:CXX>:SHELL:-include ${CMAKE_SOURCE_DIR}/runtime/kox_symbol_aliases.h>)'''
if "SHELL:-include ${CMAKE_SOURCE_DIR}/runtime/kox_symbol_aliases.h" not in cmake:
    if cmake.count(runtime_anchor) != 1:
        raise SystemExit("Unexpected pes17 compile-option anchor")
    cmake = cmake.replace(runtime_anchor, runtime_add, 1)
CMAKE.write_text(cmake, encoding="utf-8")
print("Verified and installed 5 KOX PPC aliases:")
for old, new in ALIASES.items():
    print(f"  sub_{old} -> sub_{new}")
