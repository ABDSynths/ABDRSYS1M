#!/usr/bin/env python3
"""Urgent hardware recapture campaign for SYSTEM-1m forensic audit (2026-12-26).

Writes to hw_captures/audit_fixups_20261226 with --resume. Never deletes data.
Covers: long ADSRs, self-osc Filter/Pitch Env, LFO, portamento, HPF pole,
LPF12/24, keytrack, self-osc low tuning, OSC waves/range/PWM/color, cross-mod,
ring, sync, sub, noise, FX (tone/crusher/delay/reverb), and long-tail preset takes.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from system1m_recipes import BASE_CCS, cc_list

CLI_EXE = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\ABDAudioLab_Cli_artefacts\Release\ABDAudioLab_Cli.exe")
ROOT_DIR = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
OUT_DIR = ROOT_DIR / "hw_captures" / "audit_fixups_20261226"

# Replicate golden preset archetypes from capture_system1m_presets.py
GOLDEN = [
    ("G01_PureSaw_Init", {}),
    ("G02_SuperSaw_Trance_Lead", {46: 76, 50: 96, 91: 64, 16: 80}),
    ("G03_PWM_Lush_Pad", {46: 25, 50: 72, 60: 25, 29: 48, 89: 68, 97: 72, 91: 76, 16: 76}),
    ("G04_Acid303_24dB_Squelch", {46: 0, 115: 0, 3: 36, 9: 104, 81: 108, 83: 0, 84: 52, 85: 0, 119: 0, 116: 127, 5: 48, 16: 80}),
    ("G05_Acid_12dB_Screamer", {46: 25, 115: 127, 3: 44, 9: 110, 81: 116, 83: 0, 84: 48, 85: 0, 119: 0, 16: 80}),
    ("G06_Sub_Bass_2Oct", {16: 48, 18: 80, 113: 0, 3: 54, 9: 24, 119: 0}),
    ("G07_HardSync_Lead", {16: 0, 17: 84, 62: 102, 112: 127, 22: 96, 24: 44}),
    ("G08_RingMod_Metallic_Bell", {16: 72, 17: 72, 62: 89, 56: 92, 111: 127, 90: 72, 96: 0, 97: 76}),
    ("G09_CrossMod_FM_Pluck", {52: 88, 17: 0, 62: 102, 90: 58, 96: 0, 84: 48, 85: 0, 81: 96, 16: 80}),
    ("G10_SuperSquare_Rave_Stab", {46: 102, 50: 84, 84: 36, 85: 0, 81: 104, 90: 44, 96: 0, 16: 80}),
    ("G11_SuperTri_Warm_Organ", {46: 127, 50: 64, 3: 82, 91: 48, 16: 80}),
    ("G12_Ext_Saw2_Formant_Lead", {105: 127, 46: 0, 50: 72, 3: 96, 9: 36, 16: 80}),
    ("G13_Ext_Square2_Vowel_Bass", {105: 127, 46: 25, 50: 80, 3: 68, 9: 48, 119: 0, 16: 80}),
    ("G14_Ext_Perc_Logic", {105: 127, 46: 76, 50: 64, 90: 38, 96: 0, 16: 80}),
    ("G15_SelfOsc_808_Kick", {16: 0, 19: 0, 115: 0, 3: 42, 9: 127, 81: 112, 84: 32, 85: 0, 90: 56, 96: 0, 119: 0}),
    ("G16_Crusher_Industrial_Bass", {12: 72, 69: 88, 3: 76, 9: 40, 119: 0, 16: 78}),
    ("G17_LFO_SH_SciFi", {35: 102, 29: 76, 28: 112, 26: 84, 3: 58, 9: 84, 117: 127, 16: 80}),
    ("G18_Unison_4Voice_Monster", {119: 64, 46: 76, 50: 64, 16: 72, 18: 48, 3: 86}),
    ("G19_PinkNoise_Wind_Sweep", {16: 0, 19: 78, 114: 0, 3: 32, 9: 96, 28: 96, 29: 32, 91: 90}),
    ("G20_Poly_4Voice_Brass", {119: 127, 16: 64, 17: 64, 56: 70, 3: 48, 81: 100, 83: 24, 84: 64, 85: 76, 89: 20, 97: 44, 91: 52}),
]


def make_take(
    tid: str,
    mode: str = "spectral_envelope",
    ov: dict[int, int] | None = None,
    midi_note: int = 36,
    dur: float = 1.2,
    note_off: float = 0.85,
    start: float = 0.08,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    t: dict[str, Any] = {
        "id": tid,
        "mode": mode,
        "midiNote": midi_note,
        "velocity": 100,
        "durSec": dur,
        "noteOffSec": note_off,
        "startSec": start,
        "midiCc": cc_list(ov),
    }
    if extra:
        t.update(extra)
    return t


def build_parts() -> dict[str, list[dict[str, Any]]]:
    parts: dict[str, list[dict[str, Any]]] = {}

    # PART 1: Long envelopes + self-osc Filter/Pitch env + portamento
    p1: list[dict[str, Any]] = []
    for a in (64, 85, 106, 127):
        p1.append(make_take(f"fix_amp_attack_{a}", "envelope", {89: a, 90: 0, 96: 127, 97: 10}, dur=10.0, note_off=9.2, start=0.02))
    for d in (64, 85, 106, 127):
        p1.append(make_take(f"fix_amp_decay_{d}", "envelope", {89: 0, 90: d, 96: 0, 97: 10}, dur=10.0, note_off=9.2, start=0.02))
    for r in (64, 85, 106, 127):
        p1.append(make_take(f"fix_amp_release_{r}", "envelope", {89: 0, 90: 0, 96: 127, 97: r}, dur=10.0, note_off=0.5, start=0.02))
    # Filter env CV over self-oscillation (Res=127, cutoff center)
    for fe in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        p1.append(make_take(
            f"fix_fenv_sos_depth_{fe}", "pitch",
            {16: 0, 19: 0, 3: 64, 9: 127, 115: 0, 81: fe, 83: 0, 84: 64, 85: 0, 86: 20},
            dur=1.5, note_off=0.8,
        ))
    for a in (64, 106, 127):
        p1.append(make_take(
            f"fix_fenv_sos_attack_{a}", "pitch",
            {16: 0, 19: 0, 3: 64, 9: 127, 115: 0, 81: 127, 83: a, 84: 127, 85: 127, 86: 20},
            dur=8.0, note_off=7.2, start=0.02,
        ))
    for d in (64, 106, 127):
        p1.append(make_take(
            f"fix_fenv_sos_decay_{d}", "pitch",
            {16: 0, 19: 0, 3: 64, 9: 127, 115: 0, 81: 127, 83: 0, 84: d, 85: 0, 86: 20},
            dur=8.0, note_off=7.2, start=0.02,
        ))
    for r in (64, 106, 127):
        p1.append(make_take(
            f"fix_fenv_sos_release_{r}", "pitch",
            {16: 0, 19: 0, 3: 64, 9: 127, 115: 0, 81: 127, 83: 0, 84: 0, 85: 127, 86: r},
            dur=8.0, note_off=0.5, start=0.02,
        ))
    for pe in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        p1.append(make_take(f"fix_penv_depth_{pe}", "pitch", {22: pe, 23: 0, 24: 50, 119: 127}, dur=1.0, note_off=0.6))
    for d in (64, 106, 127):
        p1.append(make_take(f"fix_penv_decay_{d}", "pitch", {22: 127, 23: 0, 24: d, 119: 127}, dur=4.0, note_off=3.4, start=0.02))
    porta_ev = [
        {"tSec": 0.05, "type": "noteOn", "note": 36, "velocity": 100},
        {"tSec": 0.60, "type": "noteOn", "note": 48, "velocity": 100},
        {"tSec": 0.65, "type": "noteOff", "note": 36, "velocity": 0},
        {"tSec": 5.40, "type": "noteOff", "note": 48, "velocity": 0},
    ]
    for pt in (32, 64, 96, 104, 112, 120, 127):
        p1.append(make_take(
            f"fix_porta_mono_{pt}", "glide_tracking", {119: 0, 116: 127, 5: pt},
            midi_note=36, dur=6.0, note_off=5.5, start=0.02, extra={"midiEvents": porta_ev},
        ))
    p1.append(make_take(
        "fix_porta_unison_127", "glide_tracking", {119: 64, 116: 127, 5: 127},
        midi_note=36, dur=6.0, note_off=5.5, start=0.02, extra={"midiEvents": porta_ev},
    ))
    p1.append(make_take(
        "fix_porta_mono_nolegato_127", "glide_tracking", {119: 0, 116: 0, 5: 127},
        midi_note=36, dur=6.0, note_off=5.5, start=0.02, extra={"midiEvents": porta_ev},
    ))
    parts["p1_env_porta"] = p1

    # PART 2: LFO
    p2: list[dict[str, Any]] = []
    for r in (0, 8, 16, 26, 36, 46, 55, 65, 74, 84, 94, 104, 114, 121, 127):
        p2.append(make_take(
            f"fix_lfo_rate_{r}", "modulation",
            {29: r, 30: 127, 35: 0, 117: 127, 26: 64, 28: 64, 89: 0, 90: 64, 96: 127, 97: 20},
            dur=5.0, note_off=4.6, start=0.10,
        ))
    for w in (0, 25, 51, 76, 102, 127):
        p2.append(make_take(
            f"fix_lfo_wave_{w}", "modulation",
            {35: w, 29: 80, 30: 127, 117: 127}, dur=2.5, note_off=2.2, start=0.10,
        ))
    for fd in (0, 32, 64, 96, 127):
        p2.append(make_take(
            f"fix_lfo_fade_{fd}", "modulation",
            {27: fd, 29: 70, 30: 127, 117: 127}, dur=5.0, note_off=4.6, start=0.05,
        ))
    for p in (0, 32, 64, 96, 127):
        p2.append(make_take(f"fix_lfo_pitch_{p}", "modulation", {26: p, 29: 80, 117: 127}, dur=1.6, note_off=1.3))
    for f in (0, 32, 64, 96, 127):
        p2.append(make_take(f"fix_lfo_filter_{f}", "modulation", {28: f, 29: 80, 3: 64, 117: 127}, dur=1.6, note_off=1.3))
    for a in (0, 32, 64, 96, 127):
        p2.append(make_take(f"fix_lfo_amp_{a}", "modulation", {30: a, 29: 80, 117: 127}, dur=1.6, note_off=1.3))
    parts["p2_lfo"] = p2

    # PART 3: HPF pole, LPF 12/24, resonance, keytrack, self-osc low tuning
    p3: list[dict[str, Any]] = []
    for h in (0, 32, 64, 85, 106, 127):
        p3.append(make_take(
            f"fix_hpf_pole_c2_{h}", "spectral_envelope",
            {46: 0, 47: 76, 3: 127, 79: h, 115: 0}, midi_note=36, dur=1.3, note_off=0.9,
        ))
    for h in (0, 64, 127):
        p3.append(make_take(
            f"fix_hpf_pole_c1_{h}", "spectral_envelope",
            {46: 0, 47: 76, 3: 127, 79: h, 115: 0}, midi_note=24, dur=1.3, note_off=0.9,
        ))
    for slope in (0, 127):
        for c in (32, 48, 64, 80, 96, 112, 127):
            p3.append(make_take(
                f"fix_lpfslope_saw_{slope}_{c}", "spectral_envelope",
                {46: 0, 3: c, 9: 0, 115: slope}, midi_note=36, dur=1.3, note_off=0.9,
            ))
        for c in (48, 64, 80, 96):
            p3.append(make_take(
                f"fix_lpfslope_noise_{slope}_{c}", "spectral_envelope",
                {16: 0, 19: 84, 114: 127, 3: c, 9: 0, 115: slope}, dur=1.3, note_off=0.9,
            ))
        for r in (0, 64, 96, 127):
            p3.append(make_take(
                f"fix_lpfres_slope_{slope}_{r}", "spectral_envelope",
                {46: 0, 3: 64, 9: r, 115: slope}, midi_note=36, dur=1.3, note_off=0.9,
            ))
    for kf in (0, 32, 64, 96, 127):
        for note in (36, 60, 84):
            p3.append(make_take(
                f"fix_keytrack_noise_{kf}_{note}", "spectral_envelope",
                {16: 0, 19: 84, 114: 127, 3: 56, 82: kf, 115: 0}, midi_note=note, dur=1.2, note_off=0.9,
            ))
    for kf in (0, 64, 127):
        for note in (36, 60, 84):
            p3.append(make_take(
                f"fix_keytrack_sos_{kf}_{note}", "pitch",
                {16: 0, 19: 0, 3: 64, 9: 127, 82: kf, 115: 0}, midi_note=note, dur=1.5, note_off=1.0,
            ))
    for c in (8, 12, 16, 20, 24, 28, 32, 36, 40):
        p3.append(make_take(
            f"fix_selfosc_low_{c}", "pitch",
            {16: 0, 19: 0, 3: c, 9: 127, 115: 0}, midi_note=36, dur=1.6, note_off=1.1,
        ))
    for c in (32, 48, 64, 80, 96):
        p3.append(make_take(
            f"fix_selfosc12_{c}", "pitch",
            {16: 0, 19: 0, 3: c, 9: 127, 115: 127}, midi_note=36, dur=1.5, note_off=1.0,
        ))
    parts["p3_filter"] = p3

    # PART 4: OSC waveforms/range/color/modulations
    p4: list[dict[str, Any]] = []
    nom = {"nominalHz": 261.625565}
    for w in (0, 25, 51, 76, 102, 127):
        p4.append(make_take(f"fix_osc1_std_wave_{w}", "osc_character", {105: 0, 46: w}, dur=0.9, note_off=0.65, extra=nom))
        p4.append(make_take(f"fix_osc1_ext_wave_{w}", "osc_character", {105: 127, 46: w}, dur=0.9, note_off=0.65, extra=nom))
    for bank, w in ((1, 127), (64, 127), (1, 0), (64, 0)):
        p4.append(make_take(f"fix_osc1_bank_{bank}_wave_{w}", "osc_character", {105: bank, 46: w}, dur=0.9, note_off=0.65, extra=nom))
    for v in (0, 12, 24, 32, 40, 48, 56, 64, 72, 76, 80, 88, 96, 102, 104, 110, 118, 127):
        p4.append(make_take(f"fix_osc1_range_dense_{v}", "pitch", {47: v}, midi_note=60, dur=0.75, note_off=0.55))
    for c in (0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 120, 127):
        p4.append(make_take(f"fix_pwm_dense_{c}", "osc_character", {46: 25, 50: c}, dur=0.9, note_off=0.65, extra=nom))
    colors = (0, 16, 32, 48, 64, 80, 96, 112, 127)
    for w_name, w_cc in (("saw", 0), ("tri", 51), ("supersaw", 76), ("supersquare", 102), ("supertri", 127)):
        for c in colors:
            p4.append(make_take(f"fix_color_{w_name}_{c}", "osc_character", {46: w_cc, 50: c}, dur=0.9, note_off=0.65, extra=nom))
    for x in (0, 32, 64, 96, 127):
        p4.append(make_take(f"fix_xmod_osc2mute_{x}", "osc_character", {52: x, 17: 0, 62: 102}, dur=0.9, note_off=0.65, extra=nom))
        p4.append(make_take(f"fix_xmod_osc2on_{x}", "osc_character", {16: 84, 17: 84, 62: 102, 52: x}, dur=0.9, note_off=0.65, extra=nom))
    for nm, val in (("off", 0), ("on", 127)):
        p4.append(make_take(f"fix_ring_{nm}", "osc_character", {16: 84, 17: 84, 62: 76, 56: 64, 111: val}, dur=0.9, note_off=0.65, extra=nom))
    for fine in (0, 127):
        p4.append(make_take(f"fix_ring_on_fine_{fine}", "osc_character", {16: 84, 17: 84, 62: 76, 56: fine, 111: 127}, dur=0.9, note_off=0.65, extra=nom))
    for nm, val in (("off", 0), ("on", 127)):
        p4.append(make_take(f"fix_sync_slaw1_{nm}", "osc_character", {16: 0, 17: 84, 62: 102, 112: val}, dur=0.9, note_off=0.65, extra=nom))
        p4.append(make_take(f"fix_sync_slaw2_{nm}", "osc_character", {16: 0, 17: 84, 62: 76, 112: val}, dur=0.9, note_off=0.65, extra=nom))
    for fine in (0, 32, 64, 96, 127):
        p4.append(make_take(f"fix_sync_on_fine_{fine}", "osc_character", {16: 0, 17: 84, 62: 76, 112: 127, 56: fine}, dur=0.9, note_off=0.65, extra=nom))
    p4.append(make_take("fix_sub_2oct", "pitch", {16: 0, 17: 0, 18: 84, 113: 0}, dur=1.2, note_off=0.9))
    p4.append(make_take("fix_sub_1oct", "pitch", {16: 0, 17: 0, 18: 84, 113: 127}, dur=1.2, note_off=0.9))
    for v in (0, 32, 64, 96, 127):
        p4.append(make_take(f"fix_sub_level_{v}", "pitch", {16: 0, 17: 0, 18: v, 113: 0}, dur=1.2, note_off=0.9))
    for nm, val in (("white", 127), ("pink", 0)):
        p4.append(make_take(f"fix_noise_{nm}", "spectral_envelope", {16: 0, 19: 84, 114: val}, dur=1.4, note_off=1.0))
    for v in (0, 32, 64, 96, 127):
        p4.append(make_take(f"fix_noise_level_{v}", "spectral_envelope", {16: 0, 19: v, 114: 127}, dur=1.4, note_off=1.0))
    parts["p4_osc"] = p4

    # PART 5: FX stereo
    p5: list[dict[str, Any]] = []
    for t in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        p5.append(make_take(f"fix_tone_{t}", "spectral_envelope", {16: 0, 19: 84, 114: 127, 69: t}, dur=1.4, note_off=1.0))
    for c in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        p5.append(make_take(f"fix_crusher_{c}", "osc_character", {46: 0, 12: c}, dur=0.9, note_off=0.65, extra=nom))
    for v in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        p5.append(make_take(f"fix_delay_time_{v}", "delay", {46: 0, 94: 110, 13: v, 118: 0}, dur=3.0, note_off=0.25, start=0.05))
    for v in (0, 32, 64, 96, 127):
        p5.append(make_take(f"fix_delay_level_{v}", "delay", {46: 0, 94: v, 13: 64, 118: 0}, dur=3.0, note_off=0.25, start=0.05))
    for v in (0, 32, 64, 96, 127):
        p5.append(make_take(f"fix_reverb_level_{v}", "reverb", {46: 0, 91: v, 118: 0}, dur=4.0, note_off=0.25, start=0.05))
    p5.append(make_take("fix_fx_delay_reverb", "reverb", {46: 0, 94: 100, 13: 64, 91: 100, 118: 0}, dur=4.0, note_off=0.25, start=0.05))
    parts["p5_fx"] = p5

    # PART 6: Golden presets long-tail clean takes
    p6: list[dict[str, Any]] = []
    for pid, ov in GOLDEN:
        full = dict(BASE_CCS)
        full.update(ov)
        p6.append({
            "id": f"fix_{pid}_long",
            "mode": "osc_character",
            "midiNote": 36,
            "nominalHz": 261.625565,
            "velocity": 100,
            "durSec": 7.0,
            "noteOffSec": 2.2,
            "startSec": 0.08,
            "midiCc": [{"cc": k, "value": v} for k, v in sorted(full.items())],
        })
    parts["p6_golden"] = p6

    # PART 7: All 64 onboard presets long-tail clean takes
    p7: list[dict[str, Any]] = []
    for pc in range(64):
        p7.append({
            "id": f"fix_pc_{pc:02d}_long",
            "mode": "osc_character",
            "midiPc": pc,
            "midiCc": [],
            "settleMs": 160,
            "midiNote": 48,
            "velocity": 100,
            "durSec": 5.0,
            "noteOffSec": 1.8,
            "startSec": 0.08,
        })
    parts["p7_onboard"] = p7
    return parts


def run_cli(args: list[str]) -> dict[str, Any]:
    proc = subprocess.run([str(CLI_EXE), *args], capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"CLI failed ({proc.returncode}): {proc.stderr}\n{proc.stdout}")
    return json.loads(proc.stdout) if proc.stdout.strip() else {}


def run_part(name: str, takes: list[dict[str, Any]], out_dir: Path) -> None:
    recipe = {
        "device": "IN (SYSTEM-1m)",
        "outDevice": "OUT (SYSTEM-1m)",
        "midiOut": "SYSTEM-1m",
        "midiCh": 1,
        "sr": 96000,
        "bits": 32,
        "channels": 2,
        "settleMs": 100,
        "skipPreflight": True,
        "probeIdentity": False,
        "resume": True,
        "takes": takes,
    }
    rp = out_dir / f"recipe_{name}.json"
    rp.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
    print(f"[{name}] start: {len(takes)} takes", flush=True)
    res = run_cli(["capture-campaign", "--recipe", str(rp), "--out-dir", str(out_dir), "--resume", "--format", "json"])
    hw = res.get("hw", {})
    errs = [t for t in hw.get("takes", []) if t.get("valid") is False or t.get("error")]
    print(f"[{name}] done: takeCount={hw.get('takeCount')} errors={hw.get('errorCount')} bad={len(errs)}", flush=True)
    for e in errs[:10]:
        print("  BAD", e.get("id"), e.get("error"), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts", nargs="*", default=None)
    parser.add_argument("--skip-final", action="store_true")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    parts = build_parts()
    names = args.parts or list(parts.keys())

    for name in names:
        run_part(name, parts[name], OUT_DIR)

    if not args.skip_final:
        all_takes = [t for ts in parts.values() for t in ts]
        run_part("all_merged", all_takes, OUT_DIR)
        # restore clean init state (CC only, no SysEx)
        cc_args: list[str] = []
        for item in cc_list():
            cc_args.extend(["--midi-cc", f"{item['cc']}={item['value']}"])
        run_cli([
            "record",
            "--device", "IN (SYSTEM-1m)",
            "--midi-out", "SYSTEM-1m",
            "--midi-ch", "1",
            "--midi-pc", "0",
            "--dur-sec", "0.2",
            "--sr", "96000",
            "--channels", "2",
            "--bits", "32f",
            "--settle-ms", "140",
            "--skip-preflight",
            *cc_args,
            "--out", str(OUT_DIR / "_hw_reset_init.wav"),
            "--format", "json",
        ])
        print("[reset] init state restored", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
