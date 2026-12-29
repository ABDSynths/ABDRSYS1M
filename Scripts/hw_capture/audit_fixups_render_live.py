#!/usr/bin/env python3
"""Triple A/B renderer: Sys1mRenderCli + ABDRSYS1M.vst3 for audit_fixups_20261226 takes."""

import argparse
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
AUDIT = ROOT / "hw_captures" / "audit_fixups_20261226"
SNAP = AUDIT / "_source_snapshot"
CLI = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\ABDAudioLab_Cli_artefacts\Release\ABDAudioLab_Cli.exe")
RCLI = ROOT / "build-dsp" / "Release" / "Sys1mRenderCli.exe"
VST = ROOT / "build-dry" / "Release" / "ABDRSYS1M.vst3"
OUT_R = AUDIT / "_renders_live_rcli"
OUT_V = AUDIT / "_renders_live_vst3"
CAT_PATH = ROOT / "hw_captures" / "presets_corpus" / "onboard_presets_catalog.json"


def pf(s: str) -> float:
    return float(s.strip().rstrip("fF"))


def load_registry():
    txt = (SNAP / "ParameterRegistry.gen.h").read_text(encoding="utf-8")
    m = re.search(r"kParameters \{\{(.*?)\}\};", txt, re.S)
    params = []
    for row in re.finditer(r"\{\s*(\d+)u,\s*\"([^\"]+)\",\s*\"([^\"]+)\",\s*\"([^\"]+)\",\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*(-?\d+),\s*(-?\d+),\s*(\d+)u,\s*(true|false)\s*\}", m.group(1)):
        idx, pid, name, grp, mn, mx, dv, cc, syx, vt, disc = row.groups()
        params.append({
            "index": int(idx), "id": pid, "name": name, "group": grp,
            "min": pf(mn), "max": pf(mx), "default": pf(dv), "cc": int(cc),
            "valueType": int(vt), "isDiscrete": disc == "true",
        })
    m2 = re.search(r"kParamLaws \{\{(.*?)\}\};", txt, re.S)
    laws = []
    for row in re.finditer(r"\{\s*([^{}]+)\}", m2.group(1)):
        f = [x.strip() for x in row.group(1).split(",")]
        if len(f) < 15:
            continue
        laws.append({
            "wireMin": pf(f[0]), "wireMax": pf(f[1]), "wireZeroCenter": pf(f[2]),
            "hostMin": pf(f[3]), "hostMax": pf(f[4]), "hostDefault": pf(f[5]),
            "domainMin": pf(f[6]), "domainMax": pf(f[7]), "curveP0": pf(f[8]), "curveP1": pf(f[9]),
            "curveType": int(f[13].strip().rstrip("uU")), "hasWireZeroCenter": f[14].strip() == "true",
        })
    assert len(params) == 71, len(params)
    assert len(laws) == 71, len(laws)
    # LUTs: live engine uses ABDShared/Code/SynthEngines/Sys1m (B14/B18 regenerated LUTs)
    live_luts = Path(r"D:\desarrollos\ABDSynths\ABDShared\Code\SynthEngines\Sys1m\Sys1mLutTables.gen.h")
    lt = (live_luts if live_luts.exists() else SNAP / "Sys1mLutTables.gen.h").read_text(encoding="utf-8")
    def arr(name):
        mm = re.search(name + r" \{\{(.*?)\}\};", lt, re.S)
        return [pf(x) for x in re.findall(r"[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?f?", mm.group(1))]
    luts = {"lpf_cutoff": arr("kSys1mLpfCutoffLut"), "lfo_rate": arr("kSys1mLfoRateLut")}
    return params, laws, luts


PARAMS, LAWS, LUTS = load_registry()
BY_ID = {p["id"]: p for p in PARAMS}
BY_CC = {}
for p in PARAMS:
    if p["cc"] >= 0 and p["cc"] not in BY_CC:
        BY_CC[p["cc"]] = p


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lut_eval(lut, t):
    if not lut:
        return clamp(t, 0, 1)
    t = clamp(t, 0, 1)
    pos = t * (len(lut) - 1)
    i = int(pos)
    if i + 1 >= len(lut):
        return lut[-1]
    fr = pos - i
    return lut[i] + fr * (lut[i + 1] - lut[i])


