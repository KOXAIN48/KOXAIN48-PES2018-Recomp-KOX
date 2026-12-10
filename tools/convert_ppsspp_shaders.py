#!/usr/bin/env python3
"""Conservative PPSSPP mobile fragment -> KOX GLSL 450 converter.

Usage:
  python3 tools/convert_ppsspp_shaders.py input.zip output.zip

Only translates shaders whose fragment interface matches the KOX fullscreen UV
interface. Shaders requiring additional vertex varyings/uniforms are skipped,
never silently rewritten.
"""
import pathlib
import re
import sys
import zipfile


def convert(source: str):
    if not re.search(r"\\buniform\\s+sampler2D\\s+sampler0\\s*;", source):
        return None, "sampler/interface tidak didukung"
    if not re.search(r"\\bvarying\\s+vec2\\s+v_texcoord0\\s*;", source):
        return None, "butuh varying vertex yang belum dipetakan"
    if re.search(r"\\bvarying\\s+(?!vec2\\s+v_texcoord0\\b)", source):
        return None, "memerlukan input vertex tambahan"
    if re.search(r"\\buniform\\s+(?!sampler2D\\s+sampler0\\b)", source):
        return None, "memerlukan uniform tambahan"
    source = re.sub(r"(?s)#ifdef\\s+GL_ES.*?#endif\\s*", "", source)
    source = re.sub(r"(?m)^\\s*#version\\s+.*$\\n?", "", source)
    source = re.sub(r"\\buniform\\s+sampler2D\\s+sampler0\\s*;",
                    "layout(set = 0, binding = 0) uniform sampler2D uTexture;", source)
    source = re.sub(r"\\bvarying\\s+vec2\\s+v_texcoord0\\s*;",
                    "layout(location = 0) in vec2 vTexCoord;", source)
    source = re.sub(r"\\btexture2D\\s*\\(", "texture(", source)
    source = re.sub(r"\\bgl_FragColor\\b", "outColor", source)
    source = re.sub(r"\\bv_texcoord0\\b", "vTexCoord", source)
    source = re.sub(r"\\bsampler0\\b", "uTexture", source)
    if "outColor" not in source or "void main" not in source:
        return None, "output fragment tidak dikenali"
    return "#version 450\\nlayout(location = 0) out vec4 outColor;\\n" + source, None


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
            translated, reason = convert(archive.read(selected).decode("utf-8", "replace"))
            if reason:
                skipped.append((base, reason))
                continue
            prefix = f"SHADERS/{base}/"
            out.writestr(prefix + "fragment.glsl", translated)
            out.writestr(prefix + "shader.ini",
                f"[KOX_SHADER]\\nName={base}\\nVersion=450\\nFragment=fragment.glsl\\n"
                "TextureBinding=0\\nVertexInterface=KOX_FULLSCREEN_UV\\nSource=PPSSPP\\n")
            out.writestr(prefix + "README.txt",
                "Converted PPSSPP mobile fragment. Numeric #define values are preserved.\\n")
            converted.append(base)
        report = [f"Converted: {len(converted)}", f"Skipped: {len(skipped)}", "", "CONVERTED", *converted, "", "SKIPPED"]
        report.extend(f"{name}: {reason}" for name, reason in skipped)
        out.writestr("CONVERSION_REPORT.txt", "\\n".join(report) + "\\n")
    print(f"Converted {len(converted)} shader(s); skipped {len(skipped)} unsupported shader(s).")


if __name__ == "__main__":
    main()
