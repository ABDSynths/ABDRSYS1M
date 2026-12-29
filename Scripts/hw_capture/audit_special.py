#!/usr/bin/env python3
"""Specialized forensic measurements (HW vs RenderCli vs VST3) for audit_fixups_20261226."""
import json, math, sys
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
A = ROOT / "hw_captures" / "audit_fixups_20261226"
MAN = {j["id"]: Path(j["wav"]) for j in json.loads((A / "manifest.json").read_text(encoding="utf-8"))["jobs"]}
REC = {t["id"]: t for t in json.loads((A / "recipe_all_merged.json").read_text(encoding="utf-8"))["takes"]}

def src_path(src, tid):
    if src == "hw":
        return MAN.get(tid, A / f"{tid}.wav")
    if src == "rcli":
        return A / "_renders_live_rcli" / f"{tid}.wav"
    if src in ("vstc", "vst"):
        return A / "_renders_live_vst3" / f"{tid}.wav"
    return A / f"{tid}.wav"

def load(src, tid):
    p = src_path(src, tid)
    a, sr = sf.read(str(p), always_2d=True, dtype="float64")
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return a, int(sr)

def mono(a):
    return 0.5 * (a[:, 0] + a[:, 1])

def db(v):
    return 20.0 * math.log10(max(float(v), 1e-12))

def seg(x, sr, t0, t1):
    i0 = max(0, min(len(x), int(t0 * sr)))
    i1 = max(i0 + 8, min(len(x), int(t1 * sr)))
    return x[i0:i1]

def midi(f):
    return 69.0 + 12.0 * math.log2(max(f, 1e-6) / 440.0)

def fine_pitch(x, sr, t0, t1, fmin=30.0, fmax=4000.0, pad=8):
    s = seg(x, sr, t0, t1)
    if len(s) < 64:
        return 0.0
    n = len(s)
    nfft = 1 << int(math.ceil(math.log2(max(n * pad, 4096))))
    nfft = min(nfft, 1 << 21)
    w = np.hanning(n)
    X = np.abs(np.fft.rfft(s * w, nfft))
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= fmin) & (f <= fmax)
    if not np.any(m):
        return 0.0
    idx = np.where(m)[0]
    k = int(idx[np.argmax(X[idx])])
    if 1 <= k < len(X) - 1:
        y0, y1, y2 = math.log(X[k - 1] + 1e-20), math.log(X[k] + 1e-20), math.log(X[k + 1] + 1e-20)
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
        return float((k + max(-0.5, min(0.5, d))) * sr / nfft)
    return float(f[k])

def pitch_traj(x, sr, t0, t1, win_ms=30.0, hop_ms=4.0, fmin=60.0, fmax=3000.0):
    s = seg(x, sr, t0, t1)
    wn = max(64, int(sr * win_ms / 1000.0))
    hop = max(16, int(sr * hop_ms / 1000.0))
    if len(s) < wn + hop:
        return np.array([]), np.array([])
    nfft = 1 << int(math.ceil(math.log2(max(wn * 4, 2048))))
    w = np.hanning(wn)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= fmin) & (f <= fmax)
    idx = np.where(m)[0]
    ts, fs = [], []
    for i in range(0, len(s) - wn, hop):
        fr = s[i:i + wn]
        if np.sqrt(np.mean(fr ** 2)) < 1e-6:
            continue
        X = np.abs(np.fft.rfft(fr * w, nfft))
        k = int(idx[np.argmax(X[idx])])
        if 1 <= k < len(X) - 1:
            y0, y1, y2 = math.log(X[k - 1] + 1e-20), math.log(X[k] + 1e-20), math.log(X[k + 1] + 1e-20)
            den = y0 - 2 * y1 + y2
            d = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
            fr_hz = (k + max(-0.5, min(0.5, d))) * sr / nfft
        else:
            fr_hz = f[k]
        ts.append(t0 + (i + wn / 2) / sr)
        fs.append(fr_hz)
    return np.array(ts), np.array(fs)

def envelope(x, sr, t0=0.0, t1=None, frame_ms=5.0, smooth=3):
    s = seg(x, sr, t0, t1 if t1 is not None else len(x) / sr)
    fl = max(8, int(round(sr * frame_ms / 1000.0)))
    n = len(s) // fl
    if n < 2:
        return np.array([0.0]), np.array([t0]), frame_ms / 1000.0
    e = np.sqrt(np.mean(s[:n * fl].reshape(n, fl) ** 2, axis=1))
    if smooth and n >= smooth:
        e = np.convolve(e, np.ones(smooth) / smooth, mode="same")
    tt = t0 + (np.arange(n) + 0.5) * frame_ms / 1000.0
    return e, tt, frame_ms / 1000.0

def cross_time(tt, y, thresh, start=0):
    for i in range(start, len(y)):
        if y[i] >= thresh:
            if i > 0 and y[i] != y[i - 1]:
                fr = (thresh - y[i - 1]) / (y[i] - y[i - 1])
                return float(tt[i - 1] + fr * (tt[i] - tt[i - 1]))
            return float(tt[i])
    return None

