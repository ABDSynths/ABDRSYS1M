#!/usr/bin/env python3
"""Offline forensic metrics for triple A/B: HW vs Sys1mRenderCli vs ABDRSYS1M.vst3."""

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
AUDIT = ROOT / "hw_captures" / "audit_fixups_20261226"
RCLI = AUDIT / "_renders_live_rcli"
VST = AUDIT / "_renders_live_vst3"
VSTC = AUDIT / "_renders_live_vst3"  # live VST3 without compensation (B01 fixed)
REPORTS = ROOT / "hw_captures" / "reports"
AB_LISTEN = REPORTS / "ab_listen"


def db(v: float) -> float:
    return 20.0 * math.log10(max(v, 1e-12))


def load_wav(path: Path):
    a, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return a, int(sr)


def seg_of(a, sr, t0, t1):
    i0 = max(0, min(len(a), int(round(t0 * sr))))
    i1 = max(i0 + 16, min(len(a), int(round(t1 * sr))))
    return a[i0:i1]


def basic_metrics(a, sr, t0, t1):
    seg = seg_of(a, sr, t0, t1)
    if len(seg) < 32:
        return None
    L, R = seg[:, 0], seg[:, 1]
    mono = 0.5 * (L + R)
    mid = mono
    side = 0.5 * (L - R)
    rms = float(np.sqrt(np.mean(mid ** 2)))
    peak = float(np.max(np.abs(seg)))
    # FFT power metrics
    n = len(mono)
    w = np.hanning(n)
    X = np.fft.rfft(mono * w)
    pw = (np.abs(X) ** 2) + 1e-20
    f = np.fft.rfftfreq(n, 1.0 / sr)
    tot = float(pw.sum())
    cen = float((f * pw).sum() / tot)
    bands = {"sub": (20, 120), "low": (120, 400), "mid": (400, 2000), "high": (2000, 8000), "air": (8000, 20000)}
    bdb = {}
    for k, (lo, hi) in bands.items():
        m = (f >= lo) & (f < hi)
        bdb[k] = round(10.0 * math.log10(max(float(pw[m].sum()) / tot, 1e-12)), 2)
    # spectral slope / HF balance
    side_rms = float(np.sqrt(np.mean(side ** 2)))
    corr = float(np.corrcoef(L, R)[0, 1]) if np.std(L) > 1e-12 and np.std(R) > 1e-12 else 1.0
    return {
        "rmsDbfs": round(db(rms), 2),
        "peakDbfs": round(db(peak), 2),
        "clipFrac": round(float(np.mean(np.abs(seg) > 0.999)), 6),
        "centroidHz": round(cen, 1),
        "sideDbfs": round(db(side_rms), 2),
        "midSideDb": round(db(rms) - db(side_rms), 2),
        "lrCorr": round(corr, 4),
        "bands": bdb,
    }


def f0_autocorr(a, sr, t0, t1, fmin=40.0, fmax=4000.0):
    seg = seg_of(a, sr, t0, t1)
    x = 0.5 * (seg[:, 0] + seg[:, 1])
    x = x - np.mean(x)
    if np.max(np.abs(x)) < 1e-7:
        return 0.0
    n = len(x)
    nfft = 1 << int(math.ceil(math.log2(2 * n)))
    X = np.fft.rfft(x, nfft)
    acf = np.fft.irfft(X * np.conj(X), nfft)[:n]
    acf /= max(acf[0], 1e-18)
    lo = max(1, int(sr / fmax))
    hi = min(n - 2, int(sr / fmin))
    if hi <= lo + 2:
        return 0.0
    sub = acf[lo:hi]
    k = int(np.argmax(sub)) + lo
    if k <= 1 or k >= n - 1:
        return 0.0
    y0, y1, y2 = acf[k - 1], acf[k], acf[k + 1]
    den = (y0 - 2 * y1 + y2)
    d = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
    lag = k + max(-1.0, min(1.0, d))
    return sr / lag if lag > 0 else 0.0


