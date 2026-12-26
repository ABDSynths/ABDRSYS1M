#!/usr/bin/env python3
"""Capture & analyze semi-modular 3.5mm patchbay sessions on Roland SYSTEM-1m (no Program Change)."""

import argparse
import json
from typing import Any

from capture_common import CAPTURES_DIR, REPORTS_DIR, analyze_fm_spectrum, goertzel_db, read_wav_mono_slice, run_cli
from patchbay_recipes import (
    build_amp_env_loopback_takes, build_lfo_to_ext_takes, build_mix_to_ext_takes,
    build_osc2_to_amp_env_takes, build_out_to_ext_takes, make_mono_take,
)

PATCHBAY_DIR = CAPTURES_DIR / "patchbay_96k"


def build_osc2_to_filter_lfo_takes() -> list[dict[str, Any]]:
    takes = [make_mono_take(f"selfosc_fm_depth_{cc28}", {16: 0, 18: 0, 19: 0, 9: 127, 3: 80, 61: 51, 62: 51, 28: cc28}, mode="pitch")
             for cc28 in (0, 16, 32, 48, 64, 80, 96, 112, 127)]
    takes += [make_mono_take(f"selfosc_fm_bw_range_{cc62}", {16: 0, 18: 0, 19: 0, 9: 127, 3: 96, 61: 51, 62: cc62, 28: 112}, mode="pitch", midi_note=36)
              for cc62 in (0, 25, 51, 76, 102, 127)]
    takes += [make_mono_take(f"selfosc_fm_bw_n60_r{cc62}", {16: 0, 18: 0, 19: 0, 9: 127, 3: 96, 61: 51, 62: cc62, 28: 112}, mode="pitch", midi_note=60)
              for cc62 in (76, 102)]
    takes += [make_mono_take(f"osc1_fltfm_cc28_{cc28}", {16: 80, 46: 0, 47: 76, 3: 64, 9: 84, 61: 0, 62: 102, 56: 76, 28: cc28}, mode="osc_character")
              for cc28 in (0, 32, 64, 96, 112, 127)]
    takes += [
        make_mono_take("osc1_fltfm_24db", {16: 80, 3: 64, 9: 84, 115: 0, 61: 0, 62: 102, 28: 112}),
        make_mono_take("osc1_fltfm_12db", {16: 80, 3: 64, 9: 84, 115: 127, 61: 0, 62: 102, 28: 112}),
        make_mono_take("osc1_fltfm_ext_logic", {16: 80, 3: 64, 9: 84, 106: 127, 61: 76, 62: 102, 28: 112}),
        make_mono_take("phrase_bell_metallic", {16: 80, 3: 72, 9: 96, 61: 51, 62: 102, 56: 82, 28: 116}, dur_sec=1.1, note_off_sec=0.85),
        make_mono_take("phrase_acid_fltfm", {16: 80, 3: 44, 9: 104, 81: 104, 83: 0, 84: 48, 85: 0, 61: 0, 62: 76, 28: 108}, dur_sec=1.1, note_off_sec=0.85),
        make_mono_take("phrase_pwm_fltfm", {16: 80, 3: 64, 9: 88, 61: 25, 55: 96, 62: 76, 28: 116}, dur_sec=1.1, note_off_sec=0.85),
        make_mono_take("phrase_sub_growl", {16: 72, 18: 64, 3: 52, 9: 72, 61: 0, 62: 51, 28: 104}, dur_sec=1.1, note_off_sec=0.85),
        make_mono_take("phrase_reverb_fltfm", {16: 80, 3: 68, 9: 92, 61: 51, 62: 102, 28: 112, 91: 76}, dur_sec=1.5, note_off_sec=0.80),
        make_mono_take(
            "phrase_legato_glide_fltfm", {16: 80, 3: 60, 9: 88, 116: 127, 5: 48, 61: 0, 62: 102, 28: 112},
            mode="glide_tracking", dur_sec=1.5, note_off_sec=1.35,
            extra={"midiEvents": [
                {"tSec": 0.02, "type": "noteOn", "note": 36, "velocity": 100}, {"tSec": 0.42, "type": "noteOn", "note": 48, "velocity": 100},
                {"tSec": 0.46, "type": "noteOff", "note": 36, "velocity": 0}, {"tSec": 0.85, "type": "noteOn", "note": 31, "velocity": 100},
                {"tSec": 0.89, "type": "noteOff", "note": 48, "velocity": 0}, {"tSec": 1.35, "type": "noteOff", "note": 31, "velocity": 0},
            ]},
        ),
    ]
    return takes


