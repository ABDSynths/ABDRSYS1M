#!/usr/bin/env python3
"""Measure Roland SYSTEM-1 VST (VST2 rendered offline by REAPER) vs HW captures and Sys1mRenderCli.

Inputs:
  hw_captures/audit_fixups_20261226/<tid>.wav          HW captures (manifest may point to lvlfix wavs)
  hw_captures/audit_fixups_20261226/_renders_live_rcli/<tid>.wav   Sys1mRenderCli
  hw_captures/system1_vst_20261228/_renders_reaper_vst2/<tid>.wav  Roland VST2 (SYSTEM-1 Roland Cloud)

Outputs:
  hw_captures/reports/SYSTEM1_VST_MEASURE.json   (aggregates + slim per-take metrics)
  hw_captures/system1_vst_20261228/vst2_metrics.csv (one row per take)
Stdout: markdown tables.
"""

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_fixups_metrics import AUDIT, RCLI, analyze_file, group_of  # noqa: E402

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
VST2_DIR = ROOT / "hw_captures" / "system1_vst_20261228" / "_renders_reaper_vst2"
OUT_DIR = ROOT / "hw_captures" / "system1_vst_20261228"
REPORTS = ROOT / "hw_captures" / "reports"
JSON_OUT = REPORTS / "SYSTEM1_VST_MEASURE.json"
CSV_OUT = OUT_DIR / "vst2_metrics.csv"
PHASES = ("attack", "sustain", "tail")
GROUPS = ("golden", "onboard", "envelopes_portamento", "lfo", "filter_hpf_tone", "oscillator", "fx")
RMS_GATE = -80.0  # dBFS: below this a phase is treated as silent and excluded from shape comparison


def pct(a, b):
    if a is None or b is None or b == 0:
        return None
    return (a / b - 1.0) * 100.0


def fold_cents(f_src, f_hw):
    """Pitch error in cents, octave-folded (ratio mapped to 0.75..1.5) to ignore autocorrelation octave picks."""
    if not f_src or not f_hw or f_src <= 0 or f_hw <= 0:
        return None
    r = f_src / f_hw
    while r < 0.75:
        r *= 2.0
    while r >= 1.5:
        r /= 2.0
    return 1200.0 * math.log2(r)


def med(vals):
    v = [x for x in vals if x is not None]
    return float(np.median(v)) if v else None


def mean(vals):
    v = [x for x in vals if x is not None]
    return float(np.mean(v)) if v else None


def pctl(vals, q):
    v = [x for x in vals if x is not None]
    return float(np.percentile(v, q)) if v else None


def r1(x, n=2):
    return None if x is None else round(x, n)


def slim_metrics(m):
    """Drop the long pitch trajectory; keep everything else."""
    if m is None:
        return None
    if "error" in m:
        return m
    return {k: v for k, v in m.items() if k not in ("pitchTrajHz", "pitchTrajHopSec")}


def valid_phase(m, phase):
    if not m:
        return None
    d = m.get(phase)
    if not d or d.get("rmsDbfs") is None:
        return None
    return d


def analyze_take(tid, take, hw_path, hw_main_path, is_lvl, do_traj, do_lfo, src_filter=None):
    dur = float(take.get("durSec", 1.0))
    noff = float(take.get("noteOffSec", 0.6))
    paths = {
        "hw": hw_path,
        "hwmain": hw_main_path,
        "rcli": RCLI / f"{tid}.wav",
        "vst2": VST2_DIR / f"{tid}.wav",
    }
    out = {}
    for src, p in paths.items():
        if src_filter and src not in src_filter:
            continue
        if p is None or not p.exists():
            out[src] = None
            continue
        try:
            out[src] = analyze_file(p, dur, noff, do_traj=do_traj, do_lfo=do_lfo)
        except Exception as e:  # noqa: BLE001
            out[src] = {"error": str(e)}
    return out