def env_amp(tid, src):
    a, sr = load(src, tid)
    x = mono(a)
    take = REC[tid]
    off = float(take.get("noteOffSec", 0.6))
    dur = float(take.get("durSec", 1.0))
    e, tt, dt = envelope(x, sr, 0.0, dur, frame_ms=5.0)
    pk = float(np.max(e[:max(1, int(off / dt))])) if off > 0.05 else float(np.max(e))
    out = {"peakEnvDbfs": round(db(pk), 2)}
    if pk <= 1e-8:
        return out
    # onset
    thr = max(1e-6, 0.003 * pk)
    i0 = int(np.argmax(e >= thr)) if np.any(e >= thr) else 0
    t_on = float(tt[i0])
    ipk = int(np.argmax(e[:max(1, int(min(dur, off + 0.1) / dt))]))
    t_pk = float(tt[ipk])
    out["onsetMs"] = round((t_on - tt[0]) * 1000, 1)
    for label, frac in (("t10", 0.1), ("t50", 0.5), ("t90", 0.9), ("t95", 0.95)):
        tc = cross_time(tt, e, frac * pk, i0)
        out[label + "Ms"] = round((tc - t_on) * 1000, 1) if tc is not None else None
    out["peakTimeMs"] = round((t_pk - t_on) * 1000, 1)
    # sustain level
    if off > 0.25:
        i_s0, i_s1 = int((off - 0.35) / dt), int((off - 0.1) / dt)
        if i_s1 > i_s0 and i_s1 < len(e):
            sus = float(np.mean(e[i_s0:i_s1]))
            out["sustainRelPeakDb"] = round(db(sus) - db(pk), 2)
    # decay tau (fit -1..-25 dB below peak before noteOff)
    i_off = int(min(len(e) - 1, off / dt))
    if i_off > ipk + 6:
        tdec = tt[ipk:i_off] - tt[ipk]
        edb = 20 * np.log10(np.maximum(e[ipk:i_off], 1e-9)) - db(pk)
        mask = (edb < -0.7) & (edb > -25.0)
        if np.sum(mask) > 5:
            k, _ = np.polyfit(tdec[mask], edb[mask], 1)
            if k < -0.05:
                out["decayTauMs"] = round(-8.6858896 / k * 1000, 1)
        for dbv in (-6, -12, -20, -30):
            j = None
            for i in range(ipk, i_off):
                if 20 * math.log10(max(e[i], 1e-9)) - db(pk) <= dbv:
                    j = i
                    break
            out[f"decay{abs(dbv)}Ms"] = round((tt[j] - tt[ipk]) * 1000, 1) if j is not None else None
    # release
    if off < dur - 0.05 and i_off < len(e) - 3:
        pre = float(np.mean(e[max(0, i_off - 3):i_off + 1]))
        if pre > 1e-5:
            out["preOffRelPeakDb"] = round(db(pre) - db(pk), 2)
            for dbv in (-10, -20, -30):
                tgt = pre * (10 ** (dbv / 20.0))
                j = None
                for i in range(i_off, len(e)):
                    if e[i] <= tgt:
                        j = i
                        break
                out[f"release{abs(dbv)}Ms"] = round((tt[j] - tt[i_off]) * 1000, 1) if j is not None else None
    return out

def amp_family(src):
    out = {}
    for fam in ("attack", "decay", "release"):
        out[fam] = {}
        for tid in sorted(k for k in REC if k.startswith(f"fix_amp_{fam}_")):
            out[fam][tid] = env_amp(tid, src)
    # generic lfo tremolo modulation on rate takes
    return out

def mod_amp(tid, src, t0, t1, frame_ms=1.0):
    a, sr = load(src, tid)
    x = mono(a)
    e, tt, dt = envelope(x, sr, t0, t1, frame_ms=frame_ms, smooth=3)
    if len(e) < 32 or float(np.max(e)) <= 1e-8 or float(np.min(e)) <= 0:
        return {}
    # resample uniform dt is already uniform
    d = e - np.mean(e)
    w = np.hanning(len(e))
    X = np.abs(np.fft.rfft(d * w))
    f = np.fft.rfftfreq(len(e), dt)
    m = (f >= 0.2) & (f <= 260.0)
    if not np.any(m):
        return {}
    idx = np.where(m)[0]
    k = int(idx[np.argmax(X[idx])])
    rate = float(f[k])
    p5, p50, p95 = np.percentile(e, [5, 50, 95])
    return {"modRateHz": round(rate, 2), "modDepthPct": round(100 * (p95 - p5) / max(p95 + p5, 1e-9), 1),
            "envMinDbfs": round(db(p5), 1), "envMaxDbfs": round(db(p95), 1)}

