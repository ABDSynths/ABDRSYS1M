#!/usr/bin/env python3
"""Capture 96 kHz stereo offline preset & variation corpus (Golden Known-State + Onboard PC 0..63) for Roland SYSTEM-1m."""

import argparse
import json
from typing import Any

from capture_common import CAPTURES_DIR, REPORTS_DIR, run_cli
from preset_archetypes import build_golden_archetypes
from system1m_recipes import BASE_CCS, cc_list

CORPUS_DIR = CAPTURES_DIR / "presets_corpus"
GOLDEN_DIR = CORPUS_DIR / "golden_known_state"
ONBOARD_DIR = CORPUS_DIR / "onboard_pc_00_63"


def build_golden_dataset() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    takes: list[dict[str, Any]] = []
    catalog: list[dict[str, Any]] = []
    for pid, desc, ov in build_golden_archetypes():
        full_ccs = {**BASE_CCS, **ov}
        entry: dict[str, Any] = {"id": pid, "description": desc, "baseCcs": {str(k): v for k, v in sorted(full_ccs.items())}, "takes": []}

        def add_take(sfx: str, ccs: dict[int, int], note: int = 36, dur: float = 1.1, off: float = 0.85, evs: list[dict[str, Any]] | None = None) -> None:
            tid = f"{pid}_{sfx}"
            t: dict[str, Any] = {"id": tid, "mode": "osc_character", "midiNote": note, "velocity": 100, "durSec": dur,
                                "noteOffSec": off, "startSec": 0.08, "midiCc": [{"cc": k, "value": v} for k, v in sorted(ccs.items())]}
            if ccs.get(47, 76) == 76 and note in (36, 48):
                t["nominalHz"] = 261.625565 if note == 36 else 523.251131
            if evs:
                t["midiEvents"] = evs
            takes.append(t)
            entry["takes"].append({"id": tid, "wav": str(GOLDEN_DIR / f"{tid}.wav"), "midiNote": note, "durSec": dur,
                                   "noteOffSec": off, "ccs": {str(k): v for k, v in sorted(ccs.items())}, "midiEvents": evs or []})

        add_take("base", full_ccs)
        add_take("var1_oct_up", full_ccs, note=48)
        add_take("var2_filter_sweep", full_ccs, dur=1.5, off=1.25, evs=[
            {"tSec": 0.02, "type": "noteOn", "note": 36, "velocity": 100}, {"tSec": 0.35, "type": "cc", "cc": 3, "value": 28},
            {"tSec": 0.70, "type": "cc", "cc": 3, "value": 112}, {"tSec": 1.05, "type": "cc", "cc": 3, "value": 48},
            {"tSec": 1.25, "type": "noteOff", "note": 36, "velocity": 0}])
        v3 = {**full_ccs, 50: (full_ccs[50] + 64) % 128, 115: 127 if full_ccs[115] == 0 else 0}
        add_take("var3_color_slope", v3)
        ev4 = ([{"tSec": 0.02 + i * 0.02, "type": "noteOn", "note": n, "velocity": 95} for i, n in enumerate((36, 39, 43, 46))] +
               [{"tSec": 1.20 + i * 0.01, "type": "noteOff", "note": n, "velocity": 0} for i, n in enumerate((36, 39, 43, 46))])
               if full_ccs[119] == 127 else [
                   {"tSec": 0.02, "type": "noteOn", "note": 36, "velocity": 100}, {"tSec": 0.42, "type": "noteOn", "note": 48, "velocity": 100},
                   {"tSec": 0.46, "type": "noteOff", "note": 36, "velocity": 0}, {"tSec": 0.85, "type": "noteOn", "note": 31, "velocity": 100},
                   {"tSec": 0.89, "type": "noteOff", "note": 48, "velocity": 0}, {"tSec": 1.25, "type": "noteOff", "note": 31, "velocity": 0}])
        add_take("var4_chord_or_glide", full_ccs, dur=1.5, off=1.25, evs=ev4)
        catalog.append(entry)
    return takes, {"schemaVersion": "1.0.0", "presetCount": len(catalog), "takeCount": len(takes), "presets": catalog}