def norm_to_domain(idx, t, lut=None):
    law = LAWS[idx]
    t = clamp(t, 0.0, 1.0)
    if law["curveType"] == 5 and lut:
        return lut_eval(lut, t)
    dmin, dmax = law["domainMin"], law["domainMax"]
    p0 = law["curveP0"] if law["curveP0"] > 0 else (dmin if dmin > 0 else 1.0)
    p1 = law["curveP1"] if law["curveP1"] != 0 else (math.log(dmax / dmin) if dmin > 0 and dmax > dmin else 1.0)
    phys = dmin + t * (dmax - dmin)
    ct = law["curveType"]
    if ct == 1:  # Exp
        exp1 = p0 * math.exp(p1)
        if abs(p0 - dmin) <= 1e-4 and abs(exp1 - dmax) / max(1.0, abs(dmax)) <= 0.02:
            phys = p0 * math.exp(p1 * t)
        else:
            den = math.exp(p1) - 1.0
            shaped = ((math.exp(p1 * t) - 1.0) / den) if abs(den) > 1e-9 else t
            phys = dmin + shaped * (dmax - dmin)
    elif ct == 2:  # Pow
        phys = dmin + (t ** p1) * (dmax - dmin)
    elif ct == 3 and dmin < 0 < dmax:
        if abs(t - 0.5) < 1e-7:
            return 0.0
        phys = dmin * ((0.5 - t) / 0.5) if t < 0.5 else dmax * ((t - 0.5) / 0.5)
    return clamp(phys, min(dmin, dmax), max(dmin, dmax))


def dom_to_host_norm(idx, d):
    p = PARAMS[idx]
    span = p["max"] - p["min"]
    t = (d - p["min"]) / span if abs(span) > 1e-12 else 0.0
    return clamp(t, 0.0, 1.0)


def cc_to_host_norm(idx, cc):
    p = PARAMS[idx]
    law = LAWS[idx]
    lut = LUTS.get(p["id"])
    if p["valueType"] == 2:  # choice
        mx = int(p["max"])
        if p["id"] == "voice_mode":
            opt = 1 if cc < 42 else (2 if cc < 85 else 0)
        else:
            opt = (cc * mx + 63) // 127
        return dom_to_host_norm(idx, float(clamp(opt, 0, mx)))
    if p["valueType"] == 3:  # bool
        thr = 1 if cc in (105, 106) else 64
        return dom_to_host_norm(idx, 1.0 if cc >= thr else 0.0)
    if law["hasWireZeroCenter"] and law["domainMin"] < 0 < law["domainMax"]:
        zc = law["wireZeroCenter"]
        if abs(cc - zc) < 1e-6:
            d = 0.0
        elif cc > zc:
            d = min(law["domainMax"], law["domainMax"] * ((cc - zc) / max(1.0, law["wireMax"] - zc)))
        else:
            eff_min = 1.0 if (law["wireMin"] == 0.0 and zc == 64.0) else law["wireMin"]
            d = max(law["domainMin"], law["domainMin"] * ((zc - max(eff_min, cc)) / max(1.0, zc - eff_min)))
        return dom_to_host_norm(idx, d)
    d = norm_to_domain(idx, cc / 127.0, lut)
    return dom_to_host_norm(idx, d)


