#!/usr/bin/env python3
"""Convert compatible PPSSPP GLSL ES fragment shaders to the KOX post-shader ABI.

Usage: python3 tools/convert_ppsspp_shaders.py input.zip output.zip

The KOX runtime ABI is shader.ini [Shader]/[Parameters], GLSL 450,
uTexture at set 0 binding 0, and the KoxPush block used by the post shader.
Shaders needing extra vertex varyings/uniforms are deliberately reported as
unsupported until their coordinate semantics can be mapped correctly.
"""
import pathlib
import re
import sys
import zipfile


def convert(source: str):
    if not re.search(r"\\buniform\\s+sampler2D\\s+sampler0\\s*;", source):
        return None, "sampler0 tidak ditemukan"
    varyings = re.findall(r"(?m)^\\s*varying\\s+\\w+\\s+(\\w+)\\s*;", source)
    if set(varyings) - {"v_texcoord0"}:
        return None, "memerlukan pemetaan vertex tambahan: " + ", ".join(sorted(set(varyings) - {"v_texcoord0"}))
    if not re.search(r"(?m)^\\s*varying\\s+vec2\\s+v_texcoord0\\s*;", source):
        return None, "v_texcoord0 vec2 tidak ditemukan"
    uniforms = re.findall(r"(?m)^\\s*uniform\\s+\\w+\\s+(\\w+)\\s*;", source)
    if set(uniforms) - {"sampler0"}:
        return None, "memerlukan uniform tambahan: " + ", ".join(sorted(set(uniforms) - {"sampler0"}))

    # Preserve PPSSPP numeric #define controls as KOX runtime parameters.
    params = []
    defines = []
    pattern = re.compile(
        r"(?m)^\\s*#define\\s+([A-Za-z_]\\w*)\\s+"
        r"([-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][-+]?\\d+)?)"
        r"(?:\\s*//\\s*(.*))?\\s*$"
    )
    for match in pattern.finditer(source):
        name, default, comment = match.group(1), match.group(2), match.group(3) or ""
        # PPSSPP comments commonly encode min/max/step; retain those values.
        bounds = re.search(r"min:\\s*([-+\\d.]+).*max:\\s*([-+\\d.]+).*step:\\s*([-+\\d.]+)", comment, re.I)
        if bounds:
            minimum, maximum, step = bounds.groups()
        else:
            try:
                value = float(default)
            except ValueError:
                continue
            minimum, maximum, step = str(value), str(value), "0.01"
        index = len(params)
        params.append((name, default, minimum, maximum, step))
        defines.append((name, index, match.group(0)))

    for name, index, line in defines:
        source = source.replace(line, "")
        source = re.sub(r"\\b" + re.escape(name) + r"\\b", f"kox.parameters[{index}]", source)

    source = re.sub(r"(?s)#ifdef\\s+GL_ES.*?#endif\\s*", "", source)
    source = re.sub(r"(?m)^\\s*#version\\s+.*$\\n?", "", source)
    source = re.sub(r"(?m)^\\s*precision\\s+\\w+\\s+\\w+\\s*;\\s*$\\n?", "", source)
    source = re.sub(r"\\buniform\\s+sampler2D\\s+sampler0\\s*;", "", source)
    source = re.sub(r"\\bvarying\\s+vec2\\s+v_texcoord0\\s*;", "", source)
    source = re.sub(r"\\btexture2D\\s*\\(", "texture(", source)
    source = re.sub(r"\\bgl_FragColor\\b", "outColor", source)
    source = re.sub(r"\\bsampler0\\b", "uTexture", source)
    source = re.sub(r"\\bv_texcoord0\\b", "v_texcoord0", source)
    if "outColor" not in source or "void main" not in source:
        return None, "main/output fragment tidak dikenali"

    header = """#version 450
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
    if len(params) > 16:
        return None, "jumlah parameter melebihi 16 slot KOX"
    return header + source, params, None


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: convert_ppsspp_shaders.py input.zip output.zip")
    source_zip, output_zip = map(pathlib.Path, sys.argv[1:])
    converted, skipped = [], []
    with zipfile.ZipFile(source_zip) as archive, zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as out:
        names = set(archive.namelist())
        for ini_path in sorted(n for n in names if n.lower().endswith(".ini")):
            base = pathlib.PurePosixPath(ini_path).stem
            ini = archive.read(ini_path).decode("utf-8", "replace")
            match = re.search(r"(?im)^\\s*Fragment\\s*=\\s*(.+?)\\s*$", ini)
            if not match:
                skipped.append((base, "INI tidak memiliki Fragment"))
                continue
            fragment = pathlib.PurePosixPath(ini_path).parent / match.group(1).strip()
            mobile = fragment.with_name(fragment.stem + "_mobile.fsh")
            selected = str(mobile) if str(mobile) in names else str(fragment)
            if selected not in names:
                skipped.append((base, "fragment tidak ditemukan"))
                continue
            result = convert(archive.read(selected).decode("utf-8", "replace"))
            if result[2]:
                skipped.append((base, result[2]))
                continue
            translated, params, _ = result
            prefix = f"SHADERS/{base}/"
            out.writestr(prefix + "fragment.glsl", translated)
            shader_ini = f"[Shader]\\nName={base}\\nFragment=fragment.glsl\\n"
            if params:
                shader_ini += "\\n[Parameters]\\n"
                for name, default, minimum, maximum, step in params:
                    shader_ini += f"{name}={default},{minimum},{maximum},{step}\\n"
            out.writestr(prefix + "shader.ini", shader_ini)
            out.writestr(prefix + "README.txt",
                "PPSSPP mobile fragment converted to the KOX post-shader ABI.\\n"
                "Requires a KOX runtime with the KoxPush post-shader interface.\\n")
            converted.append(base)
        report = [f"Converted: {len(converted)}", f"Skipped: {len(skipped)}", "", "CONVERTED", *converted, "", "SKIPPED"]
        report.extend(f"{name}: {reason}" for name, reason in skipped)
        out.writestr("CONVERSION_REPORT.txt", "\\n".join(report) + "\\n")
    print(f"Converted {len(converted)} shader(s); skipped {len(skipped)} unsupported shader(s).")


if __name__ == "__main__":
    main()