def capture_onboard_dataset(midi_ch: int) -> None:
    ONBOARD_DIR.mkdir(parents=True, exist_ok=True)
    base_takes = [{"id": f"pc_{pc:02d}_base", "mode": "osc_character", "midiPc": pc, "midiCc": [], "settleMs": 160,
                   "midiNote": 48, "velocity": 100, "durSec": 1.3, "noteOffSec": 0.90, "startSec": 0.08} for pc in range(64)]
    recipe = {"device": "IN (SYSTEM-1m)", "outDevice": "OUT (SYSTEM-1m)", "midiOut": "SYSTEM-1m", "midiCh": midi_ch,
              "sr": 96000, "bits": 32, "channels": 2, "settleMs": 160, "skipPreflight": True, "probeIdentity": False, "resume": True, "takes": base_takes}
    rpath = ONBOARD_DIR / "onboard_base_recipe.json"
    rpath.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
    camp = run_cli(["capture-campaign", "--recipe", str(rpath), "--out-dir", str(ONBOARD_DIR), "--resume", "--format", "json"])
    non_silent = {t.get("id") for t in camp.get("hw", {}).get("takes", []) if t.get("valid") and not t.get("isSilent") and t.get("rmsDbfs", -144.0) > -70.0}
    sel: list[int] = []
    for bank in range(8):
        sel.extend([pc for pc in range(bank * 8, (bank + 1) * 8) if f"pc_{pc:02d}_base" in non_silent][:2])
    var_takes = []
    for pc in sel:
        var_takes += [
            {"id": f"pc_{pc:02d}_v1_low_oct", "mode": "osc_character", "midiPc": pc, "midiCc": [], "settleMs": 160, "midiNote": 36, "velocity": 100, "durSec": 1.3, "noteOffSec": 0.90, "startSec": 0.08},
            {"id": f"pc_{pc:02d}_v2_dark_res", "mode": "osc_character", "midiPc": pc, "midiCc": [{"cc": 3, "value": 42}, {"cc": 9, "value": 92}], "settleMs": 160, "midiNote": 48, "velocity": 100, "durSec": 1.3, "noteOffSec": 0.90, "startSec": 0.08},
        ]
    all_recipe = {**recipe, "takes": base_takes + var_takes}
    apath = ONBOARD_DIR / "onboard_all_recipe.json"
    apath.write_text(json.dumps(all_recipe, indent=2), encoding="utf-8")
    run_cli(["capture-campaign", "--recipe", str(apath), "--out-dir", str(ONBOARD_DIR), "--resume", "--format", "json"])


def main() -> int:
    p = argparse.ArgumentParser(description="Capture offline presets + variations corpus for Roland SYSTEM-1m")
    p.add_argument("--midi-ch", type=int, default=1)
    p.add_argument("--skip-golden", action="store_true")
    p.add_argument("--skip-onboard", action="store_true")
    args = p.parse_args()
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    ONBOARD_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not args.skip_golden:
        takes, cat = build_golden_dataset()
        (CORPUS_DIR / "golden_presets_catalog.json").write_text(json.dumps(cat, indent=2), encoding="utf-8")
        rpath = GOLDEN_DIR / "golden_recipe.json"
        rpath.write_text(json.dumps({"device": "IN (SYSTEM-1m)", "outDevice": "OUT (SYSTEM-1m)", "midiOut": "SYSTEM-1m", "midiCh": args.midi_ch,
                                     "sr": 96000, "bits": 32, "channels": 2, "settleMs": 100, "skipPreflight": True, "probeIdentity": True, "resume": True, "takes": takes}, indent=2), encoding="utf-8")
        run_cli(["capture-campaign", "--recipe", str(rpath), "--out-dir", str(GOLDEN_DIR), "--resume", "--format", "json"])
        run_cli(["--manifest", str(GOLDEN_DIR / "manifest.json"), "--format", "json", "--out", str(REPORTS_DIR / "golden_presets_analysis.json")])
    if not args.skip_onboard:
        capture_onboard_dataset(args.midi_ch)
        run_cli(["--manifest", str(ONBOARD_DIR / "manifest.json"), "--format", "json", "--out", str(REPORTS_DIR / "onboard_presets_analysis.json")])
    cc_args = [x for item in cc_list() for x in ("--midi-cc", f"{item['cc']}={item['value']}")]
    run_cli(["record", "--device", "IN (SYSTEM-1m)", "--midi-out", "SYSTEM-1m", "--midi-ch", str(args.midi_ch), "--midi-pc", "0",
             "--dur-sec", "0.2", "--sr", "96000", "--channels", "2", "--bits", "32f", "--settle-ms", "140", *cc_args,
             "--out", str(CORPUS_DIR / "_hw_reset_init.wav"), "--format", "json"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
