from pathlib import Path
p = Path("upstream/build.sh")
s = p.read_text()
old = """    changed=0
    python3 tools/fixbounds.py config/pes_switch_tables.toml logs-recomp.txt --apply config/PES.toml >/dev/null || changed=1
    python3 tools/fix_ladders.py ppc --apply config/PES.toml >/dev/null 2>&1 || changed=1"""
new = """    before=$(sha256sum config/PES.toml | cut -d' ' -f1)
    fixbounds_rc=0
    python3 tools/fixbounds.py config/pes_switch_tables.toml logs-recomp.txt --apply config/PES.toml >/dev/null || fixbounds_rc=$?
    [ "$fixbounds_rc" = 0 ] || [ "$fixbounds_rc" = 2 ] || { echo "fixbounds failed: $fixbounds_rc"; exit "$fixbounds_rc"; }
    ladders_rc=0
    python3 tools/fix_ladders.py ppc --apply config/PES.toml >/dev/null 2>&1 || ladders_rc=$?
    [ "$ladders_rc" = 0 ] || [ "$ladders_rc" = 1 ] || { echo "fix_ladders failed: $ladders_rc"; exit "$ladders_rc"; }
    after=$(sha256sum config/PES.toml | cut -d' ' -f1)
    changed=0
    [ "$before" = "$after" ] || changed=1"""
if s.count(old) != 1:
    raise SystemExit("Expected original bounds-loop block exactly once; found " + str(s.count(old)))
p.write_text(s.replace(old, new, 1))
print("Patched XenonRecomp convergence detection in upstream/build.sh")