# PRM map (mirrors Sys1mPrmLoader.h)
PRM_MAP = {
    "LFO_WAVE": ("lfo_wave", 2), "LFO_FADE": ("lfo_fade_time", 0), "LFO_RATE": ("lfo_rate", 0),
    "LFO_PITCH": ("lfo_pitch_depth", 1), "LFO_FLT": ("lfo_filter_depth", 1), "LFO_AMP": ("lfo_amp_depth", 1),
    "LFO_TRIG": ("lfo_key_trig", 3),
    "OSC1_WAVE": ("osc1_wave", 2), "OSC1_COLOR": ("osc1_color", 0), "OSC1_MOD": ("osc1_color_mod", 2),
    "OSC1_RANGE": ("osc1_range", 2), "OSC1_CRS_MOD": ("osc1_cross_mod", 0), "OSC1_EX": ("osc1_variant", 3),
    "OSC2_WAVE": ("osc2_wave", 2), "OSC2_COLOR": ("osc2_color", 0), "OSC2_MOD": ("osc2_color_mod", 2),
    "OSC2_RANGE": ("osc2_range", 2), "OSC2_TUNE": ("osc2_fine", 1), "OSC2_COARSE": ("osc2_coarse", 2),
    "OSC2_RING": ("osc2_ring", 3), "OSC2_SYNC": ("osc2_sync", 3), "OSC2_EX": ("osc2_variant", 3),
    "MIX_OSC1": ("mix_osc1", 0), "MIX_OSC2": ("mix_osc2", 0), "MIX_SUB_OSC": ("mix_sub", 0),
    "MIX_NOISE": ("mix_noise", 0), "MIX_OSC_TYPE": ("sub_type", 3), "MIX_NOISE_TYPE": ("noise_type", 3),
    "PIT_ENV": ("pitch_env_depth", 1), "PIT_ATK": ("pitch_env_attack", 0), "PIT_DCY": ("pitch_env_decay", 0),
    "FLT_LPF": ("lpf_cutoff", 0), "FLT_TYPE": ("lpf_type", 3), "FLT_RESO": ("lpf_res", 0),
    "FLT_HPF": ("hpf_cutoff", 0), "FLT_ENV": ("filter_env_depth", 1), "FLT_ATK": ("filter_attack", 0),
    "FLT_DCY": ("filter_decay", 0), "FLT_SUS": ("filter_sustain", 0), "FLT_REL": ("filter_release", 0),
    "FLT_KEY": ("filter_key_follow", 1),
    "AMP_ATK": ("amp_attack", 0), "AMP_DCY": ("amp_decay", 0), "AMP_SUS": ("amp_sustain", 0),
    "AMP_REL": ("amp_release", 0), "AMP_TONE": ("amp_tone", 1), "CRUSHER": ("amp_crusher", 0),
    "REVERB": ("reverb_level", 0), "DELAY": ("delay_level", 0), "DELAY_TM": ("delay_time", 0),
    "PORTAMENTO": ("portamento", 0), "LEGATO": ("legato", 3), "BEND_RANGE": ("bend_range", 2),
    "MOD_ASGN": ("mod_assign", 2), "TEMPO_SYNC": ("tempo_sync", 3),
}


def prm_to_host_norms(prm_path: Path):
    txt = prm_path.read_text(encoding="latin-1")
    norms = {}
    for line in txt.splitlines():
        m = re.match(r"([A-Z0-9_]+)\((-?\d+)\)", line.strip())
        if not m:
            continue
        key, v = m.group(1), int(m.group(2))
        if key == "MONO":
            # loader sets domain int directly (0=Poly / 1=Mono; 2=Unison)
            if "voice_mode" in BY_ID:
                p = BY_ID["voice_mode"]
                norms[p["index"]] = dom_to_host_norm(p["index"], float(v))
            continue
        if key == "CTRL_OCT":
            continue  # all onboard bank values are 0
        if key not in PRM_MAP:
            continue
        pid, kind = PRM_MAP[key]
        p = BY_ID[pid]
        idx = p["index"]
        if kind == 0:
            d = norm_to_domain(idx, clamp(v / 255.0, 0.0, 1.0), LUTS.get(pid))
        elif kind == 1:
            t = 0.5 if v == 128 else (0.5 * v / 128.0 if v < 128 else 0.5 + 0.5 * (v - 128) / 127.0)
            d = norm_to_domain(idx, t, LUTS.get(pid))
        elif kind == 2:
            d = float(v)
        else:
            d = 1.0 if v != 0 else 0.0
        norms[idx] = dom_to_host_norm(idx, d)
    return norms


def load_onboard_prm_map():
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))
    m = {}
    for p in cat["presets"]:
        prm = p.get("prm")
        if not prm:
            for t in p.get("takes", []):
                if t.get("prm"):
                    prm = t["prm"]
                    break
        m[p["pc"]] = Path(prm) if prm else None
    return m


ONBOARD_PRM = load_onboard_prm_map()


