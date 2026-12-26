#!/usr/bin/env python3
"""Offline parity comparator: renders a candidate VST3 or C++20 CLI against saved 96 kHz SYSTEM-1m presets."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from capture_common import CAPTURES_DIR, REPORTS_DIR, SUITE_ROOT, resolve_capture_wav, run_cli

CATALOG_PATH = CAPTURES_DIR / "presets_corpus" / "golden_presets_catalog.json"
ONBOARD_CATALOG_PATH = CAPTURES_DIR / "presets_corpus" / "onboard_presets_catalog.json"
SPEC_PATH = SUITE_ROOT / "ABDShared" / "Contracts" / "roland_system1m_parameter_spec.json"
OUT_SW_DIR = CAPTURES_DIR / "presets_corpus" / "_sw_renders"


def build_cc_to_param_map() -> dict[int, dict[str, Any]]:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    cc_map: dict[int, dict[str, Any]] = {}
    for p in spec.get("parameters", []):
        if isinstance(p.get("cc"), int) and p["cc"] >= 0:
            cc_map[int(p["cc"])] = p
    return cc_map


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline VST3 or C++20 RenderCli comparator against saved 96 kHz presets")
    parser.add_argument("--vst3", type=Path, help="Path to candidate ABDRSYS1M.vst3")
    parser.add_argument("--render-cli", type=Path, help="Path to headless Sys1mRenderCli.exe")
    parser.add_argument("--subset", default="golden", choices=["golden", "onboard"])
    parser.add_argument("--base-only", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--list-corpus", action="store_true")
    parser.add_argument("--out", type=Path, default=REPORTS_DIR / "offline_preset_parity.json")
    args = parser.parse_args()

    cat_path = ONBOARD_CATALOG_PATH if args.subset == "onboard" else CATALOG_PATH
    if not cat_path.exists():
        print(f"ERROR: Missing {cat_path}. Run capture_system1m_presets.py first.", file=sys.stderr)
        return 2
    catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    if args.list_corpus:
        print(f"Golden Corpus: {catalog.get('presetCount')} presets, {catalog.get('takeCount')} takes")
        for p in catalog.get("presets", []):
            print(f"  - {p['id']:28s} ({len(p['takes'])} takes): {p['description']}")
        return 0
    if not args.vst3 and not args.render_cli:
        print("ERROR: Provide --vst3 or --render-cli (or use --list-corpus).", file=sys.stderr)
        return 2

    OUT_SW_DIR.mkdir(parents=True, exist_ok=True)
    cc_map = build_cc_to_param_map()
    results: list[dict[str, Any]] = []
    count = 0
    for preset in catalog.get("presets", []):
        for take in preset.get("takes", []):
            if args.base_only and not take["id"].endswith("_base"):
                continue
            if args.limit > 0 and count >= args.limit:
                break
            count += 1
            tid = take["id"]
            hw_wav = resolve_capture_wav(take["wav"])
            sw_wav = OUT_SW_DIR / f"{tid}_sw.wav"
            if args.render_cli:
                cc_args = [x for cc_s, cc_v in take.get("ccs", {}).items() for x in ("--midi-cc", f"{int(cc_s)}={int(cc_v)}")]
                tr_st = int(take.get("transposeSt", preset.get("transposeSt", 12 if args.subset == "onboard" else 24)))
                cmd = [str(args.render_cli), "--sr", "96000", "--dur-sec", str(take.get("durSec", 1.1)),
                       "--midi-note", str(take.get("midiNote", 36)), "--note-off-sec", str(take.get("noteOffSec", 0.85)),
                       "--velocity", "100", "--transpose-st", str(tr_st), *cc_args, "--out", str(sw_wav)]
                if take.get("midiEvents"):
                    cmd.extend(["--midi-events-json", json.dumps(take["midiEvents"])])
                proc = subprocess.run(cmd, capture_output=True, text=True)
                if proc.returncode != 0:
                    raise RuntimeError(f"Sys1mRenderCli failed ({proc.returncode}): {proc.stderr}")
            else:
                param_args = [x for cc_s, cc_v in take.get("ccs", {}).items()
                              if (p := cc_map.get(int(cc_s))) for x in ("--param", f"{p['id']}={int(cc_v) / 127.0:.5f}")]
                cmd = ["vst3", "render", "--plugin", str(args.vst3), "--sr", "96000", "--dur-sec", str(take.get("durSec", 1.1)),
                       "--midi-note", str(take.get("midiNote", 36)), "--note-off-sec", str(take.get("noteOffSec", 0.85)),
                       "--velocity", "100", *param_args, "--out", str(sw_wav), "--format", "json"]
                if take.get("midiEvents"):
                    cmd.extend(["--midi-events-json", json.dumps(take["midiEvents"])])
                run_cli(cmd)
            cmp_res = run_cli(["--mode", "compare", "--ref-wav", str(hw_wav), "--wav", str(sw_wav), "--normalize-gain", "--format", "json"])
            results.append({"id": tid, "preset": preset["id"], "compare": cmp_res.get("hw", cmp_res)})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"target": str(args.render_cli or args.vst3), "takeCount": len(results), "results": results}, indent=2), encoding="utf-8")
    print(f"Offline parity report written to: {args.out} ({len(results)} takes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