def verify_ext_in_disconnected_sub() -> dict[str, Any]:
    PATCHBAY_DIR.mkdir(parents=True, exist_ok=True)
    probe_wav = PATCHBAY_DIR / "_preflight_extin.wav"
    ccs = {7: 80, 11: 127, 16: 0, 17: 0, 18: 108, 19: 0, 113: 0, 3: 127, 9: 0, 79: 0, 29: 0, 30: 64, 89: 0, 90: 64, 96: 127, 97: 20}
    cc_args = [x for k, v in sorted(ccs.items()) for x in ("--midi-cc", f"{k}={v}")]
    try:
        run_cli(["record", "--device", "IN (SYSTEM-1m)", "--midi-out", "SYSTEM-1m", "--midi-ch", "1", "--midi-note", "36",
                 "--velocity", "100", "--note-off-sec", "0.42", "--dur-sec", "0.55", "--sr", "96000", "--channels", "2",
                 "--bits", "32f", "--settle-ms", "100", *cc_args, "--out", str(probe_wav), "--format", "json"])
        sub65_db = goertzel_db(read_wav_mono_slice(probe_wav, 6000, 24576), 65.41)
    finally:
        probe_wav.unlink(missing_ok=True)
        (PATCHBAY_DIR / "_preflight_extin.wav.meta.json").unlink(missing_ok=True)
    if sub65_db >= -38.0:
        raise RuntimeError(f"EXT IN jack switch not closed (sub65HzDb={sub65_db}).")
    return {"extInDetected": True, "sub65HzDb": sub65_db}


def run_session(mode: str, folder: str, takes: list[dict[str, Any]], report_name: str, skip_extin: bool = False) -> int:
    if mode in ("mix_to_ext_feedback", "out_to_ext_feedback", "lfo_to_ext") and not skip_extin:
        verify_ext_in_disconnected_sub()
    out_dir = PATCHBAY_DIR / folder
    out_dir.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    recipe = {"device": "IN (SYSTEM-1m)", "outDevice": "OUT (SYSTEM-1m)", "midiOut": "SYSTEM-1m", "midiCh": 1,
              "sr": 96000, "bits": 32, "channels": 2, "settleMs": 100, "skipPreflight": True,
              "probeIdentity": False, "resume": True, "takes": takes}
    rpath = out_dir / "patchbay_recipe.json"
    rpath.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
    run_cli(["capture-campaign", "--recipe", str(rpath), "--out-dir", str(out_dir), "--resume", "--format", "json"])
    apath = REPORTS_DIR / report_name
    run_cli(["--manifest", str(out_dir / "manifest.json"), "--format", "json", "--out", str(apath)])
    if mode == "osc2_to_filter_lfo":
        fm = {str(c): analyze_fm_spectrum(out_dir / f"selfosc_fm_depth_{c}.wav", 2093.27, 130.81) for c in (0, 16, 32, 48, 64, 80, 96, 112, 127)}
        (REPORTS_DIR / "patchbay_osc2_filter_lfo_report.json").write_text(json.dumps({"mode": mode, "fmDeviationByCc28": fm}, indent=2), encoding="utf-8")
    print(f"Patchbay session {mode} complete ({len(takes)} takes).")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Capture & analyze SYSTEM-1m semi-modular patchbay sessions")
    p.add_argument("--mode", required=True, choices=["osc2_to_filter_lfo", "amp_env_loopback", "osc2_to_amp_env", "mix_to_ext_feedback", "out_to_ext_feedback", "lfo_to_ext"])
    p.add_argument("--skip-extin-check", action="store_true")
    a = p.parse_args()
    dispatch = {
        "osc2_to_filter_lfo": ("osc2_to_filter_lfo_in", build_osc2_to_filter_lfo_takes, "patchbay_osc2_filter_lfo_analysis.json"),
        "amp_env_loopback": ("amp_env_out_to_in", build_amp_env_loopback_takes, "patchbay_amp_env_loopback_analysis.json"),
        "osc2_to_amp_env": ("osc2_to_amp_env_in", build_osc2_to_amp_env_takes, "patchbay_osc2_amp_env_analysis.json"),
        "mix_to_ext_feedback": ("mix_to_ext_feedback", build_mix_to_ext_takes, "patchbay_mix_ext_feedback_analysis.json"),
        "out_to_ext_feedback": ("out_to_ext_feedback", build_out_to_ext_takes, "patchbay_out_ext_feedback_analysis.json"),
        "lfo_to_ext": ("lfo_to_ext_raw_waves", build_lfo_to_ext_takes, "patchbay_lfo_ext_analysis.json"),
    }
    folder, builder, rep = dispatch[a.mode]
    return run_session(a.mode, folder, builder(), rep, a.skip_extin_check)


if __name__ == "__main__":
    raise SystemExit(main())
