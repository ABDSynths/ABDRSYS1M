#!/usr/bin/env python3
"""Full 7-domain hardware capture, Stage B2 adaptive LUT extraction, and reporting for Roland SYSTEM-1m."""

import argparse
import json
from pathlib import Path
from typing import Any

from capture_common import CAPTURES_DIR, DOCS_DIR, LUTS_DIR, REPORTS_DIR, run_cli
from system1m_recipes import build_domain_takes

WAVS_DIR = CAPTURES_DIR / "campaign_96k"


def fit_knob_law(points: list[tuple[int, float]], lut_hdr: str, tbl: str, unit: str) -> dict[str, Any]:
    if len(points) < 3:
        return {"points": points, "error": "too_few_points"}
    pts = [{"knob": float(cc) / 127.0, "value": float(val)} for cc, val in points]
    hw = run_cli([
        "--mode", "knob_law", "--points-json", json.dumps(pts),
        "--export-cpp-lut", str(LUTS_DIR / lut_hdr), "--table-name", tbl, "--format", "json",
    ]).get("hw", {})
    hw["points"] = [{"ccValue": cc, "measuredValue": val} for cc, val in points]
    hw["unit"] = unit
    return hw


def fit_lut_2d(cutoffs: list[int], resonances: list[int], z_grid: list[list[float]]) -> dict[str, Any]:
    payload = {"xValues": [c / 127.0 for c in cutoffs], "yValues": [r / 127.0 for r in resonances], "matrix": z_grid}
    return run_cli([
        "--mode", "lut_2d", "--points-json", json.dumps(payload),
        "--export-cpp-lut", str(LUTS_DIR / "System1mLpf2DCutoffResLut.h"),
        "--table-name", "kSystem1mLpf2DCutoffResLut", "--format", "json",
    ]).get("hw", {})