def lfo_metrics(src):
    out = {}
    out["rate"] = {}
    for tid in sorted(k for k in REC if k.startswith("fix_lfo_rate_")):
        out["rate"][tid] = mod_amp(tid, src, 0.3, 4.3, frame_ms=0.5)
    out["wave"] = {}
    for tid in sorted(k for k in REC if k.startswith("fix_lfo_wave_")):
        m = mod_amp(tid, src, 0.2, 2.1, frame_ms=0.5)
        # modulation spectrum harmonic structure of envelope
        a, sr = load(src, tid)
        e, tt, dt = envelope(mono(a), sr, 0.2, 2.1, frame_ms=0.5, smooth=3)
        if len(e) > 32 and "modRateHz" in m:
            f0 = m["modRateHz"]
            X = np.abs(np.fft.rfft((e - np.mean(e)) * np.hanning(len(e))))
            f = np.fft.rfftfreq(len(e), dt)
            def amp_at(fr):
                j = int(np.argmin(np.abs(f - fr)))
                return float(np.max(X[max(0, j - 2):j + 3])) if j < len(X) else 0.0
            h = [amp_at(f0 * k) for k in (1, 2, 3, 4)]
            m["h2h1"] = round(h[1] / max(h[0], 1e-9), 3)
            m["h3h1"] = round(h[2] / max(h[0], 1e-9), 3)
            # skew of envelope shape (rect vs tri vs sine)
            z = e - np.mean(e)
            m["skew"] = round(float(np.mean(z ** 3) / max(np.std(z) ** 3, 1e-9)), 3)
        out["wave"][tid] = m
    out["fade"] = {}
    for tid in sorted(k for k in REC if k.startswith("fix_lfo_fade_")):
        d = {}
        for label, (t0, t1) in (("w1", (0.15, 0.75)), ("w2", (1.0, 1.6)), ("w3", (2.5, 3.1)), ("w4", (3.7, 4.3))):
            m = mod_amp(tid, src, t0, t1, frame_ms=1.0)
            d[label] = m.get("modDepthPct")
            d[label + "_rate"] = m.get("modRateHz")
        out["fade"][tid] = d
    out["pitch"] = {}
    for tid in sorted(k for k in REC if k.startswith("fix_lfo_pitch_")):
        a, sr = load(src, tid)
        ts, fs = pitch_traj(mono(a), sr, 0.25, 1.15, win_ms=25, hop_ms=3, fmin=120, fmax=600)
        if len(fs) > 20:
            c = 1200 * np.log2(fs / 261.626)
            out["pitch"][tid] = {"centsP05": round(float(np.percentile(c, 5)), 1), "centsP50": round(float(np.percentile(c, 50)), 1),
                                 "centsP95": round(float(np.percentile(c, 95)), 1), "rangeCents": round(float(np.percentile(c, 95) - np.percentile(c, 5)), 1)}
        else:
            out["pitch"][tid] = {}
    out["filter"] = {}
    for tid in sorted(k for k in REC if k.startswith("fix_lfo_filter_")):
        a, sr = load(src, tid)
        x = mono(a)
        s = seg(x, sr, 0.25, 1.15)
        wn, hop = 1024, 256
        w = np.hanning(wn)
        f = np.fft.rfftfreq(wn, 1.0 / sr)
        cs = []
        for i in range(0, max(0, len(s) - wn), hop):
            fr = s[i:i + wn]
            if np.sqrt(np.mean(fr ** 2)) < 1e-6:
                continue
            P = np.abs(np.fft.rfft(fr * w)) ** 2 + 1e-20
            cs.append(float((f * P).sum() / P.sum()))
        if cs:
            arr = np.array(cs)
            out["filter"][tid] = {"cenP05": round(float(np.percentile(arr, 5)), 1), "cenP50": round(float(np.percentile(arr, 50)), 1), "cenP95": round(float(np.percentile(arr, 95)), 1)}
        else:
            out["filter"][tid] = {}
    out["amp"] = {}
    for tid in sorted(k for k in REC if k.startswith("fix_lfo_amp_")):
        out["amp"][tid] = mod_amp(tid, src, 0.3, 1.2, frame_ms=0.5)
    return out

def fenv_metrics(src):
    out = {}
    for tid in sorted(k for k in REC if k.startswith("fix_fenv_sos_")):
        a, sr = load(src, tid)
        x = mono(a)
        off = float(REC[tid].get("noteOffSec", 0.8))
        ts, fs = pitch_traj(x, sr, 0.0, off, win_ms=25, hop_ms=4, fmin=35, fmax=4000)
        if len(fs) < 5:
            out[tid] = {}
            continue
        notes = 12 * np.log2(fs / 440.0) + 69
        d = {"f0StartHz": round(float(fs[0]), 1), "f0MinHz": round(float(np.min(fs)), 1), "f0MaxHz": round(float(np.max(fs)), 1),
             "noteStart": round(float(notes[0]), 2), "noteMin": round(float(np.min(notes)), 2), "noteMax": round(float(np.max(notes)), 2),
             "noteEnd": round(float(np.median(notes[-5:])), 2)}
        if "depth" in tid:
            i0 = int(np.argmax(np.abs(notes - notes[-1])))
            d["excursionOct"] = round(float(notes[i0] - notes[-1]), 3)
            d["excursionTimeMs"] = round(float(ts[i0] * 1000), 1)
        elif "attack" in tid:
            base, top = float(notes[0]), float(np.percentile(notes, 98))
            for frac in (0.1, 0.5, 0.9, 0.99):
                tgt = base + frac * (top - base)
                j = None
                for i in range(len(notes)):
                    if notes[i] >= tgt:
                        j = i
                        break
                d[f"rise{int(frac*100)}Ms"] = round(float(ts[j] * 1000), 1) if j is not None else None
        elif "decay" in tid:
            top = float(np.max(notes)); end = float(np.percentile(notes[-10:], 50))
            i0 = int(np.argmax(notes))
            for frac in (0.1, 0.5, 0.9, 0.99):
                tgt = top - frac * (top - end)
                j = None
                for i in range(i0, len(notes)):
                    if notes[i] <= tgt:
                        j = i
                        break
                d[f"fall{int(frac*100)}Ms"] = round(float((ts[j] - ts[i0]) * 1000), 1) if j is not None else None
        elif "release" in tid:
            ioff = int(np.argmin(np.abs(ts - off)))
            lvl = float(np.median(notes[max(0, ioff - 5):ioff + 1]))
            end = float(np.percentile(notes[-10:], 50))
            for frac in (0.1, 0.5, 0.9, 0.99):
                tgt = lvl - frac * (lvl - end)
                j = None
                for i in range(ioff, len(notes)):
                    if notes[i] <= tgt:
                        j = i
                        break
                d[f"relFall{int(frac*100)}Ms"] = round(float((ts[j] - ts[ioff]) * 1000), 1) if j is not None else None
        out[tid] = d
    return out