def level_ref(srcs, phase, is_lvl):
    """HW reference level for a phase: manifest capture, or main capture for lvlfix takes when unclipped."""
    hw = valid_phase(srcs.get("hw"), phase)
    if not hw:
        return None, None
    if not is_lvl:
        return hw.get("rmsDbfs"), "hw"
    main = valid_phase(srcs.get("hwmain"), phase)
    if main and main.get("clipFrac") == 0.0 and main.get("rmsDbfs") is not None:
        return main.get("rmsDbfs"), "main"
    return None, "lvlfix-reduced"


def build_row(tid, group, is_lvl, is_pc, srcs):
    hw = srcs.get("hw") or {}
    rcli = srcs.get("rcli") or {}
    vst2 = srcs.get("vst2") or {}
    row = {"take_id": tid, "group": group, "levelFixed": int(is_lvl), "pc_take_excluded": int(is_pc)}
    for phase in PHASES:
        h = valid_phase(hw, phase)
        r = valid_phase(rcli, phase)
        v = valid_phase(vst2, phase)
        lref, lref_kind = level_ref(srcs, phase, is_lvl)
        row[f"level_ref_{phase}"] = lref_kind
        row[f"hw_rms_{phase}"] = r1(h.get("rmsDbfs")) if h else None
        row[f"rcli_rms_{phase}"] = r1(r.get("rmsDbfs")) if r else None
        row[f"vst2_rms_{phase}"] = r1(v.get("rmsDbfs")) if v else None
        row[f"d_vst2_hw_rms_{phase}"] = r1(v["rmsDbfs"] - lref) if (v and lref is not None) else None
        row[f"d_rcli_hw_rms_{phase}"] = r1(r["rmsDbfs"] - lref) if (r and lref is not None) else None
        # shape: manifest HW capture (shape does not depend on capture gain)
        h_shape = h if (h and h["rmsDbfs"] > RMS_GATE) else None
        r_shape = r if (r and r["rmsDbfs"] > RMS_GATE) else None
        v_shape = v if (v and v["rmsDbfs"] > RMS_GATE) else None
        row[f"d_vst2_hw_cent_pct_{phase}"] = r1(pct(v_shape["centroidHz"], h_shape["centroidHz"]) if (h_shape and v_shape) else None)
        row[f"d_rcli_hw_cent_pct_{phase}"] = r1(pct(r_shape["centroidHz"], h_shape["centroidHz"]) if (h_shape and r_shape) else None)
        row[f"cents_vst2_hw_{phase}"] = r1(fold_cents(v_shape["f0Hz"], h_shape["f0Hz"]) if (h_shape and v_shape) else None, 1)
        row[f"cents_rcli_hw_{phase}"] = r1(fold_cents(r_shape["f0Hz"], h_shape["f0Hz"]) if (h_shape and r_shape) else None, 1)
        row[f"hw_cent_{phase}"] = r1(h_shape["centroidHz"], 1) if h_shape else None
        row[f"vst2_cent_{phase}"] = r1(v_shape["centroidHz"], 1) if v_shape else None
        row[f"rcli_cent_{phase}"] = r1(r_shape["centroidHz"], 1) if r_shape else None
        row[f"hw_f0_{phase}"] = r1(h_shape["f0Hz"], 2) if h_shape else None
        row[f"vst2_f0_{phase}"] = r1(v_shape["f0Hz"], 2) if v_shape else None
        row[f"rcli_f0_{phase}"] = r1(r_shape["f0Hz"], 2) if r_shape else None
        row[f"hw_clip_{phase}"] = h.get("clipFrac") if h else None
        row[f"vst2_clip_{phase}"] = v.get("clipFrac") if v else None
        row[f"rcli_clip_{phase}"] = r.get("clipFrac") if r else None
        row[f"hw_peak_{phase}"] = h.get("peakDbfs") if h else None
        row[f"vst2_peak_{phase}"] = v.get("peakDbfs") if v else None
        row[f"rcli_peak_{phase}"] = r.get("peakDbfs") if r else None
        row[f"hw_lrCorr_{phase}"] = h.get("lrCorr") if h else None
        row[f"vst2_lrCorr_{phase}"] = v.get("lrCorr") if v else None
        row[f"rcli_lrCorr_{phase}"] = r.get("lrCorr") if r else None
        # temporal / modulation metrics (valid when the phase is not silent in the relevant source)
        row[f"hw_attackMs_{phase}"] = None  # only meaningful for attack; filled below
        for key in ("envModRateHz", "attackMs", "releaseMs", "decayTauMs", "fileRmsDbfs", "filePeakDbfs", "clipFraction"):
            row[f"hw_{key}"] = hw.get(key) if hw else None
            row[f"vst2_{key}"] = vst2.get(key) if vst2 else None
            row[f"rcli_{key}"] = rcli.get(key) if rcli else None
    del row["hw_attackMs_attack"], row["hw_attackMs_sustain"], row["hw_attackMs_tail"]
    return row