def env_curve(a, sr, t0=0.0, t1=None, frame_ms=4.0):
    seg = seg_of(a, sr, t0, t1 if t1 is not None else len(a) / sr)
    mono = 0.5 * (seg[:, 0] + seg[:, 1])
    fl = max(8, int(round(sr * frame_ms / 1000.0)))
    nfr = len(mono) // fl
    if nfr < 4:
        return np.array([0.0]), fl / sr
    e = np.sqrt(np.mean(mono[: nfr * fl].reshape(nfr, fl) ** 2, axis=1))
    # 3-frame smooth
    if len(e) >= 3:
        e = np.convolve(e, np.ones(3) / 3.0, mode="same")
    return e, fl / sr


def lfo_rate_from_env(a, sr, t0, t1, fmin=0.1, fmax=60.0):
    e, dt = env_curve(a, sr, t0, t1, frame_ms=1.0)
    if len(e) < 32:
        return 0.0, 0.0
    e = e - np.mean(e)
    w = np.hanning(len(e))
    X = np.abs(np.fft.rfft(e * w))
    f = np.fft.rfftfreq(len(e), dt)
    m = (f >= fmin) & (f <= fmax)
    if not np.any(m):
        return 0.0, 0.0
    idx = int(np.argmax(X[m]))
    fr = f[m][idx]
    # modulation depth: p95-p05 over p50
    return float(fr), 0.0


def frame_centroids(a, sr, t0, t1, frame=2048, hop=512):
    seg = seg_of(a, sr, t0, t1)
    x = 0.5 * (seg[:, 0] + seg[:, 1])
    out = []
    w = np.hanning(frame)
    for i in range(0, max(0, len(x) - frame), hop):
        s = x[i:i + frame]
        if np.sqrt(np.mean(s ** 2)) < 1e-5:
            continue
        X = np.abs(np.fft.rfft(s * w)) ** 2 + 1e-20
        f = np.fft.rfftfreq(frame, 1.0 / sr)
        out.append(float((f * X).sum() / X.sum()))
    if not out:
        return None
    arr = np.array(out)
    return {"p05": round(float(np.percentile(arr, 5)), 1), "p50": round(float(np.percentile(arr, 50)), 1),
            "p95": round(float(np.percentile(arr, 95)), 1)}


