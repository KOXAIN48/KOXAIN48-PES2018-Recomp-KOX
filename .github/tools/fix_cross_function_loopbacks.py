#!/usr/bin/env python3
"""Repair XenonRecomp cross-function PPC loop back-edges in PES 2018 1.05.

Some secondary function entries are emitted in separate C++ functions while
their loop back-edge still targets a label owned by the primary entry.
Duplicate the corresponding loop body into the secondary entry and retarget
its back-edge locally. PPC state remains in ctx, preserving guest semantics.
"""
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: fix_cross_function_loopbacks.py <ppc-directory>")

root = Path(sys.argv[1])
func_re = re.compile(r"(?m)^PPC_FUNC_IMPL\(__imp__(sub_[0-9A-Fa-f]+)\) \{")

# (primary function, secondary function, shared loop label)
REPAIRS = (
    ("sub_831E9220", "sub_831E9328", "loc_831E92CC"),
    ("sub_8394A120", "sub_8394A148", "loc_8394A134"),
    ("sub_8394A3E0", "sub_8394A400", "loc_8394A3F8"),
    ("sub_839F6CD0", "sub_839F6D08", "loc_839F6D00"),
)

def find_function(path, text, function):
    starts = list(func_re.finditer(text))
    found = []
    for i, start in enumerate(starts):
        if start.group(1) != function:
            continue
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        found.append((start, end, text[start.start():end]))
    if len(found) != 1:
        raise SystemExit(f"Expected one {function} in {path}; found {len(found)}")
    return found[0]

for source_func, target_func, label in REPAIRS:
    external_branch = f"if (ctx.ctr.u32 != 0) goto {label};"
    local_label = f"{target_func}_loopback_{label}"
    local_branch = f"if (ctx.ctr.u32 != 0) goto {local_label};"

    matches = []
    for path in root.glob("ppc_recomp.*.cpp"):
        text = path.read_text(encoding="utf-8")
        if source_func in text or target_func in text:
            matches.append((path, text))
    source_files = [(p, t) for p, t in matches if source_func in t]
    target_files = [(p, t) for p, t in matches if target_func in t]
    if len(source_files) != 1 or len(target_files) != 1:
        raise SystemExit(
            f"{label}: expected one source and target file; "
            f"found {len(source_files)} source, {len(target_files)} target"
        )
    src_path, src_text = source_files[0]
    dst_path, dst_text = target_files[0]
    if src_path != dst_path:
        raise SystemExit(f"{label}: source and target functions are in different files")

    src_start, src_end, src_chunk = find_function(src_path, src_text, source_func)
    dst_start, dst_end, dst_chunk = find_function(dst_path, dst_text, target_func)
    if local_label + ":" in dst_chunk:
        if external_branch not in dst_chunk:
            print(f"Already repaired {target_func} ({label}).")
            continue
        raise SystemExit(f"{label}: local label exists alongside external branch")
    if dst_chunk.count(external_branch) != 1:
        raise SystemExit(
            f"{label}: expected one external back-edge in {target_func}; "
            f"found {dst_chunk.count(external_branch)}"
        )

    label_pos = src_chunk.find(label + ":")
    branch_pos = src_chunk.find(external_branch, label_pos)
    if label_pos < 0 or branch_pos < 0:
        raise SystemExit(f"{label}: could not locate complete source loop body")
    block_end = branch_pos + len(external_branch)
    loop_block = src_chunk[label_pos:block_end]
    if loop_block.count(external_branch) != 1:
        raise SystemExit(f"{label}: source loop does not contain exactly one back-edge")
    loop_block = loop_block.replace(label + ":", local_label + ":", 1)
    loop_block = loop_block.replace(external_branch, local_branch, 1)

    prologue = "PPC_FUNC_PROLOGUE();"
    if dst_chunk.count(prologue) != 1:
        raise SystemExit(f"{target_func}: expected one PPC function prologue; found {dst_chunk.count(prologue)}")
    # The copied loop must see ea before its first use. XenonRecomp may
    # declare ea later in the target function, so hoist that declaration
    # immediately after the prologue instead of merely checking the next line.
    ea_decl = re.compile(r"(?m)^[ \\t]*uint32_t ea\\{\\};[ \\t]*(?:\\r?\\n|$)")
    ea_declarations = list(ea_decl.finditer(dst_chunk))
    if len(ea_declarations) > 1:
        raise SystemExit(
            f"{target_func}: expected at most one ea declaration; found {len(ea_declarations)}"
        )
    needs_ea = re.search(r"\\bea\\b", loop_block) is not None
    if ea_declarations:
        dst_without_ea = ea_decl.sub("", dst_chunk, count=1)
        ea_line = "\\n\\tuint32_t ea{};"
    elif needs_ea:
        dst_without_ea = dst_chunk
        ea_line = "\\n\\tuint32_t ea{};"
    else:
        dst_without_ea = dst_chunk
        ea_line = ""
    patched_chunk = dst_without_ea.replace(
        prologue,
        prologue + ea_line +
        "\\n\\t// Local copy of the " + label +
        " loop body for this secondary entry.\\n" +
        loop_block.replace("\\n", "\\n\\t"),
        1,
    )
    patched_chunk = patched_chunk.replace(external_branch, local_branch, 1)
    new_text = dst_text[:dst_start.start()] + patched_chunk + dst_text[dst_end:]
    dst_path.write_text(new_text, encoding="utf-8")
    print(f"Repaired {target_func}: copied {label} loop body locally in {dst_path}.")
