#!/usr/bin/env python3
"""Recapture clipped/invalid audit takes at lower mixer gain into lvlfix/ (no deletions)."""

import json
import subprocess
from pathlib import Path

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
AUDIT = ROOT / "hw_captures" / "audit_fixups_20261226"
LVL = AUDIT / "lvlfix"
CLI = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\ABDAudioLab_Cli_artefacts\Release\ABDAudioLab_Cli.exe")


def run_cli(args):
    p = subprocess.run([str(CLI), *args], capture_output=True, text=True)
    if p.returncode not in (0, 1):
        raise RuntimeError(p.stderr + p.stdout)
    return json.loads(p.stdout) if p.stdout.strip() else {}


def main():
    LVL.mkdir(parents=True, exist_ok=True)
    recipe = json.loads((AUDIT / "recipe_all_merged.json").read_text(encoding="utf-8"))
    takes = {t["id"]: t for t in recipe["takes"]}
    # find clipped/invalid takes
    bad = []
    for f in AUDIT.glob("*.wav.meta.json"):
        m = json.loads(f.read_text(encoding="utf-8"))
        tid = f.name.replace(".wav.meta.json", "")
        if m.get("hasClipping") or m.get("peakDbfs", -200) > -0.1 or not m.get("valid"):
            bad.append(tid)
    bad = sorted(set(bad))
    print("bad takes", len(bad), bad)
    fixed_takes = []
    for tid in bad:
        t = dict(takes[tid])
        ccs = {int(x["cc"]): int(x["value"]) for x in t.get("midiCc", [])}
        is_preset = tid.startswith("fix_pc_") or tid.startswith("fix_G")
        if is_preset:
            # presets: scale cleanly via Expression (CC11) without changing timbre
            ccs[11] = 32
        else:
            if tid.startswith("fix_penv_"):
                ccs[119] = 0  # mono single voice for clean pitch-env measurement
            # lower oscillator/noise/sub mixer gains
            for c in (16, 17, 18, 19):
                if c in ccs and ccs[c] > 56:
                    ccs[c] = 56
        t["midiCc"] = [{"cc": k, "value": v} for k, v in sorted(ccs.items())]
        fixed_takes.append(t)
    rp = LVL / "recipe_lvlfix.json"
    rp.write_text(json.dumps({
        "device": "IN (SYSTEM-1m)", "outDevice": "OUT (SYSTEM-1m)", "midiOut": "SYSTEM-1m",
        "midiCh": 1, "sr": 96000, "bits": 32, "channels": 2, "settleMs": 100,
        "skipPreflight": True, "probeIdentity": False, "resume": True, "takes": fixed_takes,
    }, indent=2), encoding="utf-8")
    res = run_cli(["capture-campaign", "--recipe", str(rp), "--out-dir", str(LVL), "--resume", "--format", "json"])
    print("lvlfix done:", res.get("hw", {}).get("takeCount"), "errors", res.get("hw", {}).get("errorCount"))
    # report remaining clips
    rem = []
    for t in fixed_takes:
        mp = LVL / f"{t['id']}.wav.meta.json"
        if mp.exists():
            m = json.loads(mp.read_text(encoding="utf-8"))
            if m.get("hasClipping") or m.get("peakDbfs", -200) > -0.1 or not m.get("valid"):
                rem.append((t["id"], round(m.get("peakDbfs", 0), 2), m.get("hasClipping")))
    print("remaining clipped in lvlfix:", rem)


if __name__ == "__main__":
    main()