def build_reports(analysis: dict[str, Any]) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    LUTS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    jobs = {j["id"]: j.get("hw", {}) for j in analysis.get("jobs", [])}

    def collect(prefix: str, vals: list[int], metric: str, fallback: float = 0.0) -> list[tuple[int, float]]:
        return [(v, float(jobs.get(f"{prefix}_{v}", {}).get(metric, fallback) or fallback)) for v in vals]

    luts: dict[str, Any] = {
        "lpf24_cutoff": fit_knob_law(collect("lpf24_cutoff", [0, 10, 21, 32, 42, 53, 64, 74, 85, 96, 106, 117, 127], "sustainCentroidHz"), "System1mLpf24CutoffLut.h", "kSystem1mLpf24CutoffLut", "Hz"),
        "lpf12_cutoff": fit_knob_law(collect("lpf12_cutoff", [0, 16, 32, 48, 64, 80, 96, 112, 127], "sustainCentroidHz"), "System1mLpf12CutoffLut.h", "kSystem1mLpf12CutoffLut", "Hz"),
        "lpf_true_pole_hz": fit_knob_law(collect("lpf_selfosc", [16, 24, 32, 48, 64, 80, 96, 108, 116], "oscillationFreqHz"), "System1mLpfTruePoleHzLut.h", "kSystem1mLpfTruePoleHzLut", "Hz"),
        "hpf_cutoff": fit_knob_law(collect("hpf_cutoff", [0, 16, 32, 48, 64, 80, 96, 112, 127], "sustainCentroidHz"), "System1mHpfCutoffLut.h", "kSystem1mHpfCutoffLut", "Hz"),
        "amp_attack": fit_knob_law(collect("amp_attack", [0, 21, 42, 64, 85, 106, 127], "attackMs"), "System1mAmpAttackLut.h", "kSystem1mAmpAttackLut", "ms"),
        "amp_decay": fit_knob_law(collect("amp_decay", [0, 25, 51, 76, 102, 127], "decayMs"), "System1mAmpDecayLut.h", "kSystem1mAmpDecayLut", "ms"),
        "amp_release": fit_knob_law(collect("amp_release", [0, 25, 51, 76, 102, 127], "releaseMs"), "System1mAmpReleaseLut.h", "kSystem1mAmpReleaseLut", "ms"),
        "lfo_rate": fit_knob_law(collect("lfo_rate", [0, 16, 32, 48, 64, 80, 96, 112, 127], "rateHz"), "System1mLfoRateLut.h", "kSystem1mLfoRateLut", "Hz"),
        "amp_tone": fit_knob_law(collect("amp_tone", [0, 21, 42, 64, 85, 106, 127], "sustainCentroidHz"), "System1mAmpToneLut.h", "kSystem1mAmpToneLut", "Hz"),
        "master_vol": fit_knob_law(collect("master_vol", [0, 32, 64, 96, 127], "rmsDbfs"), "System1mMasterVolLut.h", "kSystem1mMasterVolLut", "dB"),
        "mix_osc1": fit_knob_law(collect("mix_osc1", [0, 21, 42, 64, 85, 106, 127], "rmsDbfs"), "System1mMixOsc1Lut.h", "kSystem1mMixOsc1Lut", "dB"),
    }
    cutoffs, res_vals = [16, 40, 64, 88, 112], [0, 32, 64, 96, 127]
    z_grid = [[float(jobs.get(f"lpf_2d_c{c}_r{r}", {}).get("sustainCentroidHz", 0.0)) for r in res_vals] for c in cutoffs]
    luts["lpf_2d_cutoff_x_res"] = fit_lut_2d(cutoffs, res_vals, z_grid)
    (REPORTS_DIR / "measured_luts.json").write_text(json.dumps(luts, indent=2), encoding="utf-8")

    clips = [tid for tid, hw in jobs.items() if hw.get("hasClipping") or hw.get("peakDbfs", -100) > -0.5]
    lines = [
        "# Roland SYSTEM-1m Hardware Reverse Engineering Report", "",
        f"- **Total Takes Analyzed**: {len(jobs)}",
        "- **Sample Rate / Format**: 96000 Hz / 32-bit float Stereo (USB Audio)",
        f"- **Clipping Takes**: {len(clips)} ({', '.join(clips) if clips else 'None'})", "",
        "| Parameter | Best Law | R2 | Min | Max | Exported Header |", "| :--- | :--- | ---: | ---: | ---: | :--- |",
    ]
    for name, data in luts.items():
        if name == "lpf_2d_cutoff_x_res":
            continue
        pts = data.get("points", [])
        vmin = min((p.get("measuredValue", 0.0) for p in pts), default=0.0)
        vmax = max((p.get("measuredValue", 0.0) for p in pts), default=0.0)
        hdr = Path(data.get("exportedCppLut", "")).name or "exported_luts"
        lines.append(f"| `{name}` | `{data.get('bestFamily', data.get('bestLaw', 'LUT'))}` | {data.get('bestR2', data.get('r2', 0.0)):.4f} | {vmin:.2f} | {vmax:.2f} | `{hdr}` |")
    (REPORTS_DIR / "SYSTEM1M_REVERSE_ENGINEERING_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run full 7-domain SYSTEM-1m reverse-engineering campaign")
    parser.add_argument("--domains", nargs="*", default=None)
    parser.add_argument("--midi-ch", type=int, default=1)
    parser.add_argument("--skip-capture", action="store_true")
    args = parser.parse_args()

    WAVS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    LUTS_DIR.mkdir(parents=True, exist_ok=True)
    if not args.skip_capture:
        takes = build_domain_takes(args.domains)
        recipe = {"device": "IN (SYSTEM-1m)", "outDevice": "OUT (SYSTEM-1m)", "midiOut": "SYSTEM-1m",
                  "midiCh": args.midi_ch, "sr": 96000, "bits": 32, "channels": 2, "settleMs": 100,
                  "skipPreflight": True, "probeIdentity": True, "resume": True, "takes": takes}
        rpath = WAVS_DIR / "campaign_recipe.json"
        rpath.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
        camp = run_cli(["capture-campaign", "--recipe", str(rpath), "--out-dir", str(WAVS_DIR), "--resume", "--format", "json"])
        print(f"Campaign finished: takeCount={camp.get('hw', {}).get('takeCount')}, errors={camp.get('hw', {}).get('errorCount')}")

    analysis_path = REPORTS_DIR / "campaign_analysis.json"
    run_cli(["--manifest", str(WAVS_DIR / "manifest.json"), "--format", "json", "--out", str(analysis_path)])
    build_reports(json.loads(analysis_path.read_text(encoding="utf-8")))
    print(f"Reports and LUTs generated in {REPORTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
