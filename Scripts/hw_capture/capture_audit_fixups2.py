#!/usr/bin/env python3
"""Mini-captura rapida audit_fixups2_20261226 para cerrar huecos de medicion.
96 kHz / 32f / estereo, --resume, sin SysEx. No borra datos."""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path
from typing import Any
from system1m_recipes import cc_list

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
OUT = ROOT / "hw_captures" / "audit_fixups2_20261226"
CLI = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\ABDAudioLab_Cli_artefacts\Release\ABDAudioLab_Cli.exe")

def take(tid: str, mode: str, ov: dict[int, int], dur: float, note_off: float, start: float = 0.02,
         midi_note: int = 36, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    t: dict[str, Any] = {"id": tid, "mode": mode, "midiNote": midi_note, "velocity": 100,
                         "durSec": dur, "noteOffSec": note_off, "startSec": start, "midiCc": cc_list(ov)}
    if extra:
        t.update(extra)
    return t

def build_parts() -> dict[str, list[dict[str, Any]]]:
    parts: dict[str, list[dict[str, Any]]] = {}
    # 1) B03 Amp Env largo sin truncar
    p: list[dict[str, Any]] = []
    PTS = [0, 16, 32, 48, 64, 80, 96, 112, 127]
    for a in PTS:
        long = a >= 96
        p.append(take(f"f2_amp_attack_{a}", "envelope", {89: a, 90: 0, 96: 127, 97: 10},
                      10.5 if long else 3.0, 10.0 if long else 2.5))
    for d in PTS:
        long = d >= 96
        p.append(take(f"f2_amp_decay_{d}", "envelope", {89: 0, 90: d, 96: 0, 97: 10},
                      10.5 if long else 3.0, 10.0 if long else 2.5))
    for r in PTS:
        long = r >= 96
        p.append(take(f"f2_amp_release_{r}", "envelope", {89: 0, 90: 0, 96: 127, 97: r},
                      10.6 if long else 3.0, 0.4))
    parts["p1_amp"] = p

    # 2) B23 Filter Env sobre auto-oscilacion
    p = []
    base_sos = {16: 0, 17: 0, 18: 0, 19: 0, 9: 127, 115: 0, 81: 127, 82: 64, 79: 0}
    for a in (0, 32, 64, 96, 127):
        long = a >= 96
        ov = dict(base_sos); ov.update({3: 32, 83: a, 84: 127, 85: 127, 86: 20})
        p.append(take(f"f2_fenv_cut32_attack_{a}", "pitch", ov, 9.5 if long else 2.5, 9.0 if long else 2.0))
    for d in (0, 32, 64, 96, 127):
        long = d >= 96
        ov = dict(base_sos); ov.update({3: 32, 83: 0, 84: d, 85: 0, 86: 20})
        p.append(take(f"f2_fenv_cut32_decay_{d}", "pitch", ov, 9.5 if long else 2.5, 9.0 if long else 2.0))
    for r in (0, 32, 64, 96, 127):
        long = r >= 96
        ov = dict(base_sos); ov.update({3: 32, 83: 0, 84: 64, 85: 127, 86: r})
        p.append(take(f"f2_fenv_cut32_release_{r}", "pitch", ov, 9.5 if long else 2.6, 0.4))
    for fe in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        ov = dict(base_sos); ov.update({3: 64, 81: fe, 83: 0, 84: 64, 85: 0, 86: 20})
        p.append(take(f"f2_fenv_cut64_depth_{fe}", "pitch", ov, 2.5, 2.0))
    parts["p2_fenv"] = p

    # 3) B09/B10 Delay y Reverb con pluck ultracorto 50 ms
    p = []
    pluck = {3: 127, 9: 0, 46: 0, 16: 84, 17: 0, 18: 0, 19: 0, 89: 0, 90: 20, 96: 0, 97: 10,
             69: 64, 12: 0, 79: 0, 115: 0, 91: 0, 94: 0, 13: 64, 92: 64, 118: 0}
    for v in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        ov = dict(pluck); ov.update({94: 127, 13: v, 91: 0})
        p.append(take(f"f2_delay_time_{v}", "delay", ov, 5.2, 0.05, 0.02))
    for lv in (32, 64, 96, 127):
        ov = dict(pluck); ov.update({94: lv, 13: 64, 91: 0})
        p.append(take(f"f2_delay_level_{lv}", "delay", ov, 5.2, 0.05, 0.02))
    # Reverb Time: el contrato/registry no expone CC para reverb_type/time; se prueba CC92 como hipotesis.
    for v in (0, 32, 64, 96, 127):
        ov = dict(pluck); ov.update({94: 0, 91: 127, 92: v})
        p.append(take(f"f2_reverb_time_cc92_{v}", "reverb", ov, 5.2, 0.05, 0.02))
    for lv in (32, 64, 96, 127):
        ov = dict(pluck); ov.update({94: 0, 91: lv, 92: 64})
        p.append(take(f"f2_reverb_level_{lv}", "reverb", ov, 5.2, 0.05, 0.02))
    parts["p3_fx"] = p

    # 4) B13 Cross-Mod por ratios + B22 Extended waves
    p = []
    nom = {"nominalHz": 261.625565}
    # ratios osc2: 16' (CC62=51 => x0.5), 8' (76 => x1), 4' (102 => x2); fine +100c (CC56=127). +7 st no tiene CC (osc2_coarse cc=-1)
    for rname, rval in (("16ft", 51), ("8ft", 76), ("4ft", 102), ("fine100c", 76)):
        for x in (0, 32, 64, 96, 127):
            ov = {52: x, 17: 0, 62: rval, 56: 127 if rname == "fine100c" else 64}
            p.append(take(f"f2_xmod_{rname}_{x}", "osc_character", ov, 0.9, 0.65, 0.08, extra=nom))
    for w in (0, 25, 51, 76, 102, 120, 127):
        for col in (0, 64, 127):
            ov = {105: 127, 46: w, 50: col}
            p.append(take(f"f2_ext_wave_{w}_col_{col}", "osc_character", ov, 0.8, 0.6, 0.08, extra=nom))
    parts["p4_osc"] = p

    # 5) B05 Portamento Mono/Poly/Unison x Legato x CC5 x patron + B19 Pitch Env
    p = []
    # voice_mode: 0=Mono, 64=Unison, 127=Poly (segun GOLDEN/CddBridge; se verifica en analisis)
    for vm_name, vm_val in (("m0", 0), ("u64", 64), ("p127", 127)):
        for leg in (0, 127):
            for pt in (64, 127):
                ev_over = [
                    {"tSec": 0.05, "type": "noteOn", "note": 36, "velocity": 100},
                    {"tSec": 0.55, "type": "noteOn", "note": 48, "velocity": 100},
                    {"tSec": 0.58, "type": "noteOff", "note": 36, "velocity": 0},
                    {"tSec": 3.50, "type": "noteOff", "note": 48, "velocity": 0},
                ]
                ev_sep = [
                    {"tSec": 0.05, "type": "noteOn", "note": 36, "velocity": 100},
                    {"tSec": 0.45, "type": "noteOff", "note": 36, "velocity": 0},
                    {"tSec": 0.58, "type": "noteOn", "note": 48, "velocity": 100},
                    {"tSec": 3.50, "type": "noteOff", "note": 48, "velocity": 0},
                ]
                base = {119: vm_val, 116: leg, 5: pt, 3: 127, 9: 0, 46: 0, 16: 84, 79: 0, 115: 0}
                p.append(take(f"f2_porta_{vm_name}_leg{leg}_cc5_{pt}_over", "glide_tracking", base, 3.8, 3.5, 0.02, extra={"midiEvents": ev_over}))
                p.append(take(f"f2_porta_{vm_name}_leg{leg}_cc5_{pt}_sep", "glide_tracking", base, 3.8, 3.5, 0.02, extra={"midiEvents": ev_sep}))
    for dep in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        p.append(take(f"f2_penv_depth_{dep}", "pitch", {22: dep, 23: 0, 24: 48, 119: 0}, 3.0, 2.5, 0.02))
    parts["p5_porta_penv"] = p

    # 6) B18 Auto-oscilacion fina en graves
    p = []
    for c in (0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 48):
        ov = {16: 0, 17: 0, 18: 0, 19: 0, 3: c, 9: 127, 115: 0, 82: 64, 81: 64, 79: 0}
        p.append(take(f"f2_selfosc_low_{c}", "pitch", ov, 1.4, 1.0, 0.08))
    parts["p6_selfosc"] = p
    return parts

def run_cli(args: list[str]) -> dict[str, Any]:
    proc = subprocess.run([str(CLI), *args], capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        raise RuntimeError(proc.stderr + proc.stdout)
    return json.loads(proc.stdout) if proc.stdout.strip() else {}

def run_part(name: str, takes: list[dict[str, Any]]) -> dict[str, Any]:
    recipe = {"device": "IN (SYSTEM-1m)", "outDevice": "OUT (SYSTEM-1m)", "midiOut": "SYSTEM-1m",
              "midiCh": 1, "sr": 96000, "bits": 32, "channels": 2, "settleMs": 100,
              "skipPreflight": True, "probeIdentity": False, "resume": True, "takes": takes}
    rp = OUT / f"recipe_{name}.json"
    rp.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
    print(f"[{name}] start {len(takes)} takes", flush=True)
    res = run_cli(["capture-campaign", "--recipe", str(rp), "--out-dir", str(OUT), "--resume", "--format", "json"])
    hw = res.get("hw", {})
    errs = [t for t in hw.get("takes", []) if t.get("valid") is False or t.get("error")]
    print(f"[{name}] done takeCount={hw.get('takeCount')} errors={hw.get('errorCount')} bad={len(errs)}", flush=True)
    return res

def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--parts", nargs="*", default=None); ap.add_argument("--skip-final", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    parts = build_parts()
    names = args.parts or list(parts.keys())
    for n in names:
        run_part(n, parts[n])
    if not args.skip_final:
        all_takes = [t for ts in parts.values() for t in ts]
        run_part("all_merged", all_takes)
        cc_args: list[str] = []
        for it in cc_list():
            cc_args.extend(["--midi-cc", f"{it['cc']}={it['value']}"])
        run_cli(["record", "--device", "IN (SYSTEM-1m)", "--midi-out", "SYSTEM-1m", "--midi-ch", "1",
                 "--midi-pc", "0", "--dur-sec", "0.2", "--sr", "96000", "--channels", "2", "--bits", "32f",
                 "--settle-ms", "140", "--skip-preflight", *cc_args, "--out", str(OUT / "_hw_reset_init.wav"), "--format", "json"])
        print("[reset] init state restored", flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
