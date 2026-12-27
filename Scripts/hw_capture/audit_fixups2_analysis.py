#!/usr/bin/env python3
"""Offline forensic analysis of `hw_captures/audit_fixups2_20261226/` (159 HW takes).
Measures B03, B23, B09, B10, B13, B22, B05, B19, B18 laws.
Writes `audit_fixups2_metrics.json` next to the dataset and prints a compact summary.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "hw_captures" / "audit_fixups2_20261226"
MAN = json.loads((A / "manifest.json").read_text(encoding="utf-8"))
JOBS = {j["id"]: j for j in MAN["jobs"]}


def load(tid):
    j = JOBS[tid]
    p = Path(j["wav"])
    if not p.is_absolute():
        p = ROOT / p
    a, sr = sf.read(str(p), always_2d=True, dtype="float64")
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return a, int(sr)


def db(v):
    return 20.0 * math.log10(max(float(v), 1e-12))


def seg(x, sr, t0, t1):
    i0 = max(0, min(len(x), int(round(t0 * sr))))
    i1 = max(i0 + 8, min(len(x), int(round(t1 * sr))))
    return x[i0:i1]


def envelope(x, sr, t0=0.0, t1=None, frame_ms=2.0, smooth=3):
    end = t1 if t1 is not None else len(x) / sr
    s = seg(x, sr, t0, end)
    fl = max(8, int(round(sr * frame_ms / 1000.0)))
    n = len(s) // fl
    if n < 2:
        return np.array([0.0]), np.array([t0]), frame_ms / 1000.0
    e = np.sqrt(np.mean(s[: n * fl].reshape(n, fl) ** 2, axis=1))
    if smooth and n >= smooth:
        e = np.convolve(e, np.ones(smooth) / smooth, mode="same")
    tt = t0 + (np.arange(n) + 0.5) * frame_ms / 1000.0
    return e, tt, frame_ms / 1000.0


def cross_time(tt, y, thresh, start=0, rising=True):
    for i in range(max(1, start), len(y)):
        if (y[i] >= thresh and y[i - 1] < thresh) if rising else (y[i] <= thresh and y[i - 1] > thresh):
            den = y[i] - y[i - 1]
            fr = (thresh - y[i - 1]) / den if abs(den) > 1e-15 else 0.0
            return float(tt[i - 1] + fr * (tt[i] - tt[i - 1]))
    return None


def fine_pitch(x, sr, t0, t1, fmin=30.0, fmax=4000.0, pad=8):
    s = seg(x, sr, t0, t1)
    if len(s) < 64:
        return 0.0
    n = len(s)
    nfft = 1 << int(math.ceil(math.log2(max(n * pad, 4096))))
    nfft = min(nfft, 1 << 21)
    X = np.abs(np.fft.rfft(s * np.hanning(n), nfft))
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


def pitch_traj(x, sr, t0, t1, win_ms=25.0, hop_ms=4.0, fmin=60.0, fmax=4000.0, min_rms=1e-5):
    s = seg(x, sr, t0, t1)
    wn = max(64, int(round(sr * win_ms / 1000.0)))
    hop = max(16, int(round(sr * hop_ms / 1000.0)))
    if len(s) < wn + hop:
        return np.array([]), np.array([])
    nfft = 1 << int(math.ceil(math.log2(max(wn * 4, 2048))))
    w = np.hanning(wn)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= fmin) & (f <= fmax)
    idx = np.where(m)[0]
    ts, fs = [], []
    for i in range(0, len(s) - wn, hop):
        fr = s[i : i + wn]
        if math.sqrt(float(np.mean(fr ** 2))) < min_rms:
            continue
        X = np.abs(np.fft.rfft(fr * w, nfft))
        k = int(idx[np.argmax(X[idx])])
        if 1 <= k < len(X) - 1 and idx[0] < k < idx[-1]:
            y0, y1, y2 = math.log(X[k - 1] + 1e-20), math.log(X[k] + 1e-20), math.log(X[k + 1] + 1e-20)
            den = y0 - 2 * y1 + y2
            d = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
            fr_hz = (k + max(-0.5, min(0.5, d))) * sr / nfft
        else:
            fr_hz = float(f[k])
        ts.append(t0 + (i + wn / 2.0) / sr)
        fs.append(fr_hz)
    return np.array(ts), np.array(fs)


def cents(f, ref):
    return 1200.0 * np.log2(np.maximum(f, 1e-9) / ref)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0


def spectral(x, sr, t0, t1, fmin=20.0, fmax=12000.0):
    s = seg(x, sr, t0, t1)
    n = len(s)
    if n < 64:
        return {}
    nfft = 1 << int(math.ceil(math.log2(max(n * 2, 8192))))
    X = np.abs(np.fft.rfft(s * np.hanning(n), nfft))
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= fmin) & (f <= fmax)
    P = X[m] ** 2 + 1e-20
    fr = f[m]
    Xm = X[m]
    cen = float((fr * P).sum() / P.sum())
    pk_i = int(np.argmax(Xm))
    top = []
    Xc = Xm.copy()
    for _ in range(6):
        i = int(np.argmax(Xc))
        if Xc[i] <= 0:
            break
        top.append([round(float(fr[i]), 1), round(db(Xc[i] / max(float(Xm[pk_i]), 1e-12)), 1)])
        lo = max(0, i - max(3, int(0.03 * i)))
        hi = min(len(Xc), i + max(3, int(0.03 * i)))
        Xc[lo:hi] = 0
    return {"centroidHz": round(cen, 1), "peakHz": round(float(fr[pk_i]), 1),
            "topPeaksHzRelDb": top, "rmsDbfs": round(db(rms(s)), 2), "peakDbfs": round(db(np.max(np.abs(s))), 2)}


# ---------------- B03 Amp Env ----------------
def amp_env_metrics():
    out = {"attack": {}, "decay": {}, "release": {}}
    for fam in ("attack", "decay", "release"):
        for tid in sorted(k for k in JOBS if k.startswith(f"f2_amp_{fam}_")):
            j = JOBS[tid]
            cc = int(tid.split("_")[-1])
            a, sr = load(tid)
            x = a.mean(axis=1)
            off = float(j["noteOffSec"])
            dur = float(j["durSec"])
            e, tt, dt = envelope(x, sr, 0.0, dur, frame_ms=3.0, smooth=5)
            pk = float(np.max(e[: max(1, int(off / dt))]))
            d = {"cc": cc, "peakDbfs": round(db(pk), 2)}
            if pk <= 1e-7:
                out[fam][cc] = d
                continue
            thr = max(1e-6, 0.003 * pk)
            i0 = int(np.argmax(e >= thr))
            t_on = float(tt[i0])
            if fam == "attack":
                ipk = int(np.argmax(e[: int(off / dt)])) if off <= dur else int(np.argmax(e))
                t_pk = float(tt[ipk])
                for lab, frac in (("t10", 0.1), ("t50", 0.5), ("t63", 1 - 1 / math.e), ("t90", 0.9), ("t95", 0.95), ("t99", 0.99)):
                    tc = cross_time(tt, e, frac * pk, i0)
                    d[lab + "Ms"] = round((tc - t_on) * 1000, 1) if tc is not None else None
                d["peakTimeMs"] = round((t_pk - t_on) * 1000, 1)
                i_s0, i_s1 = int((off - 0.25) / dt), int(off / dt)
                if i_s1 > i_s0 and i_s1 < len(e):
                    d["endLevelRelPeakDb"] = round(db(float(np.mean(e[i_s0:i_s1]))) - db(pk), 2)
            elif fam == "decay":
                ipk = int(np.argmax(e[: int(off / dt)])) if off <= dur else int(np.argmax(e))
                t_pk = float(tt[ipk])
                i_off = min(len(e) - 1, int(off / dt))
                i_s0, i_s1 = max(ipk, int((off - 0.25) / dt)), i_off
                sus = float(np.mean(e[i_s0:i_s1])) if i_s1 > i_s0 else float(e[i_off])
                d["sustainRelPeakDb"] = round(db(sus) - db(pk), 2)
                edb = 20 * np.log10(np.maximum(e[ipk : i_off + 1], 1e-9)) - db(pk)
                tdec = tt[ipk : i_off + 1] - tt[ipk]
                for lab, frac in (("fall10", 0.1), ("fall50", 0.5), ("fall90", 0.9)):
                    tgt = db(pk) + db(1 - frac * (1 - sus / pk))
                    tc = cross_time(tt, e, 10 ** (tgt / 20.0), ipk, rising=False)
                    d[lab + "Ms"] = round((tc - t_pk) * 1000, 1) if tc is not None else None
                for dbv in (-6, -12, -20, -30, -40):
                    tgt = pk * (10 ** (dbv / 20.0))
                    jj = None
                    for i in range(ipk, i_off + 1):
                        if e[i] <= tgt:
                            jj = i
                            break
                    d[f"to{abs(dbv)}Ms"] = round((tt[jj] - t_pk) * 1000, 1) if jj is not None else None
                mask = (edb < -1.0) & (edb > min(-1.0, db(sus) - db(pk) - 0.5)) & (edb > -28.0)
                if np.sum(mask) > 8:
                    k, _ = np.polyfit(tdec[mask], edb[mask], 1)
                    if k < -0.02:
                        d["decayTauMs"] = round(-8.6858896 / k * 1000, 1)
                d["settled"] = sus <= 0.02 * pk
            else:  # release
                i_off = min(len(e) - 1, int(off / dt))
                pre = float(np.mean(e[max(0, i_off - 3) : i_off + 1]))
                d["preOffRelPeakDb"] = round(db(pre) - db(pk), 2)
                if pre > 1e-5:
                    for lab, frac in (("rel10", 0.1), ("rel20", 0.2), ("rel30", 0.3), ("rel50", 0.5), ("rel90", 0.9)):
                        tgt = pre * (1 - frac)
                        tc = cross_time(tt, e, tgt, i_off, rising=False)
                        d[lab + "Ms"] = round((tc - off) * 1000, 1) if tc is not None else None
                    edb = 20 * np.log10(np.maximum(e[i_off:], 1e-9)) - db(pre)
                    tdec = tt[i_off:] - off
                    mask = (edb < -1.0) & (edb > -28.0)
                    if np.sum(mask) > 8:
                        k, _ = np.polyfit(tdec[mask], edb[mask], 1)
                        if k < -0.02:
                            d["releaseTauMs"] = round(-8.6858896 / k * 1000, 1)
                    jj = None
                    for i in range(i_off, len(e)):
                        if e[i] <= 0.001 * pk:
                            jj = i
                            break
                    d["toFloorMs"] = round((tt[jj] - off) * 1000, 1) if jj is not None else None
            out[fam][cc] = d
    return out


# ---------------- B23 Filter Env ----------------
def fenv_metrics():
    out = {"attack": {}, "decay": {}, "release": {}, "depth": {}}
    base = {16: 0, 17: 0, 18: 0, 19: 0, 9: 127, 115: 0, 81: 127, 82: 64, 79: 0}
    def notes_of(tid, t0, t1, fmin=120, fmax=4000):
        a, sr = load(tid)
        x = a.mean(axis=1)
        ts, fs = pitch_traj(x, sr, t0, t1, win_ms=20, hop_ms=3, fmin=fmin, fmax=fmax)
        if len(fs) == 0:
            return ts, fs, np.array([])
        # median-filter pitch outliers (single-frame glitches)
        fsm = fs.copy()
        for i in range(1, len(fs) - 1):
            w = fs[max(0, i - 2) : min(len(fs), i + 3)]
            if abs(fs[i] - np.median(w)) > 0.08 * np.median(w):
                fsm[i] = float(np.median(w))
        return ts, fsm, 1200.0 * np.log2(np.maximum(fsm, 1e-9) / 261.626)
    for fam in ("attack", "decay", "release"):
        for tid in sorted(k for k in JOBS if k.startswith(f"f2_fenv_cut32_{fam}_")):
            cc = int(tid.split("_")[-1])
            j = JOBS[tid]
            off = float(j["noteOffSec"])
            dur = float(j["durSec"])
            ts, fs, c = notes_of(tid, 0.0, min(dur, off + 0.8))
            d = {"cc": cc}
            if len(c) < 8:
                out[fam][cc] = d
                continue
            if fam == "attack":
                basec = float(np.median(c[: max(2, int(0.02 * len(c)))]))
                top = float(np.percentile(c, 99))
                i_top = int(np.argmax(c))
                for frac in (0.1, 0.5, 0.9, 0.99):
                    tgt = basec + frac * (top - basec)
                    jj = None
                    for i in range(len(c)):
                        if c[i] >= tgt:
                            jj = i
                            break
                    d[f"rise{int(frac*100)}Ms"] = round(float((ts[jj] - ts[0]) * 1000), 1) if jj is not None else None
                d["startNote"] = round(float(basec / 100 + 60), 3)
                d["peakNote"] = round(float(top / 100 + 60), 3)
                d["peakTimeMs"] = round(float(ts[i_top] * 1000), 1)
                end = float(np.median(c[-10:])) if len(c) >= 10 else float(c[-1])
                d["endNote"] = round(float(end / 100 + 60), 3)
            elif fam == "decay":
                top = float(np.max(c))
                i_top = int(np.argmax(c))
                end = float(np.median(c[-10:])) if len(c) >= 10 else float(c[-1])
                for frac in (0.1, 0.5, 0.9, 0.99):
                    tgt = top - frac * (top - end)
                    jj = None
                    for i in range(i_top, len(c)):
                        if c[i] <= tgt:
                            jj = i
                            break
                    d[f"fall{int(frac*100)}Ms"] = round(float((ts[jj] - ts[i_top]) * 1000), 1) if jj is not None else None
                d["peakNote"] = round(float(top / 100 + 60), 3)
                d["endNote"] = round(float(end / 100 + 60), 3)
                d["peakTimeMs"] = round(float(ts[i_top] * 1000), 1)
            else:  # release
                ioff = int(np.argmin(np.abs(ts - off)))
                lvl = float(np.median(c[max(0, ioff - 6) : ioff + 1]))
                end = float(np.median(c[-10:])) if len(c) >= 10 else float(c[-1])
                for frac in (0.5, 0.9, 0.99):
                    tgt = lvl - frac * (lvl - end)
                    jj = None
                    for i in range(ioff, len(c)):
                        if c[i] <= tgt:
                            jj = i
                            break
                    d[f"relFall{int(frac*100)}Ms"] = round(float((ts[jj] - off) * 1000), 1) if jj is not None else None
                d["preOffNote"] = round(float(lvl / 100 + 60), 3)
                d["endNote"] = round(float(end / 100 + 60), 3)
            d["pitchValid"] = True
            out[fam][cc] = d
    for tid in sorted(k for k in JOBS if k.startswith("f2_fenv_cut64_depth_")):
        cc = int(tid.split("_")[-1])
        j = JOBS[tid]
        off = float(j["noteOffSec"])
        ts, fs, c = notes_of(tid, 0.0, off)
        d = {"cc": cc}
        if len(c) < 8:
            out["depth"][cc] = d
            continue
        end = float(np.median(c[-12:]))
        i_ext = int(np.argmax(np.abs(c - end)))
        d["baseNote"] = round(float(end / 100 + 60), 3)
        d["extremeNote"] = round(float(c[i_ext] / 100 + 60), 3)
        d["excursionOct"] = round(float((c[i_ext] - end) / 1200.0), 4)
        d["excursionCents"] = round(float(c[i_ext] - end), 1)
        d["timeExtremeMs"] = round(float(ts[i_ext] * 1000), 1)
        d["startNote"] = round(float(c[0] / 100 + 60), 3)
        out["depth"][cc] = d
    return out


# ---------------- B09 Delay ----------------
def delay_metrics():
    out = {"time": {}, "level": {}}
    for tid in sorted(k for k in JOBS if k.startswith("f2_delay_time_")):
        cc = int(tid.split("_")[-1])
        a, sr = load(tid)
        x = a.mean(axis=1)
        L, R = a[:, 0], a[:, 1]
        j = JOBS[tid]
        dur = float(j["durSec"])
        e, tt, dt = envelope(x, sr, 0.0, dur, frame_ms=1.0, smooth=3)
        pk = float(np.max(e))
        d = {"cc": cc}
        if pk <= 1e-8:
            out["time"][cc] = d
            continue
        t0 = float(tt[int(np.argmax(e[: int(0.1 / dt)]))])
        # peaks after dry decay: local maxima > -60 dB of peak, min spacing 25 ms
        peaks = []
        i_start = int((t0 + 0.04) / dt)
        for i in range(max(2, i_start), len(e) - 2):
            if e[i] > e[i - 1] and e[i] >= e[i + 1] and e[i] > pk * 10 ** (-60 / 20.0):
                if not peaks or (i - peaks[-1][0]) > int(0.025 / dt):
                    peaks.append([i, float(e[i])])
                elif e[i] > peaks[-1][1]:
                    peaks[-1] = [i, float(e[i])]
        d["dryOnsetSec"] = round(t0, 4)
        d["echoes"] = [
            {"tSec": round(float(tt[i]) - t0, 4), "relDb": round(db(v) - db(pk), 1)} for i, v in peaks[:7]
        ]
        if len(peaks) >= 2:
            d["spacingMs"] = round((float(tt[peaks[1][0]]) - float(tt[peaks[0][0]])) * 1000, 1)
            d["spacingAllMs"] = [
                round((float(tt[peaks[i + 1][0]]) - float(tt[peaks[i][0]])) * 1000, 1) for i in range(min(5, len(peaks) - 1))
            ]
            d["fbStepDb"] = round(db(peaks[1][1]) - db(peaks[0][1]), 2)
        # stereo: max side and correlation in 0.1..dur
        sl, sr2 = seg(L, sr, 0.1, dur), seg(R, sr, 0.1, dur)
        side = 0.5 * (sl - sr2)
        mid = 0.5 * (sl + sr2)
        corr = float(np.corrcoef(sl, sr2)[0, 1]) if len(sl) > 10 and np.std(sl) > 0 and np.std(sr2) > 0 else 1.0
        d["tailSideDbfs"] = round(db(rms(side)), 2)
        d["tailMidDbfs"] = round(db(rms(mid)), 2)
        d["lrCorr"] = round(corr, 4)
        d["maxAbsLRDiff"] = round(float(np.max(np.abs(sl - sr2))), 9)
        d["tailRmsDbfs"] = round(db(rms(x[int(0.1 * sr):])), 2)
        out["time"][cc] = d
    for tid in sorted(k for k in JOBS if k.startswith("f2_delay_level_")):
        cc = int(tid.split("_")[-1])
        a, sr = load(tid)
        x = a.mean(axis=1)
        L, R = a[:, 0], a[:, 1]
        j = JOBS[tid]
        dur = float(j["durSec"])
        e, tt, dt = envelope(x, sr, 0.0, dur, frame_ms=1.0, smooth=3)
        pk = float(np.max(e))
        dry = rms(seg(x, sr, 0.025, 0.06))
        tail = rms(seg(x, sr, 0.1, 3.0))
        sl, sr2 = seg(L, sr, 0.1, 3.0), seg(R, sr, 0.1, 3.0)
        side = 0.5 * (sl - sr2)
        corr = float(np.corrcoef(sl, sr2)[0, 1]) if np.std(sl) > 0 and np.std(sr2) > 0 else 1.0
        # first echo peak after 0.07
        i0 = int(0.07 / dt)
        im = i0 + int(np.argmax(e[i0:]))
        d = {"cc": cc, "dryRmsDbfs": round(db(dry), 2), "tailRmsDbfs": round(db(tail), 2),
             "tailSideDbfs": round(db(rms(side)), 2), "lrCorr": round(corr, 4),
             "maxAbsLRDiff": round(float(np.max(np.abs(sl - sr2))), 9),
             "firstEchoTimeSec": round(float(tt[im]), 4),
             "firstEchoRelDryDb": round(db(float(e[im])) - db(pk), 2)}
        out["level"][cc] = d
    return out


def band_rt60(x, sr, t0, t1, fcen=None, frame_ms=10.0):
    s = seg(x, sr, t0, t1)
    if len(s) < 2000:
        return None, None
    if fcen is not None:
        # 4th-order-ish octave band via FFT brickwall (zero-phase) with soft edges
        n = len(s)
        X = np.fft.rfft(s * np.hanning(n))
        f = np.fft.rfftfreq(n, 1.0 / sr)
        lo, hi = fcen / math.sqrt(2.0), fcen * math.sqrt(2.0)
        w = np.clip((f - lo * 0.85) / (lo * 0.15), 0, 1) * np.clip((hi * 1.15 - f) / (hi * 0.15), 0, 1)
        s = np.fft.irfft(X * w, n)
    e, tt, dt = envelope(s, sr, t0, t1, frame_ms=frame_ms, smooth=3)
    if len(e) < 10:
        return None, None
    edb = 20 * np.log10(np.maximum(e, 1e-9))
    pk = float(np.max(edb))
    i_pk = int(np.argmax(edb))
    mask = (np.arange(len(e)) >= i_pk) & (edb <= pk - 5.0) & (edb >= pk - 25.0)
    if np.sum(mask) < 5:
        return None, pk
    k, b = np.polyfit(tt[mask] - t0, edb[mask], 1)
    if k >= -0.05:
        return None, pk
    return round(60.0 / (-k), 2), round(pk, 2)


def reverb_metrics():
    out = {"level": {}, "time_cc92": {}}
    for pref, key in (("f2_reverb_level_", "level"), ("f2_reverb_time_cc92_", "time_cc92")):
        for tid in sorted(k for k in JOBS if k.startswith(pref)):
            cc = int(tid.split("_")[-1])
            a, sr = load(tid)
            x = a.mean(axis=1)
            L, R = a[:, 0], a[:, 1]
            j = JOBS[tid]
            dur = float(j["durSec"])
            off = float(j["noteOffSec"])
            t0 = off + 0.04
            t1 = off + 3.5
            dry = rms(seg(x, sr, 0.025, 0.06))
            tail = rms(seg(x, sr, off + 0.05, off + 2.0))
            sl, sr2 = seg(L, sr, off + 0.05, off + 1.5), seg(R, sr, off + 0.05, off + 1.5)
            side = 0.5 * (sl - sr2)
            mid = 0.5 * (sl + sr2)
            corr = float(np.corrcoef(sl, sr2)[0, 1]) if np.std(sl) > 0 and np.std(sr2) > 0 else 1.0
            rt_all, pk = band_rt60(x, sr, t0, min(t1, dur))
            bands = {}
            for fc in (125, 250, 500, 1000, 2000, 4000, 8000):
                rt_b, pk_b = band_rt60(x, sr, t0, min(t1, dur), fcen=fc)
                bands[str(fc)] = {"rt60": rt_b, "peakDbfs": pk_b}
            d = {"cc": cc, "dryRmsDbfs": round(db(dry), 2), "tailRmsDbfs": round(db(tail), 2),
                 "rt60Sec": rt_all, "rt60Bands": bands,
                 "tailSideDbfs": round(db(rms(side)), 2), "tailMidDbfs": round(db(rms(mid)), 2),
                 "lrCorr": round(corr, 4), "sideToMidDb": round(db(rms(side)) - db(rms(mid)), 2),
                 "tailPeakDbfs": pk}
            out[key][cc] = d
    return out


# ---------------- B13/B22 Osc ----------------
def osc_metrics():
    out = {"xmod": {}, "ext": {}}
    for tid in sorted(k for k in JOBS if k.startswith("f2_xmod_")):
        _, rname, x = tid.split("_")[2], tid.split("_")[2], int(tid.split("_")[-1])
        # tid = f2_xmod_{rname}_{x}
        parts = tid.split("_")
        rname, x = parts[2], int(parts[3])
        a, sr = load(tid)
        xm = a.mean(axis=1)
        j = JOBS[tid]
        off = float(j["noteOffSec"])
        t0, t1 = 0.18, min(0.58, off - 0.03)
        sp = spectral(xm, sr, t0, t1, 30, 12000)
        f0 = fine_pitch(xm, sr, t0, t1, 30, 4000, pad=8)
        s = seg(xm, sr, t0, t1)
        n = len(s)
        nfft = 1 << 17
        X = np.abs(np.fft.rfft(s * np.hanning(n), nfft))
        f = np.fft.rfftfreq(nfft, 1.0 / sr)
        # count spectral peaks above -25 dB of max, separated by >= 1.5%
        Xc = X.copy()
        pkmax = float(np.max(Xc)) if len(Xc) else 0.0
        count = 0
        peaks = []
        for _ in range(24):
            i = int(np.argmax(Xc))
            if pkmax <= 0 or Xc[i] < pkmax * 10 ** (-25 / 20.0):
                break
            count += 1
            if len(peaks) < 8:
                peaks.append([round(float(f[i]), 1), round(db(Xc[i] / pkmax), 1)])
            Xc[max(0, i - max(20, int(0.015 * i))) : min(len(Xc), i + max(20, int(0.015 * i)))] = 0
        # energy spread: bandwidth around centroid (Hz)
        P = X ** 2 + 1e-20
        cen = float((f * P).sum() / P.sum())
        bw = math.sqrt(max(0.0, float(((f - cen) ** 2 * P).sum() / P.sum())))
        out["xmod"][tid] = {**sp, "f0Hz": round(f0, 1), "peakCount": count, "top8": peaks,
                            "bandwidthHz": round(bw, 1), "rmsDbfs": round(db(rms(s)), 2)}
    for tid in sorted(k for k in JOBS if k.startswith("f2_ext_wave_")):
        parts = tid.split("_")
        w, col = int(parts[3]), int(parts[5])
        a, sr = load(tid)
        xm = a.mean(axis=1)
        j = JOBS[tid]
        off = float(j["noteOffSec"])
        t0, t1 = 0.15, min(0.55, off - 0.03)
        sp = spectral(xm, sr, t0, t1, 20, 12000)
        f0 = fine_pitch(xm, sr, t0, t1, 25, 4000, pad=8)
        s = seg(xm, sr, t0, t1)
        out["ext"][tid] = {**sp, "wave": w, "color": col, "f0Hz": round(f0, 1)}
    return out


# ---------------- B05 Porta ----------------
def porta_metrics():
    out = {}
    for tid in sorted(k for k in JOBS if k.startswith("f2_porta_")):
        parts = tid.split("_")
        vm, leg, cc5, pat = parts[2], int(parts[3][3:]), int(parts[5]), parts[6]
        a, sr = load(tid)
        x = a.mean(axis=1)
        ts, fs = pitch_traj(x, sr, 0.0, 3.2, win_ms=20, hop_ms=3, fmin=180, fmax=1200)
        d = {"vm": vm, "legato": leg, "cc5": cc5, "pattern": pat}
        if len(fs) < 20:
            out[tid] = d
            continue
        # smooth outlier
        fsm = fs.copy()
        for i in range(1, len(fs) - 1):
            w = fs[max(0, i - 2) : min(len(fs), i + 3)]
            med = float(np.median(w))
            if abs(fs[i] - med) > 0.10 * med:
                fsm[i] = med
        notes = 69.0 + 12.0 * np.log2(np.maximum(fsm, 1e-9) / 440.0)
        t_on2 = 0.55
        if pat == "sep":
            t_on2 = 0.58
        pre = ts < (t_on2 - 0.04)
        post = ts > 2.6
        n0 = float(np.median(notes[pre])) if np.any(pre) else float("nan")
        n1 = float(np.median(notes[post])) if np.any(post) else float("nan")
        d["noteStart"] = round(n0, 2)
        d["noteEnd"] = round(n1, 2)
        # pitch at key times
        for tq in (0.12, 0.50, 0.62, 0.72, 0.85, 1.0, 1.5, 2.5):
            ii = int(np.argmin(np.abs(ts - tq)))
            d[f"noteAt{int(tq*1000)}ms"] = round(float(notes[ii]), 2)
        if abs(n1 - n0) > 0.5:
            # start of glide: first time after t_on2-0.05 where note leaves n0 by >0.2 st
            t_start = None
            for i in range(len(notes)):
                if ts[i] >= t_on2 - 0.06 and abs(notes[i] - n0) > 0.2:
                    t_start = float(ts[i])
                    break
            d["glideStartMs"] = round((t_start - t_on2) * 1000, 1) if t_start is not None else None
            for frac in (0.1, 0.5, 0.9):
                tgt = n0 + frac * (n1 - n0)
                jj = None
                for i in range(len(notes)):
                    if ts[i] >= t_on2 - 0.06 and ((n1 > n0 and notes[i] >= tgt) or (n1 < n0 and notes[i] <= tgt)):
                        jj = i
                        break
                d[f"glide{int(frac*100)}Ms"] = round((float(ts[jj]) - t_on2) * 1000, 1) if jj is not None else None
            # glide duration: time from leaving -10% to reaching +90%
            if d.get("glide10Ms") is not None and d.get("glide90Ms") is not None:
                d["glide10_90Ms"] = round(d["glide90Ms"] - d["glide10Ms"], 1)
            # exponential time constant fit on glide region (note vs time)
            sel = (ts >= t_on2) & (ts <= t_on2 + 1.2) & (np.abs(notes - n1) > 0.03)
            if np.sum(sel) > 5:
                # fit ln|n1 - note| = a + b*t  -> tau = -1/b
                lhs = np.log(np.maximum(np.abs(n1 - notes[sel]), 1e-4))
                k, _ = np.polyfit(ts[sel], lhs, 1)
                if k < -0.05:
                    d["glideTauMs"] = round(-1000.0 / k, 1)
        # envelope around t_on2 to detect retrigger/overshoot
        e, tt, dt = envelope(x, sr, 0.0, 3.2, frame_ms=4.0, smooth=3)
        def lvl(t0, t1):
            s = e[(tt >= t0) & (tt < t1)]
            return round(db(rms(s)), 2) if len(s) else None
        d["env_450_540ms"] = lvl(0.45, 0.54)
        d["env_555_620ms"] = lvl(0.555, 0.62)
        d["env_650_750ms"] = lvl(0.65, 0.75)
        d["env_800_1000ms"] = lvl(0.8, 1.0)
        # polyphony: on sep pattern, check if both notes present at 0.52-0.57 (gap) and 0.62-0.8
        if pat == "sep":
            ii = (ts >= 0.47) & (ts <= 0.56)
            d["gapSounding"] = lvl(0.47, 0.56)
            d["gapEnvRms"] = lvl(0.47, 0.56)
        # Unison/detune spread: pitch frame std around local median (0.15..0.45)
        win = (ts > 0.15) & (ts < 0.45)
        if np.sum(win) > 6:
            seg_n = notes[win]
            d["spreadPreSt"] = round(float(np.std(seg_n)), 3)
        out[tid] = d
    return out


# ---------------- B19 Pitch Env ----------------
def penv_metrics():
    out = {}
    for tid in sorted(k for k in JOBS if k.startswith("f2_penv_depth_")):
        cc = int(tid.split("_")[-1])
        a, sr = load(tid)
        x = a.mean(axis=1)
        j = JOBS[tid]
        off = float(j["noteOffSec"])
        ts, fs = pitch_traj(x, sr, 0.02, off, win_ms=20, hop_ms=3, fmin=120, fmax=1200)
        d = {"cc": cc}
        if len(fs) < 20:
            out[cc] = d
            continue
        fsm = fs.copy()
        for i in range(1, len(fs) - 1):
            w = fs[max(0, i - 2) : min(len(fs), i + 3)]
            med = float(np.median(w))
            if abs(fs[i] - med) > 0.10 * med:
                fsm[i] = med
        c = 1200.0 * np.log2(np.maximum(fsm, 1e-9) / 261.626)
        settled = float(np.median(c[-30:]))
        i_ext = int(np.argmax(np.abs(c - settled)))
        d["settledCents"] = round(settled, 1)
        d["extremeCents"] = round(float(c[i_ext] - settled), 1)
        d["timeExtremeMs"] = round(float(ts[i_ext] * 1000), 1)
        d["excursionSt"] = round(float((c[i_ext] - settled) / 100.0), 3)
        # settle: last time |c-settled| > 50 cents
        idx = np.where(np.abs(c - settled) > 50.0)[0]
        d["settleMs"] = round(float(ts[idx[-1]] * 1000), 1) if len(idx) else 0.0
        d["endCents"] = round(float(np.median(c[-8:])), 1)
        # decay shape: time from extreme to 10%, 50% of excursion
        exc = float(c[i_ext] - settled)
        for frac in (0.1, 0.5, 0.9):
            tgt_rem = (1 - frac) * abs(exc)
            jj = None
            for i in range(i_ext, len(c)):
                if abs(c[i] - settled) <= tgt_rem:
                    jj = i
                    break
            d[f"decay{int(frac*100)}Ms"] = round(float((ts[jj] - ts[i_ext]) * 1000), 1) if jj is not None else None
        out[cc] = d
    return out


# ---------------- B18 Self-osc low ----------------
def selfosc_metrics():
    out = {}
    for tid in sorted(k for k in JOBS if k.startswith("f2_selfosc_low_")):
        cc = int(tid.split("_")[-1])
        a, sr = load(tid)
        x = a.mean(axis=1)
        f = fine_pitch(x, sr, 0.4, 0.95, 15, 600, pad=8)
        s = seg(x, sr, 0.3, 0.95)
        exp_midi = cc + 16.0
        exp_hz = 440.0 * 2 ** ((exp_midi - 69.0) / 12.0)
        out[cc] = {
            "cc": cc, "f0Hz": round(f, 3),
            "midi": round(69.0 + 12.0 * math.log2(max(f, 1e-6) / 440.0), 3),
            "expectedMidi": exp_midi, "expectedHz": round(exp_hz, 3),
            "errorCents": round(1200.0 * math.log2(max(f, 1e-6) / exp_hz), 1),
            "rmsDbfs": round(db(rms(s)), 2),
        }
    return out


def main():
    res = {}
    for name, fn in (
        ("amp_env", amp_env_metrics),
        ("fenv", fenv_metrics),
        ("delay", delay_metrics),
        ("reverb", reverb_metrics),
        ("osc", osc_metrics),
        ("porta", porta_metrics),
        ("penv", penv_metrics),
        ("selfosc", selfosc_metrics),
    ):
        print("analyzing", name, flush=True)
        res[name] = fn()
    (A / "audit_fixups2_metrics.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    # compact summary
    print("\n=== B03 AMP ENV ===")
    for fam in ("attack", "decay", "release"):
        print(fam)
        for cc, d in sorted(res["amp_env"][fam].items()):
            if fam == "attack":
                print(f" CC{cc}: t10={d.get('t10Ms')} t50={d.get('t50Ms')} t90={d.get('t90Ms')} t95={d.get('t95Ms')} t99={d.get('t99Ms')} pk={d.get('peakTimeMs')} end={d.get('endLevelRelPeakDb')} pkdB={d.get('peakDbfs')}")
            elif fam == "decay":
                print(f" CC{cc}: tau={d.get('decayTauMs')} to6={d.get('to6Ms')} to20={d.get('to20Ms')} to40={d.get('to40Ms')} sus={d.get('sustainRelPeakDb')} settled={d.get('settled')}")
            else:
                print(f" CC{cc}: pre={d.get('preOffRelPeakDb')} rel10={d.get('rel10Ms')} rel20={d.get('rel20Ms')} rel30={d.get('rel30Ms')} rel90={d.get('rel90Ms')} tau={d.get('releaseTauMs')} floor={d.get('toFloorMs')}")
    print("\n=== B23 FENV ===")
    for fam in ("attack", "decay", "release", "depth"):
        print(fam)
        for cc, d in sorted(res["fenv"][fam].items()):
            print(f" CC{cc}: {json.dumps(d)}")
    print("\n=== B09 DELAY ===")
    for cc, d in sorted(res["delay"]["time"].items()):
        print(f" time CC13={cc}: {json.dumps(d)}")
    for cc, d in sorted(res["delay"]["level"].items()):
        print(f" level CC94={cc}: {json.dumps(d)}")
    print("\n=== B10 REVERB ===")
    for k in ("level", "time_cc92"):
        for cc, d in sorted(res["reverb"][k].items()):
            print(f" {k} {cc}: rms={d.get('tailRmsDbfs')} rt={d.get('rt60Sec')} side={d.get('tailSideDbfs')} corr={d.get('lrCorr')} s2m={d.get('sideToMidDb')} bands={ {kk: vv.get('rt60') for kk, vv in d.get('rt60Bands', {}).items()} }")
    print("\n=== B13 XMOD ===")
    for tid, d in sorted(res["osc"]["xmod"].items()):
        print(f" {tid}: rms={d.get('rmsDbfs')} cen={d.get('centroidHz')} f0={d.get('f0Hz')} pk={d.get('peakCount')} bw={d.get('bandwidthHz')} top={d.get('top8')}")
    print("\n=== B22 EXT ===")
    for tid, d in sorted(res["osc"]["ext"].items()):
        print(f" {tid}: rms={d.get('rmsDbfs')} peak={d.get('peakDbfs')} cen={d.get('centroidHz')} f0={d.get('f0Hz')} peaks={d.get('topPeaksHzRelDb')}")
    print("\n=== B05 PORTA ===")
    for tid, d in sorted(res["porta"].items()):
        print(f" {tid.replace('f2_porta_','')}: start={d.get('noteStart')} end={d.get('noteEnd')} at120={d.get('noteAt120ms')} at620={d.get('noteAt620ms')} at1000={d.get('noteAt1000ms')} g10={d.get('glide10Ms')} g50={d.get('glide50Ms')} g90={d.get('glide90Ms')} tau={d.get('glideTauMs')} env={d.get('env_450_540ms')}/{d.get('env_555_620ms')}/{d.get('env_650_750ms')} spread={d.get('spreadPreSt')} gap={d.get('gapSounding')}")
    print("\n=== B19 PENV ===")
    for cc, d in sorted(res["penv"].items()):
        print(f" CC{cc}: {json.dumps(d)}")
    print("\n=== B18 SELFOSC ===")
    for cc, d in sorted(res["selfosc"].items()):
        print(f" CC{cc}: {json.dumps(d)}")


if __name__ == "__main__":
    main()