def analyze_file(path: Path, dur: float, note_off: float, do_traj: bool = True, do_lfo: bool = True):
    a, sr = load_wav(path)
    out: dict[str, Any] = {}
    # phases
    phases = {
        "attack": (0.0, min(max(0.05, 0.25 * note_off), dur)),
        "sustain": (max(0.05, 0.55 * note_off), min(dur, max(0.06, 0.95 * note_off))),
        "tail": (min(dur - 0.01, note_off + 0.15), min(dur, note_off + 2.0)),
    }
    for name, (t0, t1) in phases.items():
        if t1 - t0 < 0.03:
            out[name] = None
            continue
        m = basic_metrics(a, sr, t0, t1)
        if m:
            m["f0Hz"] = round(f0_autocorr(a, sr, t0, t1), 2)
            m["frameCentroid"] = frame_centroids(a, sr, t0, t1)
        out[name] = m
    # whole-file peak/clip detection
    out["filePeakDbfs"] = round(db(float(np.max(np.abs(a)))), 2)
    out["fileRmsDbfs"] = round(db(float(np.sqrt(np.mean(a ** 2)))), 2)
    out["clipFraction"] = round(float(np.mean(np.abs(a) > 0.999)), 6)
    # envelope metrics relative to whole file
    e, dt = env_curve(a, sr, 0.0, dur, frame_ms=2.0)
    if len(e) > 4 and float(np.max(e)) > 1e-6:
        pk = float(np.max(e[: max(1, int(note_off / dt))])) if note_off > 0.02 else float(np.max(e))
        thr = max(1e-5, 0.01 * pk)
        on_idx = int(np.argmax(e > thr))
        # attack: onset to 90% of max before noteOff
        end_a = max(1, min(len(e), int(note_off / dt))) if note_off > 0.05 else len(e)
        pk_idx = int(np.argmax(e[:end_a]))
        ata = end_a
        for i in range(pk_idx, end_a):
            if e[i] >= 0.9 * pk:
                ata = i
                break
        out["attackMs"] = round(max(0.0, (ata - on_idx) * dt * 1000.0), 2)
        out["peakEnvDbfs"] = round(db(pk), 2)
        # decay tau: fit dB slope from peak_idx+? until noteOff, when falling
        if pk_idx + 8 < end_a:
            seg_e = e[pk_idx:end_a]
            if float(np.max(seg_e)) > 0:
                ids = np.where(seg_e < 0.9 * pk)[0]
                if len(ids) > 4:
                    t_start = pk_idx + int(ids[0])
                    t_end = min(end_a, t_start + int(0.8 / dt))
                    ee = np.maximum(e[t_start:t_end], 1e-9)
                    tt = np.arange(len(ee)) * dt
                    # linear fit dB vs time over range peak-1dB .. peak-30dB
                    dbv = 20 * np.log10(ee)
                    mask = (dbv < db(pk) - 0.5) & (dbv > db(pk) - 30.0)
                    if np.sum(mask) > 3:
                        k, b = np.polyfit(tt[mask], dbv[mask], 1)
                        if k < -0.1:
                            out["decayTauMs"] = round(-8.6858896 / k * 1000.0, 1)
        # release: noteOff to 20 dB drop below sustain level (env at noteOff)
        off_idx = int(note_off / dt)
        if off_idx < len(e) - 3:
            lvl0 = float(e[min(off_idx, len(e) - 1)])
            if lvl0 > 1e-4:
                tgt = lvl0 * 0.1
                rel_idx = None
                for i in range(off_idx, len(e)):
                    if e[i] <= tgt:
                        rel_idx = i
                        break
                if rel_idx is not None:
                    out["releaseMs"] = round((rel_idx - off_idx) * dt * 1000.0, 1)
    # LFO rate via modulation envelope in sustain window (for takes with modulation)
    out["envModRateHz"] = None
    if do_lfo:
        t0 = max(0.05, 0.15 * note_off)
        t1 = max(t0 + 0.3, 0.9 * note_off)
        fr, _ = lfo_rate_from_env(a, sr, t0, t1, 0.1, 80.0)
        out["envModRateHz"] = round(fr, 3)
    if not do_traj:
        out["pitchTrajHz"] = []
        out["pitchTrajHopSec"] = 0.0
        return out
    # instantaneous pitch trajectory via frame FFT peak (for pitch env / portamento / filter env)
    seg = seg_of(a, sr, 0.0, min(dur, note_off + 0.2))
    x = 0.5 * (seg[:, 0] + seg[:, 1])
    fl = 3840
    hop = 960
    traj = []
    wf = np.hanning(fl)
    for i in range(0, max(0, len(x) - fl), hop):
        s = x[i:i + fl]
        if np.sqrt(np.mean(s ** 2)) < 1e-6:
            traj.append(0.0)
            continue
        X = np.abs(np.fft.rfft(s * wf))
        f = np.fft.rfftfreq(fl, 1.0 / sr)
        m = (f >= 30.0) & (f <= 18000.0)
        if not np.any(m):
            traj.append(0.0)
            continue
        idx = int(np.argmax(X[m]))
        k = int(np.where(m)[0][idx])
        # parabolic refine
        if 0 < k < len(X) - 1:
            y0, y1, y2 = math.log(X[k - 1] + 1e-20), math.log(X[k] + 1e-20), math.log(X[k + 1] + 1e-20)
            den = y0 - 2 * y1 + y2
            d = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
            fr = (k + max(-0.5, min(0.5, d))) * sr / fl
        else:
            fr = f[k]
        traj.append(float(fr))
    out["pitchTrajHz"] = [round(v, 2) for v in traj[:300]]
    out["pitchTrajHopSec"] = round(hop / sr, 5)
    return out


