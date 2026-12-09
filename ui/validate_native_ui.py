#!/usr/bin/env python3
"""Static validation of the applied native Android UI overlay."""
import glob, os, re, sys
import xml.dom.minidom as M

if len(sys.argv) != 2:
    raise SystemExit("usage: validate_native_ui.py <upstream>/android/app/src/main")
root = sys.argv[1]
res, java = root + "/res", root + "/java"
errors = 0
def bad(*args):
    global errors
    errors += 1
    print("FAIL", *args)

xml_files = glob.glob(res + "/**/*.xml", recursive=True) + [root + "/AndroidManifest.xml"]
for f in xml_files:
    try: M.parse(f)
    except Exception as e: bad("malformed XML", f, e)

defs = {k:set() for k in ("string","color","style","dimen","bool","integer","array","drawable","layout","mipmap","xml")}
for f in glob.glob(res + "/values*/*.xml"):
    try: doc = M.parse(f)
    except Exception: continue
    for n in doc.getElementsByTagName("*"):
        t, name = n.tagName, n.getAttribute("name")
        if t in ("string","color","dimen","bool","integer"): defs[t].add(name)
        elif t == "style":
            defs["style"].add(name); defs["style"].add(name.replace(".","_"))
        elif t in ("string-array","integer-array","array"): defs["array"].add(name)
for kind, patterns in (("drawable",("drawable*",)),("layout",("layout*",)),("mipmap",("mipmap*",)),("xml",("xml",))):
    for pat in patterns:
        for f in glob.glob(res + "/" + pat + "/*"):
            defs[kind].add(os.path.splitext(os.path.basename(f))[0])
defs["drawable"] |= defs["color"]
refs = 0
for f in xml_files:
    try: content = open(f, encoding="utf-8").read()
    except Exception: continue
    for kind, name in re.findall(r"@(string|color|style|dimen|drawable|layout|mipmap|xml|bool|integer|array)/([\w.]+)", content):
        refs += 1
        if not (kind == "string" and name == "app_name") and name not in defs[kind] and name.replace(".","_") not in defs[kind]:
            bad("unresolved resource", f.replace(root,""), kind, name)

ids = set()
uses = set()
for f in glob.glob(res + "/**/*.xml", recursive=True):
    try: doc = M.parse(f)
    except Exception: continue
    for n in doc.getElementsByTagName("*"):
        val = n.getAttribute("android:id")
        if val.startswith(("@+id/","@id/")): ids.add(val.split("/",1)[1])
for f in glob.glob(java + "/**/*.kt", recursive=True):
    try: content = open(f, encoding="utf-8").read()
    except Exception: continue
    uses.update(re.findall(r"(?<![\w.])R\.id\.(\w+)", content))
for item in sorted(uses - ids): bad("R.id missing from XML resources", item)
print("XML files:", len(xml_files), "| resource refs:", refs, "| Kotlin R.id:", len(uses), "| defined IDs:", len(ids))
if errors: raise SystemExit("native UI validation failed: %d issue(s)" % errors)
print("native UI validation passed")