def penv_metrics(src):
    out = {}
    for tid in sorted(k for k in REC if k.startswith("fix_penv_")):
        a, sr = load(src, tid)
        x = mono(a)
        dur = float(REC[tid].get("durSec", 1.0)); off = float(REC[tid].get("noteOffSec", 0.6))
        ts, fs = pitch_traj(x, sr, 0.0, min(dur, off), win_ms=20, hop_ms=2.5, fmin=70, fmax=1200)
        if len(fs) < 5:
            out[tid] = {}
            continue
        cents = 1200 * np.log2(fs / 261.626)
        i_ext = int(np.argmax(np.abs(cents)))
        d = {"minCents": round(float(np.min(cents)), 1), "maxCents": round(float(np.max(cents)), 1),
             "peakAbsCents": round(float(cents[i_ext]), 1), "timePeakMs": round(float(ts[i_ext] * 1000), 1)}
        if "depth" in tid:
            d["settledCents"] = round(float(np.median(cents[-15:])), 1)
        if "decay" in tid:
            top = abs(float(cents[i_ext])); sgn = 1 if cents[i_ext] >= 0 else -1
            j = None
            for i in range(i_ext, len(cents)):
                if sgn * cents[i] <= 0.1 * top:
                    j = i
                    break
            d["fall90Ms"] = round(float((ts[j] - ts[i_ext]) * 1000), 1) if j is not None else None
        out[tid] = d
    return out

def porta_metrics(src):
    out = {}
    for tid in sorted(k for k in REC if k.startswith("fix_porta_")):
        a, sr = load(src, tid)
        x = mono(a)
        ts, fs = pitch_traj(x, sr, 0.45, 5.2, win_ms=30, hop_ms=5, fmin=150, fmax=700)
        if len(fs) < 10:
            out[tid] = {}
            continue
        notes = 12 * np.log2(fs / 440.0) + 69
        n0 = float(np.median(notes[ts < 0.58])); n1 = float(np.median(notes[ts > 4.5]))
        d = {"noteStart": round(n0, 2), "noteEnd": round(n1, 2)}
        if abs(n1 - n0) > 0.5:
            for frac in (0.05, 0.1, 0.5, 0.9, 0.95):
                tgt = n0 + frac * (n1 - n0)
                j = None
                for i in range(len(notes)):
                    if (n1 > n0 and notes[i] >= tgt) or (n1 < n0 and notes[i] <= tgt):
                        j = i
                        break
                d[f"glide{int(frac*100)}Ms"] = round(float((ts[j] - 0.6) * 1000), 1) if j is not None else None
            if d.get("glide10Ms") is not None and d.get("glide90Ms") is not None:
                d["glide10_90Ms"] = round(d["glide90Ms"] - d["glide10Ms"], 1)
        d["pitchAt600ms"] = round(float(notes[np.argmin(np.abs(ts - 0.63))]), 2)
        out[tid] = d
    return out

def selfosc_metrics(src):
    out = {}
    for tid in sorted(k for k in REC if k.startswith("fix_selfosc_")):
        a, sr = load(src, tid)
        x = mono(a)
        f = fine_pitch(x, sr, 0.35, 1.0, 25, 500, pad=8)
        d = {"f0Hz": round(f, 3), "rmsDbfs": round(db(np.sqrt(np.mean(seg(x, sr, 0.3, 0.9) ** 2))), 2)}
        if f > 0:
            d["midi"] = round(midi(f), 3)
            d["centsRel261"] = round(1200 * math.log2(f / 261.626), 1)
        out[tid] = d
    return out

def keytrack_metrics(src):
    out = {}
    for tid in sorted(k for k in REC if k.startswith("fix_keytrack_")):
        a, sr = load(src, tid)
        x = mono(a)
        f = fine_pitch(x, sr, 0.35, 0.95, 25, 4000, pad=8)
        out[tid] = {"f0Hz": round(f, 2), "midi": round(midi(f), 2) if f > 0 else None}
    return out

def harmonic_table(x, sr, t0, t1, f0=261.626, nh=16):
    s = seg(x, sr, t0, t1)
    n = len(s)
    nfft = 1 << int(math.ceil(math.log2(n * 4)))
    w = np.hanning(n)
    X = np.abs(np.fft.rfft(s * w, nfft))
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    h = []
    for k in range(1, nh + 1):
        fk = f0 * k
        m = (f >= fk * 0.96) & (f <= fk * 1.04)
        h.append(float(np.max(X[m])) if np.any(m) else 0.0)
    return np.array(h)

