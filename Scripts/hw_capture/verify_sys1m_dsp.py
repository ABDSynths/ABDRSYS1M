#!/usr/bin/env python3
"""Measure C++20 Sys1mRenderCli against 96 kHz Roland SYSTEM-1m hardware campaign measurements."""

import json
import math
import subprocess
from pathlib import Path
from typing import Any

from capture_common import CAPTURES_DIR, REPORTS_DIR, resolve_render_exe, run_cli

RENDER_EXE = resolve_render_exe()
OUT_DIR = CAPTURES_DIR / "dsp_verify_96k"
HW_ANALYSIS_PATH = REPORTS_DIR / "campaign_analysis.json"
REPORT_OUT = REPORTS_DIR / "dsp_verification_metrics.json"


def render_sw(name: str, ccs: dict[int, int], midi_note: int = 36, dur_sec: float = 0.85,
              note_off_sec: float = 0.70, midi_events: list[dict[str, Any]] | None = None) -> Path:
    wav_path = OUT_DIR / f"{name}.wav"
    cmd = [
        str(RENDER_EXE), "--sr", "96000", "--dur-sec", str(dur_sec),
        "--midi-note", str(midi_note), "--note-off-sec", str(note_off_sec),
        "--velocity", "100", "--hw-transpose-24", "--out", str(wav_path),
    ]
    for cc, val in sorted(ccs.items()):
        cmd.extend(["--midi-cc", f"{cc}={val}"])
    if midi_events:
        cmd.extend(["--midi-events-json", json.dumps(midi_events)])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Sys1mRenderCli failed for {name}: {proc.stderr}")
    return wav_path


def analyze_sw(wav_path: Path, mode: str, extra_args: list[str] | None = None) -> dict[str, Any]:
    args = ["--mode", mode, "--wav", str(wav_path), "--format", "json"]
    if extra_args:
        args.extend(extra_args)
    return run_cli(args).get("hw", {})


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    hw_jobs = {j["id"]: j.get("hw", {}) for j in json.loads(HW_ANALYSIS_PATH.read_text(encoding="utf-8")).get("jobs", [])}

    selfosc_results = []
    for c in [16, 24, 32, 48, 64, 80, 96, 108, 116]:
        wav = render_sw(f"sw_selfosc_{c}", {16: 0, 19: 0, 115: 0, 3: c, 9: 127}, midi_note=36, dur_sec=0.8)
        sw = analyze_sw(wav, "pitch", ["--midi-note", "36", "--start-sec", "0.15", "--dur-sec", "0.50"])
        hw_hz = float(hw_jobs.get(f"lpf_selfosc_{c}", {}).get("oscillationFreqHz", 0.0))
        sw_hz = float(sw.get("oscillationFreqHz", 0.0))
        cents = 1200.0 * math.log2(sw_hz / hw_hz) if (hw_hz > 0.0 and sw_hz > 0.0) else 0.0
        selfosc_results.append({"cc3": c, "hwHz": hw_hz, "swHz": sw_hz, "centsErr": round(cents, 2)})

    pwm_results = []
    for c in [0, 16, 32, 48, 64, 80, 96, 112, 127]:
        wav = render_sw(f"sw_pwm_{c}", {46: 25, 50: c}, midi_note=36)
        sw = analyze_sw(wav, "osc_character", ["--nominal-hz", "261.625565", "--start-sec", "0.08", "--dur-sec", "0.55"])
        hw_d = float(hw_jobs.get(f"osc1_color_square_{c}", {}).get("dutyCyclePercent", 0.0))
        sw_d = float(sw.get("dutyCyclePercent", 0.0))
        pwm_results.append({"cc50": c, "hwDutyPct": hw_d, "swDutyPct": sw_d, "diffPct": round(sw_d - hw_d, 2)})

    supersaw_results = []
    for c in [0, 32, 64, 96, 112, 127]:
        wav = render_sw(f"sw_supersaw_{c}", {46: 76, 50: c}, midi_note=36)
        sw = analyze_sw(wav, "osc_character", ["--nominal-hz", "261.625565", "--start-sec", "0.08", "--dur-sec", "0.55"])
        supersaw_results.append({
            "cc50": c,
            "swSubVoices": sw.get("subVoiceCount", len(sw.get("subVoicePeaks", []))),
            "swSpreadCents": round(float(sw.get("detuneSpreadCents", 0.0)), 2),
        })

    env_results = []
    for a in [0, 21, 42, 64, 85, 106, 127]:
        wav = render_sw(f"sw_atk_{a}", {89: a, 90: 0, 96: 127, 97: 10}, dur_sec=2.4, note_off_sec=2.2)
        sw = analyze_sw(wav, "envelope", ["--start-sec", "0.0", "--dur-sec", "2.4"])
        hw_a = float(hw_jobs.get(f"amp_attack_{a}", {}).get("attackMs", 0.0))
        env_results.append({"cc89": a, "hwAttackMs": hw_a, "swAttackMs": round(float(sw.get("attackMs", 0.0)), 2)})

    porta_results = []
    for pt in [0, 42, 85, 127]:
        ev = [
            {"tSec": 0.02, "type": "noteOn", "note": 36, "velocity": 100},
            {"tSec": 0.40, "type": "noteOn", "note": 48, "velocity": 100},
            {"tSec": 0.46, "type": "noteOff", "note": 36, "velocity": 0},
            {"tSec": 1.45, "type": "noteOff", "note": 48, "velocity": 0},
        ]
        wav = render_sw(f"sw_porta_{pt}", {119: 64, 116: 127, 5: pt}, dur_sec=1.6, midi_events=ev)
        sw = analyze_sw(wav, "glide_tracking", ["--start-sec", "0.05", "--dur-sec", "1.5"])
        hw_g = float(hw_jobs.get(f"portamento_{pt}", {}).get("glideTime10to90Ms", 0.0))
        porta_results.append({"cc5": pt, "hwGlideMs": hw_g, "swGlideMs": round(float(sw.get("glideTime10to90Ms", 0.0)), 2)})

    tone_results = []
    for t in [0, 21, 42, 64, 85, 106, 127]:
        wav = render_sw(f"sw_tone_{t}", {16: 0, 19: 84, 114: 127, 69: t}, dur_sec=0.8)
        sw = analyze_sw(wav, "spectral_envelope", ["--start-sec", "0.08", "--dur-sec", "0.55"])
        hw_c = float(hw_jobs.get(f"amp_tone_{t}", {}).get("sustainCentroidHz", 0.0))
        tone_results.append({"cc69": t, "hwCentroidHz": hw_c, "swCentroidHz": round(float(sw.get("sustainCentroidHz", 0.0)), 2)})

    out = {
        "selfOscillation": selfosc_results,
        "squarePwm": pwm_results,
        "superSaw": supersaw_results,
        "ampAttack": env_results,
        "portamento": porta_results,
        "ampTone": tone_results,
    }
    REPORT_OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