def aggregate(rows):
    """Aggregate metrics by (group, phase). Only rows with pc_take_excluded == 0."""
    out = {}
    for grp in GROUPS + ("ALL",):
        for phase in PHASES:
            sel = [r for r in rows if not r["pc_take_excluded"] and (grp == "ALL" or r["group"] == grp)]
            d_v = [r[f"d_vst2_hw_rms_{phase}"] for r in sel if r[f"d_vst2_hw_rms_{phase}"] is not None]
            d_r = [r[f"d_rcli_hw_rms_{phase}"] for r in sel if r[f"d_rcli_hw_rms_{phase}"] is not None]
            hw_rms = [r[f"hw_rms_{phase}"] for r in sel if r[f"hw_rms_{phase}"] is not None]
            v_rms = [r[f"vst2_rms_{phase}"] for r in sel if r[f"vst2_rms_{phase}"] is not None]
            rc_rms = [r[f"rcli_rms_{phase}"] for r in sel if r[f"rcli_rms_{phase}"] is not None]
            c_v = [r[f"d_vst2_hw_cent_pct_{phase}"] for r in sel if r[f"d_vst2_hw_cent_pct_{phase}"] is not None]
            c_r = [r[f"d_rcli_hw_cent_pct_{phase}"] for r in sel if r[f"d_rcli_hw_cent_pct_{phase}"] is not None]
            f_v = [r[f"cents_vst2_hw_{phase}"] for r in sel if r[f"cents_vst2_hw_{phase}"] is not None]
            f_r = [r[f"cents_rcli_hw_{phase}"] for r in sel if r[f"cents_rcli_hw_{phase}"] is not None]
            # phase envelopes not defined for every phase; use file-level values only where relevant
            env_v = [abs(r["vst2_envModRateHz"] - r["hw_envModRateHz"]) for r in sel
                     if phase == "sustain" and r.get("hw_envModRateHz") is not None and r.get("vst2_envModRateHz") is not None
                     and (r.get("hw_rms_sustain") or -999) > RMS_GATE and (r.get("vst2_rms_sustain") or -999) > RMS_GATE]
            env_r = [abs(r["rcli_envModRateHz"] - r["hw_envModRateHz"]) for r in sel
                     if phase == "sustain" and r.get("hw_envModRateHz") is not None and r.get("rcli_envModRateHz") is not None
                     and (r.get("hw_rms_sustain") or -999) > RMS_GATE and (r.get("rcli_rms_sustain") or -999) > RMS_GATE]
            rel_v = [abs(r["vst2_releaseMs"] - r["hw_releaseMs"]) for r in sel
                     if r.get("hw_releaseMs") is not None and r.get("vst2_releaseMs") is not None]
            rel_r = [abs(r["rcli_releaseMs"] - r["hw_releaseMs"]) for r in sel
                     if r.get("hw_releaseMs") is not None and r.get("rcli_releaseMs") is not None]
            att_v = [r["vst2_attackMs"] - r["hw_attackMs"] for r in sel
                     if r.get("hw_attackMs") is not None and r.get("vst2_attackMs") is not None]
            att_r = [r["rcli_attackMs"] - r["hw_attackMs"] for r in sel
                     if r.get("hw_attackMs") is not None and r.get("rcli_attackMs") is not None]
            a = {
                "n_takes": len(sel),
                "n_level": len(d_v),
                "hw_rms_med": r1(med(hw_rms)),
                "rcli_rms_med": r1(med(rc_rms)),
                "vst2_rms_med": r1(med(v_rms)),
                "d_vst2_hw_rms_med": r1(med(d_v)),
                "d_vst2_hw_rms_p10": r1(pctl(d_v, 10)),
                "d_vst2_hw_rms_p90": r1(pctl(d_v, 90)),
                "d_vst2_hw_rms_absmed": r1(med([abs(x) for x in d_v])),
                "d_rcli_hw_rms_med": r1(med(d_r)),
                "d_rcli_hw_rms_absmed": r1(med([abs(x) for x in d_r])),
                "d_vst2_rcli_rms_med": r1(med([r["vst2_rms_" + phase] - r["rcli_rms_" + phase] for r in sel
                                                if r.get("vst2_rms_" + phase) is not None and r.get("rcli_rms_" + phase) is not None])),
                "d_vst2_rcli_rms_absmed": r1(med([abs(r["vst2_rms_" + phase] - r["rcli_rms_" + phase]) for r in sel
                                                 if r.get("vst2_rms_" + phase) is not None and r.get("rcli_rms_" + phase) is not None])),
                "vst2_rms_within_1p5db_pct": r1(100.0 * np.mean([abs(x) <= 1.5 for x in d_v]), 1) if d_v else None,
                "vst2_rms_within_3db_pct": r1(100.0 * np.mean([abs(x) <= 3.0 for x in d_v]), 1) if d_v else None,
                "rcli_rms_within_3db_pct": r1(100.0 * np.mean([abs(x) <= 3.0 for x in d_r]), 1) if d_r else None,
                "n_cent": len(c_v),
                "d_vst2_hw_cent_med_pct": r1(med(c_v)),
                "d_vst2_hw_cent_absmed_pct": r1(med([abs(x) for x in c_v])),
                "d_rcli_hw_cent_med_pct": r1(med(c_r)),
                "d_rcli_hw_cent_absmed_pct": r1(med([abs(x) for x in c_r])),
                "vst2_cent_within_10pct": r1(100.0 * np.mean([abs(x) <= 10 for x in c_v]), 1) if c_v else None,
                "vst2_cent_within_25pct": r1(100.0 * np.mean([abs(x) <= 25 for x in c_v]), 1) if c_v else None,
                "rcli_cent_within_10pct": r1(100.0 * np.mean([abs(x) <= 10 for x in c_r]), 1) if c_r else None,
                "n_f0": len(f_v),
                "d_vst2_hw_f0_cents_absmed": r1(med([abs(x) for x in f_v]), 1),
                "d_rcli_hw_f0_cents_absmed": r1(med([abs(x) for x in f_r]), 1),
                "vst2_f0_within_10c": r1(100.0 * np.mean([abs(x) <= 10 for x in f_v]), 1) if f_v else None,
                "vst2_f0_within_25c": r1(100.0 * np.mean([abs(x) <= 25 for x in f_v]), 1) if f_v else None,
                "rcli_f0_within_10c": r1(100.0 * np.mean([abs(x) <= 10 for x in f_r]), 1) if f_r else None,
                "n_env": len(env_v) if phase == "sustain" else None,
                "d_vst2_hw_envrate_absmed_hz": r1(med(env_v), 3) if phase == "sustain" else None,
                "d_rcli_hw_envrate_absmed_hz": r1(med(env_r), 3) if phase == "sustain" else None,
                "n_attack": len(att_v) if phase == "sustain" else None,
                "d_vst2_hw_attack_med_ms": r1(med(att_v)) if phase == "sustain" else None,
                "d_rcli_hw_attack_med_ms": r1(med(att_r)) if phase == "sustain" else None,
                "n_release": len(rel_v),
                "d_vst2_hw_release_absmed_ms": r1(med(rel_v), 1),
                "d_rcli_hw_release_absmed_ms": r1(med(rel_r), 1),
            }
            if phase == "sustain":
                a["vst2_clip_takes"] = sum(1 for r in sel if (r.get("vst2_clip_sustain") or 0) > 0)
                a["hw_clip_takes"] = sum(1 for r in sel if (r.get("hw_clip_sustain") or 0) > 0)
                a["vst2_peak_med"] = r1(med([r["vst2_peak_sustain"] for r in sel if r.get("vst2_peak_sustain") is not None]))
                a["hw_peak_med"] = r1(med([r["hw_peak_sustain"] for r in sel if r.get("hw_peak_sustain") is not None]))
                lcd = [abs((r["vst2_lrCorr_sustain"] or 0) - (r["hw_lrCorr_sustain"] or 0)) for r in sel
                       if r.get("vst2_lrCorr_sustain") is not None and r.get("hw_lrCorr_sustain") is not None]
                a["d_vst2_hw_lrCorr_absmed"] = r1(med(lcd), 4)
            out[f"{grp}|{phase}"] = a
    return out


