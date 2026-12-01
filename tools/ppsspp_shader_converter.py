#!/usr/bin/env python3
"""Conservative PPSSPP GLSL ES fragment -> KOX Vulkan GLSL 450 converter."""
import argparse, re, zipfile
from pathlib import Path

HEADER = """#version 450
layout(location=0) in vec2 vTexCoord;
layout(location=0) out vec4 outColor;
layout(set=0,binding=0) uniform sampler2D uTexture;
layout(push_constant) uniform KoxPush {
 vec2 resolution; float time; float reserved; float parameters[16];
} kox;
#define sampler0 uTexture
#define v_texcoord0 vTexCoord
#define u_texelDelta (vec2(1.0)/max(kox.resolution,vec2(1.0)))
#define u_pixelDelta (vec2(1.0)/max(kox.resolution,vec2(1.0)))
#define u_time vec4(kox.time)
"""

def sections(data):
    out=[]; cur=None
    for line in data.decode("utf-8-sig","replace").replace("\r","").splitlines():
        s=line.strip()
        if not s or s.startswith(("#",";","//")): continue
        m=re.match(r"^\[(.+?)\]$",s)
        if m: cur={"section":m.group(1)}; out.append(cur); continue
        if cur and "=" in s:
            k,v=s.split("=",1); cur[k.strip().lower()]=v.strip()
    return out

def convert(source, vertex):
    s=source.decode("utf-8-sig","replace").replace("\r","")
    if not s.strip(): return None,"empty fragment"
    if re.search(r"\b(?:sampler[1-9]|gl_FragData|gl_FragDepth|imageStore|atomic\w*)\b",s):
        return None,"multiple samplers or unsupported output/image operation"
    if vertex:
        v=vertex.decode("utf-8-sig","replace")
        # Only accept conventional pass-through vertex programs.
        if re.search(r"varying\s+(?!vec2\s+v_texcoord0)",v) or re.search(r"v_texcoord\w+\s*=",v.replace("v_texcoord0 = a_texcoord0;","")):
            return None,"custom vertex coordinates/varyings need manual port"
    s=re.sub(r"^\s*#version[^\n]*\n","",s,flags=re.M)
    s=re.sub(r"^\s*precision\s+\w+\s+\w+\s*;\s*$","",s,flags=re.M)
    s=re.sub(r"^\s*#extension[^\n]*\n","",s,flags=re.M)
    controls=[]
    pattern=r"^\s*#\s*define\s+(\w+)\s+([-+]?(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(?://.*)?$"
    for m in list(re.finditer(pattern,s,re.M)):
        name,val=m.group(1),m.group(2)
        if re.search(r"^\s*#\s*(?:if|elif).*\b"+re.escape(name)+r"\b",s,re.M): continue
        if len(controls)>=16: continue
        idx=len(controls); controls.append((name,float(val)))
        s=s.replace(m.group(0),"")
        s=re.sub(r"\b"+re.escape(name)+r"\b",f"kox.parameters[{idx}]",s)
    s=s.replace("texture2D(","texture(").replace("gl_FragColor","outColor")
    s=re.sub(r"^\s*uniform\s+sampler2D\s+sampler0\s*;\s*$","",s,flags=re.M)
    s=re.sub(r"^\s*uniform\s+vec4\s+u_time\s*;\s*$","",s,flags=re.M)
    s=re.sub(r"^\s*uniform\s+vec2\s+u_(?:texelDelta|pixelDelta)\s*;\s*$","",s,flags=re.M)
    s=re.sub(r"^\s*varying\s+vec2\s+v_texcoord0\s*;\s*$","",s,flags=re.M)
    if re.search(r"\b(?:uniform|varying|attribute)\b",s): return None,"custom uniforms/varyings"
    if re.search(r"\btexture2D\s*\(",s): return None,"unsupported texture sampler"
    ini=["[Shader]","Name=Converted PPSSPP shader","Fragment=fragment.glsl",""]
    if controls:
        ini += ["[Parameters]"]
        for n,v in controls:
            lo=min(0.0,v*2.0); hi=max(4.0,v*2.0,v+1.0)
            ini.append(f"{n}={v:g},{lo:g},{hi:g},0.01")
    return HEADER+s+"\n","\n".join(ini)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("input"); p.add_argument("output")
    a=p.parse_args(); root=Path(a.output); root.mkdir(parents=True,exist_ok=True)
    report=[]; used=set(); jobs=[]
    with zipfile.ZipFile(a.input) as z:
        names=set(z.namelist())
        for ini in names:
            if not ini.lower().endswith(".ini") or "defaultshaders.ini" in ini.lower(): continue
            for sec in sections(z.read(ini)):
                f=sec.get("fragment"); v=sec.get("vertex")
                fp=str(Path(ini).parent/f) if f else ""
                vp=str(Path(ini).parent/v) if v else ""
                if fp in names: jobs.append((sec.get("name",sec["section"]),fp,vp if vp in names else None))
        referenced={j[1] for j in jobs}
        for n in names:
            if n.lower().endswith(".fsh") and n not in referenced: jobs.append((Path(n).stem,n,None))
        for title,frag,vert in jobs:
            stem=re.sub(r"[^A-Za-z0-9_-]+","_",Path(title).stem).strip("_")[:42] or "shader"
            ident=stem; i=2
            while ident.lower() in used: ident=f"{stem}_{i}"; i+=1
            used.add(ident.lower())
            glsl,ini=convert(z.read(frag),z.read(vert) if vert else None)
            if glsl is None: report.append(f"SKIP | {title} | {frag} | {ini}"); continue
            d=root/ident; d.mkdir(exist_ok=True)
            (d/"fragment.glsl").write_text(glsl,encoding="utf-8")
            (d/"shader.ini").write_text(ini.replace("Name=Converted PPSSPP shader",f"Name={title}"),encoding="utf-8")
            report.append(f"OK | {title} | {frag}")
    (root/"conversion-report.txt").write_text("\n".join(report)+"\n",encoding="utf-8")
    print(f"Converted {sum(x.startswith('OK') for x in report)}; skipped {sum(x.startswith('SKIP') for x in report)}")

if __name__=="__main__": main()
