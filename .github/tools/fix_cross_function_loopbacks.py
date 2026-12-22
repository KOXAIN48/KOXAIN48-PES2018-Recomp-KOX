#!/usr/bin/env python3
"""Repair XenonRecomp's mid-loop secondary entry for PES 2018 1.05.

XenonRecomp emits sub_831E9328 as a second entry into the tail of the
loop that starts at 0x831E92CC in sub_831E9228. Its bdnz back-edge then
references a label in another C++ function. Duplicate that loop body into
the secondary entry and retarget only that back-edge. PPC register state is
shared through ctx, so the copied instructions preserve the guest semantics.
"""
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: fix_cross_function_loopbacks.py <ppc-directory>")

root = Path(sys.argv[1])
label = "loc_831E92CC"
source_func = "sub_831E9220"
target_func = "sub_831E9328"
external_branch = f"if (ctx.ctr.u32 != 0) goto {label};"
local_label = "loc_831E9328_loopback_831E92CC"
local_branch = f"if (ctx.ctr.u32 != 0) goto {local_label};"
func_re = re.compile(r"(?m)^PPC_FUNC_IMPL\(__imp__(sub_[0-9A-Fa-f]+)\) \{")

matches = []
for path in root.glob("ppc_recomp.*.cpp"):
    text = path.read_text(encoding="utf-8")
    starts = list(func_re.finditer(text))
    for i, start in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        chunk = text[start.start():end]
        if label + ":" in chunk or external_branch in chunk:
            matches.append((path, text, start, end, chunk))

source_matches = [m for m in matches if m[2].group(1) == source_func and label + ":" in m[4]]
target_matches = [m for m in matches if m[2].group(1) == target_func and external_branch in m[4]]
if len(source_matches) != 1 or len(target_matches) != 1:
    raise SystemExit(
        f"Expected one source and one target function; found "
        f"{len(source_matches)} source, {len(target_matches)} target"
    )

src_path, src_text, src_start, src_end, src_chunk = source_matches[0]
dst_path, dst_text, dst_start, dst_end, dst_chunk = target_matches[0]
if src_path != dst_path:
    raise SystemExit("Source and target functions unexpectedly reside in different generated files")
if dst_chunk.count(external_branch) != 1:
    raise SystemExit("Expected exactly one cross-function loop branch in target function")
if local_label + ":" in dst_chunk:
    raise SystemExit("Local loop label already exists; refusing duplicate patch")

label_pos = src_chunk.find(label + ":")
branch_pos = src_chunk.find(external_branch, label_pos)
if label_pos < 0 or branch_pos < 0:
    raise SystemExit("Could not locate complete loop body")
block_end = branch_pos + len(external_branch)
loop_block = src_chunk[label_pos:block_end]
if loop_block.count(external_branch) != 1:
    raise SystemExit("Loop block does not contain exactly one self back-edge")
loop_block = loop_block.replace(label + ":", local_label + ":", 1)
loop_block = loop_block.replace(external_branch, local_branch, 1)

declaration = "PPC_FUNC_PROLOGUE();\n\tuint32_t ea{};"
if dst_chunk.count(declaration) != 1:
    raise SystemExit("Unexpected target function prologue; refusing to patch")
patched_chunk = dst_chunk.replace(
    declaration,
    declaration + "\n\t// Local copy of the 0x831E92CC loop body for this mid-loop entry.\n" +
    loop_block.replace("\n", "\n\t"),
    1,
)
patched_chunk = patched_chunk.replace(external_branch, local_branch, 1)
new_text = dst_text[:dst_start.start()] + patched_chunk + dst_text[dst_end:]
dst_path.write_text(new_text, encoding="utf-8")
print(f"Repaired {target_func}: duplicated {label} loop body locally in {dst_path}.")