def classify(row):
    """Short label list of anomalies for the sustain phase (VST2 vs HW)."""
    tags = []
    d = row.get("d_vst2_hw_rms_sustain")
    hw = row.get("hw_rms_sustain")
    v = row.get("vst2_rms_sustain")
    if hw is None or v is None:
        return tags
    if hw > RMS_GATE and v <= RMS_GATE:
        tags.append("vst_silencio")
    elif v > RMS_GATE and hw <= RMS_GATE:
        tags.append("hw_silencio")
    elif d is not None and d <= -10:
        tags.append("vst_muy_bajo")
    elif d is not None and d >= 10:
        tags.append("vst_muy_alto")
    elif d is not None and abs(d) > 3:
        tags.append("nivel")
    c = row.get("d_vst2_hw_cent_pct_sustain")
    if c is not None and abs(c) > 25:
        tags.append("centroide")
    f = row.get("cents_vst2_hw_sustain")
    if f is not None and abs(f) > 25:
        tags.append("f0")
    if (row.get("vst2_clip_sustain") or 0) > 0 and (row.get("hw_clip_sustain") or 0) == 0:
        tags.append("clip_vst")
    return tags


def fmt(v, n=1, dash="-"):
    if v is None:
        return dash
    if isinstance(v, float):
        return f"{v:.{n}f}"
    return str(v)