def group_of(tid: str) -> str:
    if tid.startswith("fix_G"):
        return "golden"
    if tid.startswith("fix_pc_"):
        return "onboard"
    if tid.startswith("fix_amp_") or tid.startswith("fix_penv_") or tid.startswith("fix_fenv_") or tid.startswith("fix_porta"):
        return "envelopes_portamento"
    if tid.startswith("fix_lfo_"):
        return "lfo"
    if tid.startswith("fix_hpf") or tid.startswith("fix_lpf") or tid.startswith("fix_keytrack") or tid.startswith("fix_selfosc") or tid.startswith("fix_amp_tone") or tid.startswith("fix_tone"):
        return "filter_hpf_tone"
    if tid.startswith("fix_osc") or tid.startswith("fix_pwm") or tid.startswith("fix_color") or tid.startswith("fix_xmod") or tid.startswith("fix_ring") or tid.startswith("fix_sync") or tid.startswith("fix_sub") or tid.startswith("fix_noise"):
        return "oscillator"
    if tid.startswith("fix_delay") or tid.startswith("fix_reverb") or tid.startswith("fix_fx") or tid.startswith("fix_crusher"):
        return "fx"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-loops", action="store_true")
    args = ap.parse_args()
    recipe = json.loads((AUDIT / "recipe_all_merged.json").read_text(encoding="utf-8"))
    takes = {t["id"]: t for t in recipe["takes"]}
    # manifest may point fixed takes to lvlfix dir
    man_path = AUDIT / "manifest.json"
    man_jobs = {}
    if man_path.exists():
        m = json.loads(man_path.read_text(encoding="utf-8"))
        for j in m.get("jobs", []):
            man_jobs[j["id"]] = j
    results = {}
    rows = []
    for tid, take in takes.items():
        hw_path = AUDIT / f"{tid}.wav"
        if tid in man_jobs and man_jobs[tid].get("wav"):
            p = Path(man_jobs[tid]["wav"])
            if p.exists():
                hw_path = p
        if not hw_path.exists():
            continue
        # lvlfix = recaptura a nivel reducido (misma receta MIDI/PRM, ganancia de captura menor)
        is_lvl = bool(man_jobs.get(tid, {}).get("levelFixed")) or ("lvlfix" in str(hw_path).replace("\\", "/"))
        main_path = AUDIT / f"{tid}.wav"
        dur = float(take.get("durSec", 1.0))
        noff = float(take.get("noteOffSec", 0.6))
        sources = {"hw": hw_path, "rcli": RCLI / f"{tid}.wav", "vst": VST / f"{tid}.wav",
                   "vstcorr": VSTC / f"{tid}.wav"}
        if is_lvl and main_path.exists():
            sources["hwp"] = main_path
        entry = {"group": group_of(tid), "sources": {}, "levelFixed": is_lvl}
        need_traj = tid.startswith(("fix_penv", "fix_porta", "fix_fenv", "fix_selfosc", "fix_keytrack", "fix_lfo_pitch"))
        need_lfo = tid.startswith(("fix_lfo", "fix_G17", "fix_pc_", "fix_G"))
        for src, p in sources.items():
            if not p.exists():
                entry["sources"][src] = None
                continue
            try:
                entry["sources"][src] = analyze_file(p, dur, noff, do_traj=need_traj, do_lfo=need_lfo)
            except Exception as e:
                entry["sources"][src] = {"error": str(e)}
        results[tid] = entry
        hwp_src = entry["sources"].get("hwp")
        for phase in ("attack", "sustain", "tail"):
            row = {"group": entry["group"], "take_id": tid, "phase": phase}
            vals = {}
            for src in ("hw", "rcli", "vst", "vstcorr"):
                s = entry["sources"].get(src)
                d = s.get(phase) if isinstance(s, dict) else None
                vals[src] = d
                for key in ("rmsDbfs", "peakDbfs", "clipFrac", "centroidHz", "f0Hz", "sideDbfs", "lrCorr", "midSideDb"):
                    row[f"{src}_{key}"] = d.get(key) if d else None
                for b in ("sub", "low", "mid", "high", "air"):
                    row[f"{src}_{b}Db"] = d["bands"][b] if d else None
            def delta(src, key, other="hw"):
                x, y = vals.get(src), vals.get(other)
                if not x or not y:
                    return None
                a_, b_ = x.get(key), y.get(key)
                if a_ is None or b_ is None:
                    return None
                return round(a_ - b_, 3)
            row["rcli_minus_hw_rmsDb"] = delta("rcli", "rmsDbfs")
            row["vst_minus_hw_rmsDb"] = delta("vst", "rmsDbfs")
            row["rcli_minus_hw_centroidPct"] = round((vals["rcli"]["centroidHz"] / vals["hw"]["centroidHz"] - 1) * 100, 2) if vals.get("rcli") and vals.get("hw") and vals["hw"].get("centroidHz") else None
            row["vst_minus_hw_centroidPct"] = round((vals["vst"]["centroidHz"] / vals["hw"]["centroidHz"] - 1) * 100, 2) if vals.get("vst") and vals.get("hw") and vals["hw"].get("centroidHz") else None
            row["vst_minus_rcli_rmsDb"] = delta("vst", "rmsDbfs", "rcli")
            row["vstcorr_minus_hw_rmsDb"] = delta("vstcorr", "rmsDbfs")
            row["vstcorr_minus_hw_centroidPct"] = round((vals["vstcorr"]["centroidHz"] / vals["hw"]["centroidHz"] - 1) * 100, 2) if vals.get("vstcorr") and vals.get("hw") and vals["hw"].get("centroidHz") else None
            row["vstcorr_minus_rcli_rmsDb"] = delta("vstcorr", "rmsDbfs", "rcli")
            row["vstcorr_minus_rcli_centroidPct"] = round((vals["vstcorr"]["centroidHz"] / vals["rcli"]["centroidHz"] - 1) * 100, 2) if vals.get("vstcorr") and vals.get("rcli") and vals["rcli"].get("centroidHz") else None
            # --- referencia de nivel: las capturas lvlfix estan a nivel reducido ---
            d_main = hwp_src.get(phase) if isinstance(hwp_src, dict) else None
            main_clip = d_main.get("clipFrac") if d_main else None
            row["hw_level_fixed"] = 1 if is_lvl else 0
            if not is_lvl:
                level_ref, comparable, ref_rms, ref_clip = "hw", True, row["hw_rmsDbfs"], row.get("hw_clipFrac")
            elif d_main is not None and main_clip is not None and main_clip == 0.0 and d_main.get("rmsDbfs") is not None:
                level_ref, comparable, ref_rms, ref_clip = "main", True, d_main["rmsDbfs"], main_clip
            else:
                level_ref, comparable, ref_rms, ref_clip = "lvlfix-reduced", False, row["hw_rmsDbfs"], main_clip
            row["level_ref"] = level_ref
            row["levelref_comparable"] = 1 if comparable else 0
            row["levelref_rmsDbfs"] = ref_rms
            row["levelref_clipFrac"] = ref_clip
            row["hwmain_rmsDbfs"] = d_main.get("rmsDbfs") if d_main else None
            row["hwmain_peakDbfs"] = d_main.get("peakDbfs") if d_main else None
            row["hwmain_clipFrac"] = main_clip
            for src in ("rcli", "vst", "vstcorr"):
                sv = vals.get(src)
                ok_main = bool(sv and d_main and sv.get("rmsDbfs") is not None and d_main.get("rmsDbfs") is not None)
                row[f"{src}_minus_hwmain_rmsDb"] = round(sv["rmsDbfs"] - d_main["rmsDbfs"], 3) if ok_main else None
                ok_ref = bool(comparable and sv and sv.get("rmsDbfs") is not None and ref_rms is not None)
                row[f"{src}_minus_levelref_rmsDb"] = round(sv["rmsDbfs"] - ref_rms, 3) if ok_ref else None
            rows.append(row)
    REPORTS.mkdir(parents=True, exist_ok=True)
    # write JSON
    (AUDIT / "ab_metrics.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    # write CSV
    if rows:
        cols = list(rows[0].keys())
        with (REPORTS / "VST_PARITY_REPORT.csv").open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=cols)
            wr.writeheader()
            for r in rows:
                wr.writerow(r)
    print(f"analyzed {len(results)} takes, {len(rows)} phase rows -> {REPORTS / 'VST_PARITY_REPORT.csv'}")


if __name__ == "__main__":
    main()
