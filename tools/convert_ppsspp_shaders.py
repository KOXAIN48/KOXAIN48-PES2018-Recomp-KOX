#!/usr/bin/env python3
"""Convert compatible PPSSPP GLSL ES fragment shaders to KOX GLSL 450.

This is a format converter only. It does not imply the Android Vulkan renderer
has an external post-processing pipeline enabled.
"""
import pathlib
import re
import sys
import zipfile


HEADER = """#version 450
layout(set = 0, binding = 0) uniform sampler2D uTexture;
layout(location = 0) out vec4 outColor;
layout(push_constant) uniform KoxPush {
    vec2 resolution;
    float time;
    float reserved;
    float parameters[16];
} kox;
#define v_texcoord0 (gl_FragCoord.xy / max(kox.resolution, vec2(1.0)))
"""


def convert(source):
    if not re.search(r"\buniform\s+sampler2D\s+sampler0\s*;", source):
        return None, [], "sampler0 tidak ditemukan"
    varying_names = set(re.findall(
        r"(?m)^\s*varying\s+\w+\s+(\w+)\s*;", source))
    if varying_names - {"v_texcoord0"}:
        return None, [], "varying tambahan belum didukung: " + ", ".join(sorted(varying_names - {"v_texcoord0"}))
    if not re.search(r"\bvarying\s+vec2\s+v_texcoord0\s*;", source):
        return None, [], "v_texcoord0 vec2 tidak ditemukan"
    uniforms = set(re.findall(r"(?m)^\s*uniform\s+\w+\s+(\w+)\s*;", source))
    if uniforms - {"sampler0"}:
        return None, [], "uniform tambahan belum didukung: " + ", ".join(sorted(uniforms - {"sampler0"}))

    params = []
    defines = []
    define_re = re.compile(
        r"(?m)^\s*#define\s+([A-Za-z_]\w*)\s+"
        r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*$")
    for m in define_re.finditer(source):
        name, default = m.group(1), m.group(2)
        if len(params) >= 16:
            return None, [], "lebih dari 16 parameter"
        try:
            value = float(default)
        except ValueError:
            continue
        # The source pack has no min/max metadata for these constants.
        # Keep the source value fixed rather than inventing a tuning range.
        params.append((name, default, default, default, "0.01"))
        defines.append((name, m.group(0), len(params) - 1))

    for name, line, index in defines:
        source = source.replace(line, "")
        source = re.sub(r"\b" + re.escape(name) + r"\b",
                        f"kox.parameters[{index}]", source)

    source = re.sub(r"(?s)#ifdef\s+GL_ES.*?#endif\s*", "", source)
    source = re.sub(r"(?m)^\s*#version\s+.*$\n?", "", source)
    source = re.sub(r"(?m)^\s*precision\s+\w+\s+\w+\s*;\s*$\n?", "", source)
    source = re.sub(r"\buniform\s+sampler2D\s+sampler0\s*;", "", source)
    source = re.sub(r"\bvarying\s+vec2\s+v_texcoord0\s*;", "", source)
    source = re.sub(r"\btexture2D\s*\(", "texture(", source)
    source = re.sub(r"\bgl_FragColor\b", "outColor", source)
    source = re.sub(r"\bsampler0\b", "uTexture", source)
    if "outColor" not in source or not re.search(r"\bvoid\s+main\s*\(", source):
        return None, [], "main/output fragment tidak dikenali"
    return HEADER + source, params, None


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: convert_ppsspp_shaders.py input.zip output.zip")
    source_zip, output_zip = map(pathlib.Path, sys.argv[1:])
    converted, skipped = [], []
    with zipfile.ZipFile(source_zip) as archive, zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as out:
        names = set(archive.namelist())
        for ini_path in sorted(n for n in names if n.lower().endswith(".ini")):
            ini = archive.read(ini_path).decode("utf-8", "replace")
            base = pathlib.PurePosixPath(ini_path).stem
            match = re.search(r"(?im)^\s*Fragment\s*=\s*(.+?)\s*$", ini)
            if not match:
                skipped.append((base, "INI tidak memiliki Fragment"))
                continue
            fragment = pathlib.PurePosixPath(ini_path).parent / match.group(1).strip()
            mobile = fragment.with_name(fragment.stem + "_mobile.fsh")
            selected = str(mobile) if str(mobile) in names else str(fragment)
            if selected not in names:
                skipped.append((base, "fragment tidak ditemukan"))
                continue
            translated, params, reason = convert(archive.read(selected).decode("utf-8", "replace"))
            if reason:
                skipped.append((base, reason))
                continue
            prefix = f"SHADERS/{base}/"
            out.writestr(prefix + "fragment.glsl", translated)
            ini_text = f"[Shader]\nName={base}\nFragment=fragment.glsl\n"
            if params:
                ini_text += "\n[Parameters]\n"
                ini_text += "".join(f"{n}={d},{lo},{hi},{step}\n" for n, d, lo, hi, step in params)
            out.writestr(prefix + "shader.ini", ini_text)
            out.writestr(prefix + "README.txt",
                "Converted from PPSSPP mobile fragment to KOX GLSL 450 ABI.\n"
                "Conversion does not prove external shader execution is enabled.\n")
            converted.append(base)
        report = [f"Converted: {len(converted)}", f"Skipped: {len(skipped)}", "", "CONVERTED", *converted, "", "SKIPPED"]
        report.extend(f"{name}: {reason}" for name, reason in skipped)
        out.writestr("CONVERSION_REPORT.txt", "\n".join(report) + "\n")
    print(f"Converted {len(converted)} shader(s); skipped {len(skipped)} unsupported shader(s).")


if __name__ == "__main__":
    main()