def md_tables(agg, rows, meta):
    L = []
    L.append("### Tabla A. Delta global por fase (todas las tomas con CC, sin las 4 pc_long)\n")
    L.append("| Fase | n nivel | VST2 - HW (mediana dB) | p10..p90 | RCLI - HW (mediana dB) | VST2 - RCLI (mediana dB) | VST2 dentro +-3 dB % | RCLI dentro +-3 dB % |")
    L.append("|---|---:|---:|---|---:|---:|---:|---:|")
    for ph in PHASES:
        a = agg[f"ALL|{ph}"]
        L.append(f"| {ph} | {a['n_level']} | {fmt(a['d_vst2_hw_rms_med'], 2)} | {fmt(a['d_vst2_hw_rms_p10'], 1)} .. {fmt(a['d_vst2_hw_rms_p90'], 1)} | {fmt(a['d_rcli_hw_rms_med'], 2)} | {fmt(a['d_vst2_rcli_rms_med'], 2)} | {fmt(a['vst2_rms_within_3db_pct'])} | {fmt(a['rcli_rms_within_3db_pct'])} |")
    L.append("")
    L.append("### Tabla B. RMS y forma por bloque (fase sustain)\n")
    L.append("| Bloque | n | n nivel | HW dB | RCLI dB | VST2 dB | VST2-HW dB | RCLI-HW dB | VST2-RCLI dB (abs med) | VST2 dentro +-3 dB % | dCentroide VST2-HW % (med / abs med) | VST2 centro +-10% % | dCentroide RCLI-HW abs med % | f0 VST2-HW abs med c | VST2 f0 <=25c % | f0 RCLI-HW abs med c |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    for grp in GROUPS + ("ALL",):
        a = agg[f"{grp}|sustain"]
        L.append(f"| {grp} | {a['n_takes']} | {a['n_level']} | {fmt(a['hw_rms_med'])} | {fmt(a['rcli_rms_med'])} | {fmt(a['vst2_rms_med'])} | {fmt(a['d_vst2_hw_rms_med'], 2)} | {fmt(a['d_rcli_hw_rms_med'], 2)} | {fmt(a['d_vst2_rcli_rms_med'], 2)} ({fmt(a['d_vst2_rcli_rms_absmed'], 2)}) | {fmt(a['vst2_rms_within_3db_pct'])} | {fmt(a['d_vst2_hw_cent_med_pct'])} / {fmt(a['d_vst2_hw_cent_absmed_pct'])} | {fmt(a['vst2_cent_within_10pct'])} | {fmt(a['d_rcli_hw_cent_absmed_pct'])} | {fmt(a['d_vst2_hw_f0_cents_absmed'])} | {fmt(a['vst2_f0_within_25c'])} | {fmt(a['d_rcli_hw_f0_cents_absmed'])} |")
    L.append("")
    L.append("### Tabla C. Por bloque y fase: RMS (dB) y centroide / f0 (sustain detalle ya en Tabla B)\n")
    L.append("| Bloque | Fase | n nivel | VST2-HW med dB | p10..p90 | RCLI-HW med dB | dCent med % | abs med % | f0 abs med c |")
    L.append("|---|---|---:|---:|---|---:|---:|---:|---:|")
    for grp in GROUPS:
        for ph in PHASES:
            a = agg[f"{grp}|{ph}"]
            L.append(f"| {grp} | {ph} | {a['n_level']} | {fmt(a['d_vst2_hw_rms_med'], 2)} | {fmt(a['d_vst2_hw_rms_p10'], 1)} .. {fmt(a['d_vst2_hw_rms_p90'], 1)} | {fmt(a['d_rcli_hw_rms_med'], 2)} | {fmt(a['d_vst2_hw_cent_med_pct'])} | {fmt(a['d_vst2_hw_cent_absmed_pct'])} | {fmt(a['d_vst2_hw_f0_cents_absmed'])} |")
    L.append("")
    L.append("### Tabla D. Envolventes, LFO, clipping y correlacion LR (sustain, por bloque)\n")
    L.append("| Bloque | n env | LFO Hz abs diff med VST2-HW | LFO Hz abs diff med RCLI-HW | n rel | release abs diff med ms (VST2 / RCLI) | attack diff med ms (VST2 / RCLI) | tomas con clip VST2 / HW | pico med dB (HW / VST2) | LR corr abs diff med |")
    L.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---|")
    for grp in GROUPS + ("ALL",):
        a = agg[f"{grp}|sustain"]
        L.append(f"| {grp} | {fmt(a['n_env'], 0)} | {fmt(a['d_vst2_hw_envrate_absmed_hz'], 2)} | {fmt(a['d_rcli_hw_envrate_absmed_hz'], 2)} | {fmt(a['n_release'], 0)} | {fmt(a['d_vst2_hw_release_absmed_ms'])} / {fmt(a['d_rcli_hw_release_absmed_ms'])} | {fmt(a['d_vst2_hw_attack_med_ms'], 1)} / {fmt(a['d_rcli_hw_attack_med_ms'], 1)} | {a['vst2_clip_takes']} / {a['hw_clip_takes']} | {fmt(a['hw_peak_med'])} / {fmt(a['vst2_peak_med'])} | {fmt(a['d_vst2_hw_lrCorr_absmed'], 3)} |")
    L.append("")
    L.append("### Tabla E. Golden G01..G20 (RMS dBFS y centroide Hz, sustain: HW / RCLI / VST2)\n")
    L.append("| Toma | RMS HW / RCLI / VST2 | dRMS VST2-HW | Centroide HW / RCLI / VST2 Hz | dCent VST2-HW % | f0 VST2-HW c |")
    L.append("|---|---|---:|---|---:|---:|")
    for r in rows:
        if r["group"] != "golden" or r["pc_take_excluded"]:
            continue
        L.append(f"| {r['take_id']} | {fmt(r['hw_rms_sustain'])} / {fmt(r['rcli_rms_sustain'])} / {fmt(r['vst2_rms_sustain'])} | {fmt(r['d_vst2_hw_rms_sustain'], 2)} | {fmt(r['hw_cent_sustain'])} / {fmt(r['rcli_cent_sustain'])} / {fmt(r['vst2_cent_sustain'])} | {fmt(r['d_vst2_hw_cent_pct_sustain'])} | {fmt(r['cents_vst2_hw_sustain'])} |")
    L.append("")
    L.append("### Tabla F. LFO (barridos fix_lfo_*) en sustain\n")
    L.append("| Toma | HW LFO Hz | RCLI LFO Hz | VST2 LFO Hz | dCent VST2-HW % | dRMS VST2-HW dB |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for r in rows:
        if r["group"] != "lfo" or r["pc_take_excluded"]:
            continue
        L.append(f"| {r['take_id']} | {fmt(r['hw_envModRateHz'], 2)} | {fmt(r['rcli_envModRateHz'], 2)} | {fmt(r['vst2_envModRateHz'], 2)} | {fmt(r['d_vst2_hw_cent_pct_sustain'])} | {fmt(r['d_vst2_hw_rms_sustain'], 2)} |")
    L.append("")
    L.append("### Tabla G. FX (reverb / delay / crusher) en sustain y tail\n")
    L.append("| Toma | dRMS sustain VST2-HW | dRMS tail VST2-HW | dRMS tail RCLI-HW | dCent sustain VST2-HW % |")
    L.append("|---|---:|---:|---:|---:|")
    for r in rows:
        if r["group"] != "fx" or r["pc_take_excluded"]:
            continue
        L.append(f"| {r['take_id']} | {fmt(r['d_vst2_hw_rms_sustain'], 2)} | {fmt(r['d_vst2_hw_rms_tail'], 2)} | {fmt(r['d_rcli_hw_rms_tail'], 2)} | {fmt(r['d_vst2_hw_cent_pct_sustain'])} |")
    L.append("")
    L.append("### Tabla H. Tomas con PC onboard (fix_pc_*_long, excluidas de los agregados)\n")
    L.append("| Toma | RMS sustain HW / VST2 | dRMS sustain | dCent sustain % | Nota |")
    L.append("|---|---|---:|---:|---|")
    for r in rows:
        if not r["pc_take_excluded"]:
            continue
        L.append(f"| {r['take_id']} | {fmt(r['hw_rms_sustain'])} / {fmt(r['vst2_rms_sustain'])} | {fmt(r['d_vst2_hw_rms_sustain'], 2)} | {fmt(r['d_vst2_hw_cent_pct_sustain'])} | Sin Program Change en el render VST2 |")
    L.append("")
    # anomalies
    L.append("### Tabla I. Tomas atipicas (sustain, VST2 vs HW; |dRMS| > 3 dB, |dCent| > 25 %, |f0| > 25 c, silencios o clip)\n")
    L.append("| Toma | Bloque | dRMS dB | dCent % | f0 c | Etiquetas |")
    L.append("|---|---|---:|---:|---:|---|")
    tagged = []
    for r in rows:
        if r["pc_take_excluded"]:
            continue
        t = classify(r)
        if t:
            tagged.append((r, t))
    for r, t in tagged[:400]:
        L.append(f"| {r['take_id']} | {r['group']} | {fmt(r['d_vst2_hw_rms_sustain'], 2)} | {fmt(r['d_vst2_hw_cent_pct_sustain'])} | {fmt(r['cents_vst2_hw_sustain'])} | {', '.join(t)} |")
    L.append(f"\nTotal con alguna etiqueta: {len(tagged)} de {sum(1 for r in rows if not r['pc_take_excluded'])}.")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    recipe = json.loads((AUDIT / "recipe_all_merged.json").read_text(encoding="utf-8"))
    takes = recipe["takes"]
    man = json.loads((AUDIT / "manifest.json").read_text(encoding="utf-8"))
    man_jobs = {j["id"]: j for j in man.get("jobs", [])}
    sel = [t for t in takes if t.get("midiCc")]
    if args.only:
        sel = [t for t in sel if any(o in t["id"] for o in args.only)]
    if args.limit:
        sel = sel[: args.limit]
    rows = []
    missing = []
    for i, t in enumerate(sel):
        tid = t["id"]
        job = man_jobs.get(tid, {})
        hw_path = AUDIT / f"{tid}.wav"
        if job.get("wav") and Path(job["wav"]).exists():
            hw_path = Path(job["wav"])
        is_lvl = bool(job.get("levelFixed")) or ("lvlfix" in str(hw_path).replace("\\", "/"))
        hw_main = AUDIT / f"{tid}.wav"
        if not (hw_path.exists() and (RCLI / f"{tid}.wav").exists() and (VST2_DIR / f"{tid}.wav").exists()):
            missing.append(tid)
            continue
        need_traj = tid.startswith(("fix_penv", "fix_porta", "fix_fenv", "fix_selfosc", "fix_keytrack", "fix_lfo_pitch"))
        need_lfo = tid.startswith(("fix_lfo", "fix_G17", "fix_pc_", "fix_G"))
        is_pc = tid.startswith("fix_pc_")
        srcs = analyze_take(tid, t, hw_path, hw_main if is_lvl else None, is_lvl, need_traj, need_lfo)
        row = build_row(tid, group_of(tid), is_lvl, is_pc, srcs)
        row["_tags"] = classify(row)
        rows.append(row)
        if (i + 1) % 20 == 0:
            print(f"progress {i + 1}/{len(sel)}", flush=True)
    agg = aggregate(rows)
    meta = {
        "generated": "2026-12-28",
        "vst": "Roland SYSTEM-1 VST2 (SYSTEM-1 (Roland Cloud), C:/Program Files/Roland VS/SYSTEM-1/SYSTEM-1(VST2 64bit).dll) in REAPER v7.86 offline render, 96 kHz 24-bit stereo",
        "hw_dir": str(AUDIT),
        "rcli_dir": str(RCLI),
        "vst2_dir": str(VST2_DIR),
        "n_takes_with_cc": len(sel),
        "n_analyzed": len(rows),
        "missing": missing,
        "excluded_pc_takes": [r["take_id"] for r in rows if r["pc_take_excluded"]],
        "rms_gate_dbfs": RMS_GATE,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    cols = [k for k in rows[0].keys() if k != "_tags"] + ["tags"] if rows else []
    if rows:
        with CSV_OUT.open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=cols)
            wr.writeheader()
            for r in rows:
                r2 = {k: v for k, v in r.items() if k != "_tags"}
                r2["tags"] = ";".join(r["_tags"])
                wr.writerow(r2)
    slim_rows = [{k: v for k, v in r.items() if k != "_tags"} | {"tags": r["_tags"]} for r in rows]
    JSON_OUT.write_text(json.dumps({"meta": meta, "aggregates": agg, "takes": slim_rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(md_tables(agg, rows, meta))
    print(f"\nwrote {JSON_OUT} and {CSV_OUT}; analyzed {len(rows)} takes, missing {len(missing)}")


if __name__ == "__main__":
    main()
