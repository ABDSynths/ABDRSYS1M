#!/usr/bin/env python3
"""Live preflight and empirical MIDI CC / polarity verification probe for Roland SYSTEM-1m."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

CLI_EXE = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\Release\ABDAudioLab_Cli.exe")
OUT_DIR = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M\hw_captures\probe_ccs")

# Deterministic baseline CC state (Native SYSTEM-1m mode, Saw C3, Open LPF -24dB, No FX)
BASE_CCS: dict[int, int] = {
    7: 100,    # Master Volume
    11: 127,   # Expression Pedal
    16: 84,    # Mixer OSC 1 Level (clean headroom)
    17: 0,     # Mixer OSC 2 Level
    18: 0,     # Mixer Sub Osc Level
    19: 0,     # Mixer Noise Level
    113: 0,    # Sub Osc Type (-2 oct)
    114: 127,  # Noise Type (White)
    46: 0,     # OSC 1 Wave (Saw)
    105: 0,    # OSC 1 Variant (Standard)
    47: 76,    # OSC 1 Range (8' = 76)
    50: 0,     # OSC 1 Color
    52: 0,     # OSC 1 Cross Mod
    60: 0,     # OSC 1 Color Mod (MAN)
    61: 0,     # OSC 2 Wave (Saw)
    106: 0,    # OSC 2 Variant (Standard)
    62: 76,    # OSC 2 Range (8' = 76)
    55: 0,     # OSC 2 Color
    56: 64,    # OSC 2 Fine Tune (center)
    63: 0,     # OSC 2 Color Mod (MAN)
    111: 0,    # OSC 2 Ring Mod (Off)
    112: 0,    # OSC 2 Sync (Off)
    3: 127,    # LPF Cutoff (Fully open)
    9: 0,      # LPF Resonance
    79: 0,     # HPF Cutoff
    115: 0,    # LPF Type (-24 dB)
    81: 64,    # Filter Env Depth (center)
    82: 64,    # Filter Key Follow (center)
    83: 0,     # Filter Attack
    84: 64,    # Filter Decay
    85: 127,   # Filter Sustain
    86: 20,    # Filter Release
    22: 64,    # Pitch Env Depth (center)
    23: 0,     # Pitch Attack
    24: 64,    # Pitch Decay
    26: 64,    # LFO Pitch (bipolar center = 64)
    28: 64,    # LFO Filter (bipolar center = 64)
    30: 64,    # LFO Amp (bipolar center = 64)
    27: 0,     # LFO Fade Time
    29: 64,    # LFO Rate
    35: 0,     # LFO Wave (Sine)
    117: 0,    # LFO Key Trig (Off)
    89: 0,     # Amp Attack
    90: 64,    # Amp Decay
    96: 127,   # Amp Sustain
    97: 20,    # Amp Release
    69: 64,    # Amp Tone (center)
    12: 0,     # Amp Crusher
    91: 0,     # Reverb Level
    94: 0,     # Delay Level
    13: 64,    # Delay Time
    118: 0,    # Tempo Sync (Off)
    116: 0,    # Legato (Off)
    5: 0,      # Portamento
    119: 127,  # Voice Mode (Poly)
}


def cc_list(overrides: dict[int, int] | None = None) -> list[dict[str, int]]:
    merged = dict(BASE_CCS)
    if overrides:
        merged.update(overrides)
    return [{"cc": k, "value": v} for k, v in sorted(merged.items())]


def make_take(
    take_id: str,
    overrides: dict[int, int] | None = None,
    mode: str = "pitch",
    midi_note: int = 60,
    dur_sec: float = 0.8,
    note_off_sec: float = 0.65,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    take: dict[str, Any] = {
        "id": take_id,
        "mode": mode,
        "midiNote": midi_note,
        "velocity": 100,
        "durSec": dur_sec,
        "noteOffSec": note_off_sec,
        "midiCc": cc_list(overrides),
        "startSec": 0.08,
    }
    if extra:
        take.update(extra)
    return take


def run_cli(args: list[str]) -> dict[str, Any]:
    proc = subprocess.run([str(CLI_EXE), *args], capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"CLI failed ({proc.returncode}): {proc.stderr}\n{proc.stdout}")
    if not proc.stdout.strip():
        return {}
    return json.loads(proc.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description="SYSTEM-1m live preflight and empirical CC probe")
    parser.add_argument("--preflight-only", action="store_true", help="Run only 000_preflight_init_saw_c3")
    parser.add_argument("--midi-ch", type=int, default=1)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    preflight_wav = OUT_DIR / "000_preflight_init_saw_c3.wav"

    # 1. Preflight single take
    cc_args: list[str] = []
    for item in cc_list():
        cc_args.extend(["--midi-cc", f"{item['cc']}={item['value']}"])

    rec_res = run_cli([
        "record",
        "--device", "IN (SYSTEM-1m)",
        "--out-device", "OUT (SYSTEM-1m)",
        "--midi-out", "SYSTEM-1m",
        "--midi-ch", str(args.midi_ch),
        "--midi-note", "60",
        "--velocity", "100",
        "--note-off-sec", "0.7",
        "--dur-sec", "0.9",
        "--sr", "96000",
        "--channels", "2",
        "--bits", "32f",
        "--settle-ms", "120",
        *cc_args,
        "--out", str(preflight_wav),
        "--format", "json",
    ])
    hw = rec_res.get("hw", {})
    print("=== PREFLIGHT RECORD ===")
    print(json.dumps(hw, indent=2))
    if not hw.get("valid") or hw.get("isSilent") or hw.get("rmsDbfs", -144.0) <= -75.0:
        print("ABORT: Preflight audio is invalid or silent!", file=sys.stderr)
        return 2

    pitch_res = run_cli([
        "--mode", "pitch",
        "--wav", str(preflight_wav),
        "--midi-note", "60",
        "--start-sec", "0.08",
        "--dur-sec", "0.55",
        "--format", "json",
    ])
    print("=== PREFLIGHT PITCH ===")
    print(json.dumps(pitch_res.get("hw", {}), indent=2))

    if args.preflight_only:
        return 0

    # 2. Empirical CC polarity & discrete selector probe
    takes = [
        # LFO Pitch/Filter/Amp zero-center check (0 vs 64 vs 127)
        make_take("lfo_pitch_0", {26: 0, 29: 85}),
        make_take("lfo_pitch_64", {26: 64, 29: 85}),
        make_take("lfo_pitch_127", {26: 127, 29: 85}),
        make_take("lfo_filter_0", {28: 0, 29: 85, 3: 64}),
        make_take("lfo_filter_64", {28: 64, 29: 85, 3: 64}),
        make_take("lfo_filter_127", {28: 127, 29: 85, 3: 64}),
        make_take("lfo_amp_0", {30: 0, 29: 85}, mode="modulation"),
        make_take("lfo_amp_64", {30: 64, 29: 85}, mode="modulation"),
        make_take("lfo_amp_127", {30: 127, 29: 85}, mode="modulation"),
        # Pitch Env Depth bipolar check
        make_take("penv_0", {22: 0, 23: 0, 24: 60}),
        make_take("penv_64", {22: 64, 23: 0, 24: 60}),
        make_take("penv_127", {22: 127, 23: 0, 24: 60}),
        # Filter Env Depth bipolar check
        make_take("fenv_0", {81: 0, 3: 64, 83: 0, 84: 60, 85: 0}, mode="gain_snr"),
        make_take("fenv_64", {81: 64, 3: 64, 83: 0, 84: 60, 85: 0}, mode="gain_snr"),
        make_take("fenv_127", {81: 127, 3: 64, 83: 0, 84: 60, 85: 0}, mode="gain_snr"),
        # Filter Key Follow check (C2 vs C5)
        make_take("fkey_0_c2", {82: 0, 3: 55}, midi_note=48, mode="gain_snr"),
        make_take("fkey_0_c5", {82: 0, 3: 55}, midi_note=84, mode="gain_snr"),
        make_take("fkey_64_c5", {82: 64, 3: 55}, midi_note=84, mode="gain_snr"),
        make_take("fkey_127_c5", {82: 127, 3: 55}, midi_note=84, mode="gain_snr"),
        # OSC 2 Fine Tune (CC56) check
        make_take("osc2_tune_0", {16: 0, 17: 84, 56: 0}),
        make_take("osc2_tune_64", {16: 0, 17: 84, 56: 64}),
        make_take("osc2_tune_127", {16: 0, 17: 84, 56: 127}),
        # Amp Tone (CC69) over White Noise
        make_take("tone_0", {16: 0, 19: 84, 114: 127, 69: 0}, mode="gain_snr"),
        make_take("tone_64", {16: 0, 19: 84, 114: 127, 69: 64}, mode="gain_snr"),
        make_take("tone_127", {16: 0, 19: 84, 114: 127, 69: 127}, mode="gain_snr"),
        # OSC 1 Range (CC47) 6 stops
        *[make_take(f"osc1_range_{v}", {47: v}) for v in (0, 25, 51, 76, 102, 127)],
        # OSC 1 Wave (CC46) standard vs expanded (CC105 = 1 vs 127)
        *[make_take(f"osc1_std_wave_{v}", {46: v, 105: 0}, mode="osc_character", extra={"includeCurves": True}) for v in (0, 25, 51, 76, 102, 127)],
        *[make_take(f"osc1_exp1_wave_{v}", {46: v, 105: 1}, mode="osc_character", extra={"includeCurves": True}) for v in (0, 25, 51, 76, 102, 127)],
        *[make_take(f"osc1_exp127_wave_{v}", {46: v, 105: 127}, mode="osc_character", extra={"includeCurves": True}) for v in (0, 25, 51, 76, 102, 127)],
        # Discrete toggles
        make_take("lpf_24db", {115: 0, 3: 64}, mode="gain_snr"),
        make_take("lpf_12db", {115: 127, 3: 64}, mode="gain_snr"),
        make_take("sub_2oct", {16: 0, 18: 84, 113: 0}),
        make_take("sub_1oct", {16: 0, 18: 84, 113: 127}),
        make_take("noise_pink", {16: 0, 19: 84, 114: 0}, mode="gain_snr"),
        make_take("noise_white", {16: 0, 19: 84, 114: 127}, mode="gain_snr"),
    ]

    recipe = {
        "device": "IN (SYSTEM-1m)",
        "outDevice": "OUT (SYSTEM-1m)",
        "midiOut": "SYSTEM-1m",
        "midiCh": args.midi_ch,
        "sr": 96000,
        "bits": 32,
        "channels": 2,
        "settleMs": 120,
        "skipPreflight": True,
        "probeIdentity": True,
        "resume": True,
        "takes": takes,
    }
    recipe_path = OUT_DIR / "probe_recipe.json"
    recipe_path.write_text(json.dumps(recipe, indent=2), encoding="utf-8")

    camp_res = run_cli([
        "capture-campaign",
        "--recipe", str(recipe_path),
        "--out-dir", str(OUT_DIR),
        "--resume",
        "--format", "json",
    ])
    print(f"Campaign captured: {camp_res.get('hw', {}).get('takeCount')} takes, errors={camp_res.get('hw', {}).get('errorCount')}")

    manifest_path = OUT_DIR / "manifest.json"
    analysis_path = OUT_DIR / "probe_analysis.json"
    run_cli(["--manifest", str(manifest_path), "--format", "json", "--out", str(analysis_path)])
    print(f"Analysis written to: {analysis_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