def filt_metrics(src):
    out = {"lpf": {}, "hpf": {}}
    # LPF slope sweeps
    for tid in sorted(k for k in REC if k.startswith("fix_lpfslope_saw_")):
        a, sr = load(src, tid)
        x = mono(a)
        f0 = 261.626
        h = harmonic_table(x, sr, 0.2, 0.7, f0, 24)
        hdb = 20 * np.log10(np.maximum(h, 1e-12))
        xrms = db(np.sqrt(np.mean(seg(x, sr, 0.2, 0.7) ** 2)))
        # fit slope on harmonics whose level > -60dB below max
        valid = hdb > (np.max(hdb) - 55)
        ks = np.arange(1, 25)[valid]
        if len(ks) >= 3:
            # fit slope using harmonics above harmonic 2 and below 10k
            sel = valid & (np.arange(1, 25) * f0 > 600) & (np.arange(1, 25) * f0 < 9000)
            if np.sum(sel) >= 3:
                slope = float(np.polyfit(np.log2(np.arange(1, 25)[sel] * f0), hdb[sel], 1)[0])
            else:
                slope = float(np.polyfit(np.log2(ks * f0), hdb[valid], 1)[0])
        else:
            slope = None
        out["lpf"][tid] = {"rmsDbfs": round(xrms, 2), "h1Db": round(float(hdb[0]), 2), "slopeDbOct": round(slope, 2) if slope is not None else None,
                           "h1toH8Db": [round(float(v), 1) for v in (hdb[:8] - hdb[0])]}
    for tid in sorted(k for k in REC if k.startswith("fix_lpfres_slope_")):
        a, sr = load(src, tid)
        x = mono(a)
        f0 = 261.626
        h = harmonic_table(x, sr, 0.2, 0.7, f0, 24)
        hdb = 20 * np.log10(np.maximum(h, 1e-12))
        out["lpf"][tid] = {"rmsDbfs": round(db(np.sqrt(np.mean(seg(x, sr, 0.2, 0.7) ** 2))), 2), "h1Db": round(float(hdb[0]), 2),
                           "h1toH8Db": [round(float(v), 1) for v in (hdb[:8] - hdb[0])]}
    # HPF harmonics: compare attenuation H1..H8 vs HPF=0 reference for same note
    for tid in sorted(k for k in REC if k.startswith("fix_hpf_pole_")):
        a, sr = load(src, tid)
        x = mono(a)
        take = REC[tid]
        note = int(take.get("midiNote", 36))
        # actual fundamental from HPF=0 take of same note (note24=>65.4, note36=>261.6 in hw mapping?)
        f0 = 65.406 if note == 24 else (130.813 if note == 12 else 261.626)
        # use fine pitch if available
        fp = fine_pitch(x, sr, 0.2, 0.7, 20, 500, pad=4)
        if fp > 20:
            f0 = fp
        h = harmonic_table(x, sr, 0.2, 0.7, f0, 12)
        hdb = 20 * np.log10(np.maximum(h, 1e-12))
        out["hpf"][tid] = {"note": note, "f0Hz": round(f0, 2), "rmsDbfs": round(db(np.sqrt(np.mean(seg(x, sr, 0.2, 0.7) ** 2))), 2),
                           "h1toH8Db": [round(float(v), 1) for v in (hdb[:8] - hdb[0])]}
    return out