def load_takes():
    path = AUDIT / "recipe_all_merged.json"
    if not path.exists():
        # merge parts
        takes = []
        for p in sorted(AUDIT.glob("recipe_p*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            for t in d.get("takes", []):
                if "id" in t:
                    takes.append(t)
        return takes
    return json.loads(path.read_text(encoding="utf-8"))["takes"]


def take_ccs(take):
    return {int(x["cc"]): int(x["value"]) for x in take.get("midiCc", []) if "cc" in x and "value" in x}


def render_rcli(take, out: Path) -> None:
    if out.exists() and out.stat().st_size > 1000:
        return
    tid = take["id"]
    cmd = [str(RCLI), "--sr", "96000", "--dur-sec", str(take.get("durSec", 1.0)),
           "--midi-note", str(take.get("midiNote", 36)), "--note-off-sec", str(take.get("noteOffSec", 0.6)),
           "--velocity", str(take.get("velocity", 100)), "--transpose-st", "24", "--out", str(out)]
    if tid.startswith("fix_pc_"):
        pc = int(tid.split("_")[2])
        prm = ONBOARD_PRM.get(pc)
        if prm and prm.exists():
            cmd += ["--prm", str(prm)]
    else:
        for cc, val in sorted(take_ccs(take).items()):
            cmd += ["--midi-cc", f"{cc}={val}"]
    if take.get("midiEvents"):
        cmd += ["--midi-events-json", json.dumps(take["midiEvents"])]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError(f"RenderCli failed {tid}: {proc.returncode} {proc.stderr[:300]}")


def vst_params_for_take(take) -> list[tuple[int, float]]:
    tid = take["id"]
    vals: dict[int, float] = {}
    defaults = {p["index"]: dom_to_host_norm(p["index"], p["default"]) for p in PARAMS}
    if tid.startswith("fix_pc_"):
        pc = int(tid.split("_")[2])
        prm = ONBOARD_PRM.get(pc)
        vals = prm_to_host_norms(prm) if prm and prm.exists() else {}
        merged = dict(defaults)
        merged.update(vals)
        return sorted(merged.items())
    # param domain driven by CC semantics
    for cc, val in sorted(take_ccs(take).items()):
        if cc in (1, 11, 64):
            continue
        p = BY_CC.get(cc)
        if not p:
            continue
        vals[p["index"]] = cc_to_host_norm(p["index"], val)
    return sorted(vals.items())


def compensate_stepped(idx: int, t: float) -> float:
    """Compensate clap-wrapper VST3 bug: stepCount = range + 1 makes asClapValue use N+1."""
    p = PARAMS[idx]
    if p["isDiscrete"] or p["valueType"] == 3:
        rng = p["max"] - p["min"]
        if rng >= 1.0:
            return t * rng / (rng + 1.0)
    return t


def render_vst(take, out: Path, compensate: bool = False) -> None:
    if out.exists() and out.stat().st_size > 1000:
        return
    tid = take["id"]
    cmd = [str(CLI), "vst3", "render", "--plugin", str(VST), "--sr", "96000",
           "--dur-sec", str(take.get("durSec", 1.0)),
           "--midi-note", str(take.get("midiNote", 36) + 24),
           "--note-off-sec", str(take.get("noteOffSec", 0.6)),
           "--velocity", str(take.get("velocity", 100)),
           "--out", str(out), "--format", "json"]
    for idx, t in vst_params_for_take(take):
        if compensate:
            t = compensate_stepped(idx, t)
        cmd += ["--param", f"#{idx}={t:.6f}"]
    if take.get("midiEvents"):
        ev = []
        for e in take["midiEvents"]:
            e2 = dict(e)
            if e2.get("type") in ("noteOn", "noteOff") and "note" in e2:
                e2["note"] = int(e2["note"]) + 24
            ev.append(e2)
        cmd += ["--midi-events-json", json.dumps(ev)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError(f"VST3 render failed {tid}: {proc.returncode} {proc.stderr[:300]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--skip-vst", action="store_true")
    ap.add_argument("--skip-rcli", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--compensate-stepped", action="store_true")
    ap.add_argument("--vst-dir", default=None)
    args = ap.parse_args()
    out_v = Path(args.vst_dir) if args.vst_dir else OUT_V
    OUT_R.mkdir(parents=True, exist_ok=True)
    out_v.mkdir(parents=True, exist_ok=True)
    takes = load_takes()
    if args.only:
        takes = [t for t in takes if any(o in t["id"] for o in args.only)]
    if args.limit:
        takes = takes[:args.limit]
    ok_r = ok_v = fail_r = fail_v = 0
    for i, t in enumerate(takes):
        tid = t["id"]
        if not args.skip_rcli:
            try:
                render_rcli(t, OUT_R / f"{tid}.wav")
                ok_r += 1
            except Exception as e:
                fail_r += 1
                print("RCLI FAIL", tid, e, flush=True)
        if not args.skip_vst:
            try:
                render_vst(t, out_v / f"{tid}.wav", compensate=args.compensate_stepped)
                ok_v += 1
            except Exception as e:
                fail_v += 1
                print("VST FAIL", tid, e, flush=True)
        if (i + 1) % 20 == 0:
            print(f"progress {i+1}/{len(takes)} rcli ok={ok_r} fail={fail_r} vst ok={ok_v} fail={fail_v}", flush=True)
    print(f"DONE takes={len(takes)} rcli ok={ok_r} fail={fail_r} vst ok={ok_v} fail={fail_v}", flush=True)


if __name__ == "__main__":
    main()