def osc_metrics(src):
    out = {"ext_wave": {}, "range": {}, "pwm": {}, "color": {}, "xmod": {}, "ring": {}, "sync": {}, "sub": {}, "noise": {}}
    for tid in sorted(k for k in REC if k.startswith("fix_osc1_")):
        a, sr = load(src, tid)
        x = mono(a)
        take = REC[tid]
        d = {"rmsDbfs": round(db(np.sqrt(np.mean(seg(x, sr, 0.1, min(0.55, float(take.get("noteOffSec", 0.6)) - 0.05)) ** 2))), 2),
             "centroidHz": None}
        s = seg(x, sr, 0.1, min(0.5, float(take.get("noteOffSec", 0.6)) - 0.05))
        if len(s) > 100:
            n = len(s); X = np.abs(np.fft.rfft(s * np.hanning(n), 1 << 16)) ** 2 + 1e-20
            f = np.fft.rfftfreq(1 << 16, 1.0 / sr)
            d["centroidHz"] = round(float((f * X).sum() / X.sum()), 1)
            d["f0Hz"] = round(fine_pitch(x, sr, 0.15, min(0.5, float(take.get("noteOffSec", 0.6)) - 0.05), 25, 4000, pad=4), 1)
            # harmonic richness: peaks > -40 dB of max
            hs = harmonic_table(x, sr, 0.15, min(0.5, float(take.get("noteOffSec", 0.6)) - 0.05), max(d["f0Hz"], 20), 12)
            hdb = 20 * np.log10(np.maximum(hs, 1e-12)); hdb -= np.max(hdb)
            d["harmonicCount"] = int(np.sum(hdb > -40))
            d["h1toH6RelDb"] = [round(float(v), 1) for v in hdb[:6]]
        if tid.startswith("fix_osc1_ext_wave_") or tid.startswith("fix_osc1_bank_") or tid.startswith("fix_osc1_std_wave_"):
            out["ext_wave"][tid] = d
        elif tid.startswith("fix_osc1_range_dense_"):
            out["range"][tid] = d
    for tid in sorted(k for k in REC if k.startswith("fix_pwm_dense_")):
        a, sr = load(src, tid)
        x = mono(a)
        off = float(REC[tid].get("noteOffSec", 0.65))
        s = seg(x, sr, 0.12, min(0.55, off - 0.05))
        if len(s) > 100:
            hi = np.percentile(np.abs(s), 99)
            duty = float(0.5 * (1.0 + np.mean(s) / max(hi, 1e-9)))
            # cycle-by-cycle duty from positive fraction
            frac = float(np.mean(s > 0))
            out["pwm"][tid] = {"meanDuty": round(duty, 4), "posFrac": round(frac, 4), "f0Hz": round(fine_pitch(x, sr, 0.12, 0.5, 50, 600, pad=4), 1),
                               "rmsDbfs": round(db(np.sqrt(np.mean(s ** 2))), 2)}
    for tid in sorted(k for k in REC if k.startswith("fix_color_")):
        a, sr = load(src, tid)
        x = mono(a)
        off = float(REC[tid].get("noteOffSec", 0.65))
        st = a
        L, R = st[:, 0], st[:, 1]
        t0, t1 = 0.12, min(0.55, off - 0.05)
        s = seg(x, sr, t0, t1)
        if len(s) < 100:
            out["color"][tid] = {}
            continue
        f0 = fine_pitch(x, sr, t0, t1, 50, 600, pad=8)
        n = len(s); nfft = 1 << 17
        X = np.abs(np.fft.rfft(s * np.hanning(n), nfft)) ** 2 + 1e-20
        fr = np.fft.rfftfreq(nfft, 1.0 / sr)
        # sideband spread around f0 within +-300 cents
        m = (fr >= f0 * 2 ** (-300 / 1200.0)) & (fr <= f0 * 2 ** (300 / 1200.0))
        wsum = float(X[m].sum())
        mean_c = float((1200 * np.log2(np.maximum(fr[m], 1e-6) / f0) * X[m]).sum() / max(wsum, 1e-20))
        std_c = float(math.sqrt(max(0.0, ((1200 * np.log2(np.maximum(fr[m], 1e-6) / f0) - mean_c) ** 2 * X[m]).sum() / max(wsum, 1e-20))))
        sl, sr2 = seg(L, sr, t0, t1), seg(R, sr, t0, t1)
        side = 0.5 * (sl - sr2); mid = 0.5 * (sl + sr2)
        out["color"][tid] = {"f0Hz": round(f0, 1), "spreadCentsStd": round(std_c, 1), "spreadCentsMean": round(mean_c, 1),
                             "sideDbfs": round(db(np.sqrt(np.mean(side ** 2))), 2), "midDbfs": round(db(np.sqrt(np.mean(mid ** 2))), 2)}
    for pref, key in (("fix_xmod_", "xmod"), ("fix_ring_", "ring"), ("fix_sync_", "sync"), ("fix_sub_", "sub"), ("fix_noise_", "noise")):
        for tid in sorted(k for k in REC if k.startswith(pref)):
            a, sr = load(src, tid)
            x = mono(a)
            dur = float(REC[tid].get("durSec", 1.0)); off = float(REC[tid].get("noteOffSec", 0.6))
            t0, t1 = 0.15, min(0.55, dur, off - 0.08)
            s = seg(x, sr, t0, t1)
            if len(s) < 64:
                out[key][tid] = {}
                continue
            n = len(s); nfft = 1 << 17
            X = np.abs(np.fft.rfft(s * np.hanning(n), nfft)) ** 2 + 1e-20
            fr = np.fft.rfftfreq(nfft, 1.0 / sr)
            d = {"rmsDbfs": round(db(np.sqrt(np.mean(s ** 2))), 2), "centroidHz": round(float((fr * X).sum() / X.sum()), 1)}
            if pref == "fix_sub_":
                # harmonic levels at f0/4 (2oct), f0/2 (1oct), f0
                for name, ff in (("f0_4", 261.626 / 4), ("f0_2", 261.626 / 2), ("f0", 261.626), ("f0_4x2", 261.626 / 2), ("f0_4x3", 261.626 * 3 / 4)):
                    m = (fr >= ff * 0.97) & (fr <= ff * 1.03)
                    d[name + "Db"] = round(10 * math.log10(max(float(X[m].max()) if np.any(m) else 1e-20, 1e-20)), 1)
                # full FFT top peaks
                Xs = np.abs(np.fft.rfft(s * np.hanning(n), nfft)); Xc = Xs.copy(); pks = []
                for _ in range(6):
                    i = int(np.argmax(Xc)); pks.append((round(float(fr[i]), 1), round(db(Xc[i]), 1)))
                    Xc[max(0, i - 40):i + 40] = 0
                d["topPeaks"] = pks
            if pref == "fix_noise_":
                # octave-band slope 100..8000 Hz from Welch-like average
                fstep = int(0.05 * sr)
                P = []
                for i in range(0, max(0, len(s) - fstep), fstep):
                    Ps = np.abs(np.fft.rfft(s[i:i + fstep] * np.hanning(fstep), 1 << 17)) ** 2
                    P.append(Ps)
                if P:
                    Pavg = np.mean(np.array(P), axis=0); fq = np.fft.rfftfreq(1 << 17, 1.0 / sr)
                    mus = []
                    for fcen in (125, 250, 500, 1000, 2000, 4000, 8000):
                        mm = (fq >= fcen / 1.414) & (fq < fcen * 1.414)
                        mus.append(10 * math.log10(max(float(Pavg[mm].sum()), 1e-20)))
                    d["bandDb"] = [round(float(v), 1) for v in (np.array(mus) - mus[0])]
                    d["slopeDbOct"] = round(float(np.polyfit(np.arange(len(mus)), mus, 1)[0]), 2)
            out[key][tid] = d
    return out

def tone_crush_metrics(src):
    out = {"tone": {}, "crusher": {}}
    for tid in sorted(k for k in REC if k.startswith("fix_tone_")):
        a, sr = load(src, tid)
        x = mono(a)
        s = seg(x, sr, 0.2, 0.8)
        # average PSD over 0.1s frames
        fs = int(0.1 * sr); P = []
        for i in range(0, max(1, len(s) - fs), fs // 2):
            P.append(np.abs(np.fft.rfft(s[i:i + fs] * np.hanning(fs), 1 << 17)) ** 2)
        Pavg = np.mean(np.array(P), axis=0); fq = np.fft.rfftfreq(1 << 17, 1.0 / sr)
        mus = []
        for fcen in (125, 250, 500, 1000, 2000, 4000, 8000):
            mm = (fq >= fcen / 1.414) & (fq < fcen * 1.414)
            mus.append(10 * math.log10(max(float(Pavg[mm].sum()), 1e-20)))
        out["tone"][tid] = {"rmsDbfs": round(db(np.sqrt(np.mean(s ** 2))), 2), "bandDbRel125": [round(float(v), 1) for v in (np.array(mus) - mus[0])],
                            "slopeDbOct": round(float(np.polyfit(np.arange(len(mus)), mus, 1)[0]), 2)}
    def crush_one(a, sr):
        x = mono(a)
        s = seg(x, sr, 0.15, 0.55)
        n = len(s); X = np.abs(np.fft.rfft(s * np.hanning(n), 1 << 17)); f = np.fft.rfftfreq(1 << 17, 1.0 / sr)
        P = X ** 2 + 1e-20
        cen = float((f * P).sum() / P.sum())
        # harmonic-to-noise-ish: energy above 4k relative total
        hf = float(P[f > 4000].sum() / P.sum())
        rms = float(np.sqrt(np.mean(s ** 2)))
        # crest factor
        crest = db(np.max(np.abs(s))) - db(rms)
        return {"rmsDbfs": round(db(rms), 2), "centroidHz": round(cen, 1), "hfAbove4kDb": round(10 * math.log10(max(hf, 1e-20)), 2),
                "crestDb": round(crest, 2), "peakDbfs": round(db(np.max(np.abs(s))), 2)}
    for tid in sorted(k for k in REC if k.startswith("fix_crusher_")):
        a, sr = load(src, tid)
        d = crush_one(a, sr)
        if src == "hw" and MAN.get(tid) != A / f"{tid}.wav":
            # captura lvlfix (nivel reducido): anadir la captura principal como referencia de nivel
            d["lvlfixReduced"] = True
            mp = A / f"{tid}.wav"
            if mp.exists():
                am, srm = sf.read(str(mp), always_2d=True, dtype="float64")
                if am.shape[1] == 1:
                    am = np.repeat(am, 2, axis=1)
                dm = crush_one(am, int(srm))
                d["rmsDbfsMain"] = dm["rmsDbfs"]
                d["peakDbfsMain"] = dm["peakDbfs"]
                d["crestDbMain"] = dm["crestDb"]
                d["hfAbove4kDbMain"] = dm["hfAbove4kDb"]
                d["centroidHzMain"] = dm["centroidHz"]
        else:
            d["lvlfixReduced"] = False
        out["crusher"][tid] = d
    return out

def fx_metrics(src):
    out = {"delay_time": {}, "delay_level": {}, "reverb": {}, "both": {}}
    for tid in sorted(k for k in REC if k.startswith("fix_delay_time_")):
        a, sr = load(src, tid)
        x = mono(a); L, R = a[:, 0], a[:, 1]
        e, tt, dt = envelope(x, sr, 0.0, float(REC[tid].get("durSec", 3.0)), frame_ms=5.0)
        off = float(REC[tid].get("noteOffSec", 0.25))
        # find peaks after 0.35s
        i0 = int(0.35 / dt)
        seg_e = e[i0:]
        # peaks > 5% of max and local maxima
        pk = []
        for i in range(2, len(seg_e) - 2):
            if seg_e[i] > seg_e[i - 1] and seg_e[i] >= seg_e[i + 1] and seg_e[i] > 0.03 * float(np.max(e)):
                if not pk or (i - pk[-1][0]) > 8:
                    pk.append([i, float(seg_e[i])])
                elif seg_e[i] > pk[-1][1]:
                    pk[-1] = [i, float(seg_e[i])]
        peaks = [(round(float(tt[i0 + i]) - off, 3), round(db(val), 1)) for i, val in pk[:6]]
        d = {"echoPeaksTimeRelOffSec_Db": peaks}
        if len(peaks) >= 2:
            d["echoSpacingMs"] = round((peaks[1][0] - peaks[0][0]) * 1000, 1)
            d["feedback2v1Db"] = round(peaks[1][1] - peaks[0][1], 1)
        # stereo width of tail (peak window around first echo)
        if peaks:
            te = off + peaks[0][0]
            sl = seg(L, sr, te - 0.03, te + 0.05); sr2 = seg(R, sr, te - 0.03, te + 0.05)
            side = 0.5 * (sl - sr2); mid = 0.5 * (sl + sr2)
            d["echoSideDbfs"] = round(db(np.sqrt(np.mean(side ** 2))), 2)
            d["echoMidDbfs"] = round(db(np.sqrt(np.mean(mid ** 2))), 2)
            d["echoWidth"] = round(db(np.sqrt(np.mean(side ** 2))) - db(np.sqrt(np.mean(mid ** 2))), 2)
        out["delay_time"][tid] = d
    for tid in sorted(k for k in REC if k.startswith("fix_delay_level_")):
        a, sr = load(src, tid); x = mono(a); L, R = a[:, 0], a[:, 1]
        off = float(REC[tid].get("noteOffSec", 0.25))
        dry = seg(x, sr, 0.05, off - 0.02)
        tailw = seg(x, sr, off + 0.25, off + 0.65)
        sl = seg(L, sr, off + 0.25, off + 0.65); sr2 = seg(R, sr, off + 0.25, off + 0.65)
        side = 0.5 * (sl - sr2); mid = 0.5 * (sl + sr2)
        out["delay_level"][tid] = {"dryRmsDbfs": round(db(np.sqrt(np.mean(dry ** 2))), 2),
                                   "tailRmsDbfs": round(db(np.sqrt(np.mean(tailw ** 2))), 2),
                                   "tailSideDbfs": round(db(np.sqrt(np.mean(side ** 2))), 2),
                                   "tailWidth": round(db(np.sqrt(np.mean(side ** 2))) - db(np.sqrt(np.mean(mid ** 2))), 2)}
    for pref, key in (("fix_reverb_level_", "reverb"),):
        for tid in sorted(k for k in REC if k.startswith(pref)):
            a, sr = load(src, tid); x = mono(a); L, R = a[:, 0], a[:, 1]
            off = float(REC[tid].get("noteOffSec", 0.25))
            tail = seg(x, sr, off + 0.1, off + 1.5)
            e, tt, dt = envelope(x, sr, off + 0.1, off + 2.0, frame_ms=10.0)
            rt = None
            if len(e) > 10:
                edb = 20 * np.log10(np.maximum(e, 1e-9)); edb -= np.max(edb)
                if np.min(edb) < -25:
                    mask = (edb < -5) & (edb > -25)
                    if np.sum(mask) > 3:
                        k, _ = np.polyfit(tt[mask] - tt[0], edb[mask], 1)
                        if k < -0.05:
                            rt = round(60.0 / (-k), 2)
            sl = seg(L, sr, off + 0.1, off + 1.0); sr2 = seg(R, sr, off + 0.1, off + 1.0)
            side = 0.5 * (sl - sr2); mid = 0.5 * (sl + sr2)
            out[key][tid] = {"tailRmsDbfs": round(db(np.sqrt(np.mean(tail ** 2))), 2), "rt60EstSec": rt,
                             "tailSideDbfs": round(db(np.sqrt(np.mean(side ** 2))), 2),
                             "tailWidth": round(db(np.sqrt(np.mean(side ** 2))) - db(np.sqrt(np.mean(mid ** 2))), 2)}
    for tid in sorted(k for k in REC if k.startswith("fix_fx_")):
        a, sr = load(src, tid); x = mono(a); L, R = a[:, 0], a[:, 1]
        off = float(REC[tid].get("noteOffSec", 0.25))
        tail = seg(x, sr, off + 0.1, off + 1.5)
        sl = seg(L, sr, off + 0.1, off + 1.0); sr2 = seg(R, sr, off + 0.1, off + 1.0)
        side = 0.5 * (sl - sr2); mid = 0.5 * (sl + sr2)
        out["both"][tid] = {"tailRmsDbfs": round(db(np.sqrt(np.mean(tail ** 2))), 2),
                            "tailSideDbfs": round(db(np.sqrt(np.mean(side ** 2))), 2),
                            "tailWidth": round(db(np.sqrt(np.mean(side ** 2))) - db(np.sqrt(np.mean(mid ** 2))), 2)}
    return out

def analyze_src(src):
    return {"amp": amp_family(src), "lfo": lfo_metrics(src), "fenv": fenv_metrics(src), "penv": penv_metrics(src),
            "porta": porta_metrics(src), "selfosc": selfosc_metrics(src), "keytrack": keytrack_metrics(src),
            "filt": filt_metrics(src), "osc": osc_metrics(src), "tone_crush": tone_crush_metrics(src), "fx": fx_metrics(src)}

def main():
    srcs = sys.argv[1:] or ["hw", "rcli", "vst"]
    all_out = {}
    for src in srcs:
        print("analyzing", src, flush=True)
        all_out[src] = analyze_src(src)
    outp = A / "audit_special.json"
    if outp.exists() and len(srcs) < 3:
        old = json.loads(outp.read_text(encoding="utf-8")); old.update(all_out); all_out = old
    outp.write_text(json.dumps(all_out, indent=1), encoding="utf-8")
    print("wrote", outp)

if __name__ == "__main__":
    main()
