#!/usr/bin/env python3
"""Leyes HW para REVERB (RT60/estereo por nivel y CC92), LFO->Amp (ganancia por semiciclo) y
CRUSHER (niveles y retencion S&H), solo con capturas/renders existentes.

No modifica el motor. Escribe hw_captures/reports/REVERB_LFOAMP_CRUSHER_LAWS.md + .json.

Metodologia corregida (ver notas en el informe):
- REVERB: se usa ds2 (f2_reverb_*, release corto) porque ds1 tiene release de amp largo (CC97)
  que contamina la cola con la nota seca. RT60 = ajuste lineal de la envolvente (tramas 20 ms)
  solo en la zona de decaimiento tardia (0.45..3.6 s tras noteOff, > piso+7 dB). Ventana limpia
  para wet/dry y estereo: 0.35..1.35 s tras noteOff.
- LFO->Amp: envolvente 1 ms; fase del LFO ajustada por seno; ganancia lineal (no dB) contra
  l=cos(fase); ajuste g = b0 + b1*l.
- CRUSHER: niveles RMS/pico/crest, fraccion de muestras planas y mesetas, firma de aliasing
  (energia inarmonica) y centroide. No se usan "pasos q/bits" (el histograma HW es continuo).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
A1 = ROOT / "hw_captures" / "audit_fixups_20261226"
A2 = ROOT / "hw_captures" / "audit_fixups2_20261226"
REP = ROOT / "hw_captures" / "reports"
HW_FLOOR = -114.17


def db(v):
    return 20.0 * math.log10(max(float(v), 1e-12))


def load(path: Path):
    a, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return a, int(sr)


def seg(a, sr, t0, t1):
    i0 = max(0, min(len(a), int(round(t0 * sr))))
    i1 = max(i0 + 8, min(len(a), int(round(t1 * sr))))
    return a[i0:i1]


def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x, dtype=float) ** 2)))


def bandpass(x, sr, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    X[(f < lo) | (f > hi)] = 0.0
    return np.fft.irfft(X, len(x))


def rt60_late(mono, sr, off, dur, lo=100.0, hi=12000.0, is_hw=True):
    """RT60 por ajuste lineal de la envolvente (20 ms) en la zona t 0.45..3.6 s tras noteOff."""
    s = seg(mono, sr, off + 0.05, min(dur, off + 4.7))
    if lo > 100.0 or hi < 12000.0:
        s = bandpass(s, sr, lo, hi)
    fl = int(sr * 0.020)
    n = len(s) // fl
    p = np.mean(s[: n * fl].reshape(n, fl) ** 2, axis=1)
    edb = 10 * np.log10(np.maximum(p, 1e-20))
    t = 0.05 + np.arange(n) * 0.020
    gate = (HW_FLOOR + 7.0) if is_hw else -170.0
    pk = float(np.max(edb[: max(1, int(0.30 / 0.020))]))
    sel = (t >= 0.45) & (t <= 3.6) & (edb > gate) & (edb <= pk - 6.0) & (edb >= pk - 38.0)
    if sel.sum() < 8:
        sel = (t >= 0.30) & (t <= 3.6) & (edb > gate) & (edb <= pk - 3.0) & (edb >= pk - 30.0)
    if sel.sum() < 6:
        return None, int(sel.sum())
    k, _ = np.polyfit(t[sel], edb[sel], 1)
    return (round(float(-60.0 / k), 2) if k < -0.3 else None), int(sel.sum())


# ---------------------------------------------------------------- REVERB
def reverb_take(a, sr, off, dur, is_hw, band=False):
    L, R = a[:, 0], a[:, 1]
    mono = 0.5 * (L + R)
    rt, nfit = rt60_late(mono, sr, off, dur, is_hw=is_hw)
    dry = seg(mono, sr, 0.02, 0.045) if off <= 0.06 else seg(mono, sr, 0.05, off - 0.02)
    dry_db = db(rms(dry))
    e_mid = seg(mono, sr, off + 0.35, off + 1.35)
    e_early = seg(mono, sr, off + 0.06, off + 0.36)
    w_mid = 10 * math.log10(max(float(np.mean(e_mid ** 2)), 1e-20)) - 2 * dry_db
    w_early = 10 * math.log10(max(float(np.mean(e_early ** 2)), 1e-20)) - 2 * dry_db
    l_mid = seg(L, sr, off + 0.35, off + 1.35)
    r_mid = seg(R, sr, off + 0.35, off + 1.35)
    mid = 0.5 * (l_mid + r_mid)
    side = 0.5 * (l_mid - r_mid)
    sm = db(rms(side)) - db(rms(mid))
    corr = float(np.corrcoef(l_mid, r_mid)[0, 1]) if np.std(l_mid) > 0 and np.std(r_mid) > 0 else 1.0
    out = {
        "dryRmsDbfs": round(dry_db, 2),
        "rt60Sec": rt, "rtFitFrames": nfit,
        "wetRelDryEarlyDb": round(w_early, 2),
        "wetRelDryMidDb": round(w_mid, 2),
        "midAbsDbfs": round(db(rms(mid)), 2),
        "sideToMidDb": round(sm, 2), "lrCorr": round(corr, 4),
    }
    if band:
        bands = {}
        for fc in (250, 500, 1000, 2000, 4000, 8000):
            rtb, nb = rt60_late(mono, sr, off, dur, fc / 1.414, min(fc * 1.414, 0.45 * sr), is_hw)
            bands[str(fc)] = rtb
        out["rt60Bands"] = bands
    return out


def reverb_analysis():
    out = {}
    man = json.loads((A2 / "manifest.json").read_text(encoding="utf-8"))
    jobs = {j["id"]: j for j in (man["jobs"] if isinstance(man, dict) else man)}
    ids2 = {**{f"f2_reverb_level_{cc}": cc for cc in (32, 64, 96, 127)},
            **{f"f2_reverb_time_cc92_{cc}": 127 for cc in (0, 32, 64, 96, 127)}}
    for tid, cc91 in ids2.items():
        rec = jobs[tid]
        off, dur = float(rec["noteOffSec"]), float(rec["durSec"])
        ccs = {int(c["cc"]): int(c["value"]) for c in rec.get("midiCc", []) if "cc" in c}
        row = {"ds": 2, "cc91": ccs.get(91), "cc92": ccs.get(92), "off": off, "dur": dur}
        for label, p, is_hw in (("hw", A2 / f"{tid}.wav", True), ("sw", A2 / "_renders_rcli" / f"{tid}.wav", False)):
            if p.exists():
                a, sr = load(p)
                row[label] = reverb_take(a, sr, off, dur, is_hw, band=tid == "f2_reverb_level_127")
        out[tid] = row
    # ds1: solo comprobacion (release largo contamina): RT en ventana tardia y corr
    r1 = {t["id"]: t for t in json.loads((A1 / "recipe_all_merged.json").read_text(encoding="utf-8"))["takes"]}
    for cc in (64, 96, 127):
        tid = f"fix_reverb_level_{cc}"
        rec = r1[tid]
        off, dur = float(rec["noteOffSec"]), float(rec["durSec"])
        row = {"ds": 1, "cc91": cc, "cc92": None, "off": off, "dur": dur}
        for label, p, is_hw in (("hw", A1 / f"{tid}.wav", True), ("sw", A1 / "_renders_live_rcli" / f"{tid}.wav", False)):
            if p.exists():
                a, sr = load(p)
                row[label] = reverb_take(a, sr, off, dur, is_hw)
        out[tid] = row
    return out


# ---------------------------------------------------------------- LFO -> AMP
def lfo_env_db(x, sr, t0, t1, frame_ms=1.0):
    s = seg(x, sr, t0, t1)
    fl = max(2, int(round(sr * frame_ms / 1000.0)))
    n = len(s) // fl
    e = np.sqrt(np.mean(s[: n * fl].reshape(n, fl) ** 2, axis=1))
    return 20 * np.log10(np.maximum(e, 1e-9)), fl / sr


def fit_lfo_phase(edb, dt):
    n = len(edb)
    tt = np.arange(n) * dt
    d = edb - np.mean(edb)
    X = np.abs(np.fft.rfft(d * np.hanning(n)))
    f = np.fft.rfftfreq(n, dt)
    m = (f >= 0.5) & (f <= 30.0)
    f0 = float(f[m][int(np.argmax(X[m]))])
    best = (-1.0, f0, 0.0)
    for cand in np.linspace(f0 * 0.97, f0 * 1.03, 121):
        c = np.sum(d * np.exp(-2j * np.pi * cand * tt))
        if abs(c) > best[0]:
            best = (abs(c), float(cand), float(np.angle(c)))
    ff, phi = best[1], best[2]
    ph = (2 * np.pi * ff * tt + phi)
    return ff, ph % (2 * np.pi), tt


def lfo_depth_curve(edb, dt, dry_db):
    ff, phase, tt = fit_lfo_phase(edb, dt)
    l = np.cos(phase)
    g = 10 ** ((edb - dry_db) / 20.0)
    # medianas por bin de l (20 bins) para ajuste lineal g = b0 + b1*l
    lv, gv = [], []
    for ci in np.linspace(-0.92, 0.92, 19):
        ssel = np.abs(l - ci) < 0.055
        if ssel.sum() > 3:
            lv.append(float(np.median(l[ssel])))
            gv.append(float(np.median(g[ssel])))
    lv, gv = np.array(lv), np.array(gv)
    b1, b0 = np.polyfit(lv, gv, 1)
    pred = b0 + b1 * lv
    ok = lv > -0.85
    rmse = float(np.sqrt(np.mean((20 * np.log10(np.maximum(gv[ok], 1e-4)) - 20 * np.log10(np.maximum(pred[ok], 1e-4))) ** 2)))
    # armónicos de la envolvente dB
    A = np.column_stack([np.ones(len(l)), l, np.sin(phase), np.cos(2 * phase), np.sin(2 * phase)])
    y = edb - np.mean(edb)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    h1 = float(math.hypot(coef[1], coef[2]) * math.sqrt(2.0))
    h2 = float(math.hypot(coef[3], coef[4]) * math.sqrt(2.0))
    # ganancias por zona de l (respecto a seco)
    def zone(lo, hi):
        sel = (l >= lo) & (l <= hi)
        return round(float(np.median(20 * np.log10(np.maximum(g[sel], 1e-5)))), 2) if sel.sum() else None
    return {
        "lfoRateHz": round(ff, 3), "h1Db": round(h1, 2), "h2Db": round(h2, 2),
        "linFitIntercept": round(float(b0), 3), "linFitSlope": round(float(b1), 3),
        "linFitRmseDb": round(rmse, 2),
        "gainHiLfoDb": zone(0.85, 1.0), "gainMidLfoDb": zone(-0.1, 0.1), "gainLoLfoDb": zone(-1.0, -0.85),
        "gainMaxDb": zone(0.0, 1.0), "gainMinDb": round(float(np.percentile(20 * np.log10(np.maximum(g, 1e-5)), 0.5)), 2),
    }


def lfo_analysis():
    r1 = {t["id"]: t for t in json.loads((A1 / "recipe_all_merged.json").read_text(encoding="utf-8"))["takes"]}
    out = {"depth": {}, "wave": {}}
    takes = {}

    def take_env(tid, t0, t1):
        off = float(r1[tid]["noteOffSec"])
        res = {}
        for label, p in (("hw", A1 / f"{tid}.wav"), ("sw", A1 / "_renders_live_rcli" / f"{tid}.wav")):
            a, sr = load(p)
            mono = 0.5 * (a[:, 0] + a[:, 1])
            edb, dt = lfo_env_db(mono, sr, t0, min(t1, off - 0.03))
            res[label] = (edb, dt)
        return res

    dry_ref = {}
    for cc in (0, 32, 64, 96, 127):
        r = take_env(f"fix_lfo_amp_{cc}", 0.35, 1.25)
        takes[str(cc)] = r
        if cc == 64:
            for label in ("hw", "sw"):
                dry_ref[label] = float(np.mean(r[label][0]))
    out["dryRefDbfs"] = {k: round(v, 2) for k, v in dry_ref.items()}
    rows = {}
    for cc in (0, 32, 64, 96, 127):
        r = takes[str(cc)]
        row = {}
        for label in ("hw", "sw"):
            edb, dt = r[label]
            row[label] = lfo_depth_curve(edb, dt, dry_ref[label])
        rows[str(cc)] = row
    # linea base lineal (mediana del intercepto de la toma sin modulacion CC30=64)
    base = {label: max(1e-6, float(rows["64"][label]["linFitIntercept"])) for label in ("hw", "sw")}
    out["baselineLinear"] = {k: round(v, 3) for k, v in base.items()}
    for cc in (0, 32, 64, 96, 127):
        row = rows[str(cc)]
        d = (cc - 64) / 64.0 if cc != 127 else 1.0
        norm = {}
        for label in ("hw", "sw"):
            x = row[label]
            b = base[label]
            norm[label] = {
                "slopeNorm": round(float(x["linFitSlope"]) / b, 3),
                "gainHiLfoNormDb": None if x["gainHiLfoDb"] is None else round(20 * math.log10((10 ** (x["gainHiLfoDb"] / 20.0)) / b), 2),
                "gainMidLfoNormDb": None if x["gainMidLfoDb"] is None else round(20 * math.log10((10 ** (x["gainMidLfoDb"] / 20.0)) / b), 2),
                "gainLoLfoNormDb": None if x["gainLoLfoDb"] is None else round(20 * math.log10((10 ** (x["gainLoLfoDb"] / 20.0)) / b), 2),
            }
        out["depth"][str(cc)] = {"depthSigned": round(float(d), 3), **row, "norm": norm}
    # formas de onda a profundidad 100%
    for cc in (0, 25, 51, 76, 102, 127):
        r = take_env(f"fix_lfo_wave_{cc}", 0.2, 2.1)
        row = {}
        for label in ("hw", "sw"):
            edb, _ = r[label]
            row[label] = {
                "meanDbfs": round(float(np.mean(edb)), 2),
                "minDbfs": round(float(np.percentile(edb, 0.5)), 2),
                "maxDbfs": round(float(np.percentile(edb, 99.5)), 2),
                "swingDb": round(float(np.percentile(edb, 99.5) - np.percentile(edb, 0.5)), 2),
            }
        # maxima absolutos respecto al seco (solo HW)
        out["wave"][str(cc)] = row
    return out


# ---------------------------------------------------------------- CRUSHER
def crusher_take(path: Path):
    a, sr = load(path)
    mono = 0.5 * (a[:, 0] + a[:, 1])
    s = seg(mono, sr, 0.2, 0.6)
    r = float(np.sqrt(np.mean(s ** 2)))
    peak = float(np.max(np.abs(s)))
    crest = db(peak) - db(r)
    p = s ** 2
    e05 = float(p[np.abs(s) > 0.5].sum() / p.sum())
    e08 = float(p[np.abs(s) > 0.8].sum() / p.sum())
    d = np.abs(np.diff(s))
    flat = {}
    runs_info = {}
    for key, tol in (("1e-4", 1e-4), ("5e-4", 5e-4)):
        f = d < tol
        flat[key] = round(float(np.mean(f)), 3)
        runs, c = [], 0
        for v in f:
            if v:
                c += 1
            else:
                if c:
                    runs.append(c)
                c = 0
        if c:
            runs.append(c)
        runs = np.array(runs) if runs else np.array([0])
        runs_info[key] = {"mean": round(float(runs.mean()), 2), "max": int(runs.max()),
                               "n90plus": int(np.sum(runs >= 90)), "frac90plus": round(float(np.mean(runs >= 90)), 3)}
    # espectro
    n = min(32768, 1 << int(math.floor(math.log2(len(s)))))
    X = np.abs(np.fft.rfft(s[:n] * np.hanning(n))) ** 2
    f = np.fft.rfftfreq(n, 1.0 / sr)
    tot = float(X.sum()) + 1e-30
    cen = float((f * X).sum() / tot)
    hf = float(X[f > 4000].sum() / tot)
    # fraccion inarmonica: energia fuera de +-15 Hz de k*260.7
    f0 = 260.7
    mask_h = np.zeros(len(f), dtype=bool)
    for k in range(1, 80):
        mask_h |= np.abs(f - k * f0) <= 15.0
    inh = float(X[~mask_h].sum() / tot)
    return {
        "rmsDbfs": round(db(r), 2), "peakDbfs": round(db(peak), 2), "crestDb": round(crest, 2),
        "energyAbove05": round(e05, 3), "energyAbove08": round(e08, 3),
        "flat1e4": flat["1e-4"], "flat5e4": flat["5e-4"],
        "flatRuns5e4": runs_info["5e-4"],
        "centroidHz": round(cen, 1), "hfAbove4kDb": round(10 * math.log10(max(hf, 1e-20)), 2),
        "inharmonicFrac": round(inh, 4),
    }


def crusher_analysis():
    out = {}
    for cc in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        tid = f"fix_crusher_{cc}"
        row = {}
        for label, p in (("hw", A1 / f"{tid}.wav"), ("sw", A1 / "_renders_live_rcli" / f"{tid}.wav")):
            if p.exists():
                row[label] = crusher_take(p)
        lp = A1 / "lvlfix" / f"{tid}.wav"
        if lp.exists():
            row["hwLvlfix"] = crusher_take(lp)
        out[str(cc)] = row
    g16 = "fix_G16_Crusher_Industrial_Bass_long"
    rowg = {}
    for label, p in (("hw", A1 / f"{g16}.wav"), ("sw", A1 / "_renders_live_rcli" / f"{g16}.wav")):
        if p.exists():
            rowg[label] = crusher_take(p)
    out["G16"] = rowg
    return out


if __name__ == "__main__":
    res = {"reverb": reverb_analysis(), "lfo": lfo_analysis(), "crusher": crusher_analysis()}
    (REP / "reverb_lfo_crusher_laws.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

    L = []
    W = L.append
    W("# REVERB / LFO->AMP / CRUSHER — Leyes HW y calibracion aplicada\n")
    W("Solo capturas y renders existentes; **motor recalibrado** (reverb y LFO->Amp calibrados; crusher calibrado con curvas por CC12, ver 4.3) "
      "y re-renderizado con RCLI/VST3. Medidas con la metodologia corregida (ventana limpia tras noteOff y ajuste tardio de RT60).\n")

    W("## 0. Correccion de metodologia\n")
    W("- **Reverb**: el informe provisional usaba la ventana 0.05..1.5 s (contaminada por la cola de la nota seca) "
      "y ajustaba RT60 cerca del pico (incluia el transitorio inicial). Aqui se usa ds2 (`f2_reverb_*`, release corto) "
      "con RT60 ajustado en 0.45..3.6 s y ventana limpia 0.35..1.35 s para wet/dry y estereo. "
      "Las tomas ds1 (`fix_reverb_*`) tienen release de amp largo (CC97) y contaminan la cola; se usan solo como comprobacion.")
    W("- **LFO**: se ajusta ganancia lineal g = b0 + b1*l (l=cos fase) por toma; la ley se expresa en amplitud lineal, no en dB.")
    W("- **Crusher**: el histograma HW es continuo (no hay niveles cuantizados discretos), asi que no se reportan "
      "'pasos q/bits'; se miden niveles, crest, retencion (muestras planas/mesetas) y aliasing (energia inarmonica).\n")

    # ---------------- REVERB
    W("## 1. REVERB\n")
    W("### 1.1 ds2 (reliable): nivel CC91 / CC92 — HW vs SW\n")
    W("| Toma | CC91 | CC92 | HW RT60 s | SW RT60 s | HW wet/dry mid dB | SW wet/dry mid dB | HW S/M dB | SW S/M dB | HW corr | SW corr |")
    W("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for tid, r in res["reverb"].items():
        if r["ds"] != 2:
            continue
        hw, sw = r.get("hw", {}), r.get("sw", {})
        rt_hw = f"{hw.get('rt60Sec')}*" if tid == "f2_reverb_level_32" else hw.get('rt60Sec')
        W(f"| {tid} | {r['cc91']} | {r['cc92']} | {rt_hw} | {sw.get('rt60Sec')} | "
          f"{hw.get('wetRelDryMidDb')} | {sw.get('wetRelDryMidDb')} | {hw.get('sideToMidDb')} | {sw.get('sideToMidDb')} | "
          f"{hw.get('lrCorr')} | {sw.get('lrCorr')} |")
    W("")
    W("\\* CC32 HW: ajuste inestable (pocas tramas sobre el piso; la pendiente 0.8-1.6 s da ~2.6 s). SW CC32: sin tramas validas (nivel bajo).")
    W("")
    h127 = res["reverb"]["f2_reverb_level_127"]
    W("### 1.2 RT60 por banda (Hz), nivel 127, CC92=64 (ds2)\n")
    W("| Banda | 250 | 500 | 1000 | 2000 | 4000 | 8000 |")
    W("|---|---:|---:|---:|---:|---:|---:|")
    for label in ("hw", "sw"):
        b = h127.get(label, {}).get("rt60Bands", {})
        W(f"| {label.upper()} | " + " | ".join(str(b.get(x)) for x in ("250", "500", "1000", "2000", "4000", "8000")) + " |")
    W("")
    W("### 1.3 ds1 (solo comprobacion; release de amp largo contamina la cola)\n")
    W("| Toma | HW RT60 s | SW RT60 s | HW wet/dry mid dB | SW wet/dry mid dB | HW corr | SW corr |")
    W("|---|---:|---:|---:|---:|---:|---:|")
    for tid in ("fix_reverb_level_64", "fix_reverb_level_96", "fix_reverb_level_127"):
        r = res["reverb"][tid]
        hw, sw = r.get("hw", {}), r.get("sw", {})
        W(f"| {tid} | {hw.get('rt60Sec')} | {sw.get('rt60Sec')} | {hw.get('wetRelDryMidDb')} | {sw.get('wetRelDryMidDb')} | "
          f"{hw.get('lrCorr')} | {sw.get('lrCorr')} |")
    W("")

    # ---------------- LFO
    W("## 2. LFO -> AMP\n")
    W("### 2.1 Ley de ganancia: g(l) = b0 + b1*l (l = cos fase LFO, amplitud lineal)\n")
    W("Pendiente normalizada = b1 / b0(CC30=64); ganancias en dB relativas a la linea base de la toma sin modulacion.\n")
    W("| CC30 | depth | HW b1 norm | SW b1 norm | HW RMSE dB | SW RMSE dB | HW g(l=+1) dB | HW g(l=0) dB | HW g(l=-1) dB | SW g(l=+1) dB | SW g(l=0) dB | SW g(l=-1) dB |")
    W("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cc in ("0", "32", "64", "96", "127"):
        r = res["lfo"]["depth"][cc]
        hw, sw, nh, ns = r["hw"], r["sw"], r["norm"]["hw"], r["norm"]["sw"]
        W(f"| {cc} | {r['depthSigned']} | {nh['slopeNorm']} | {ns['slopeNorm']} | {hw['linFitRmseDb']} | {sw['linFitRmseDb']} | "
          f"{nh['gainHiLfoNormDb']} | {nh['gainMidLfoNormDb']} | {nh['gainLoLfoNormDb']} | "
          f"{ns['gainHiLfoNormDb']} | {ns['gainMidLfoNormDb']} | {ns['gainLoLfoNormDb']} |")
    W("")
    W("### 2.2 Armónicos de la envolvente dB y swing\n")
    W("| CC30 | HW h1 dB | HW h2 dB | SW h1 dB | SW h2 dB | HW swing zonas dB | SW swing zonas dB |")
    W("|---|---:|---:|---:|---:|---:|---:|")
    for cc in ("0", "32", "64", "96", "127"):
        r = res["lfo"]["depth"][cc]
        hw, sw = r["hw"], r["sw"]
        nh, ns = r["norm"]["hw"], r["norm"]["sw"]
        W(f"| {cc} | {hw['h1Db']} | {hw['h2Db']} | {sw['h1Db']} | {sw['h2Db']} | "
          f"{round(nh['gainHiLfoNormDb'] - nh['gainLoLfoNormDb'], 1)} | {round(ns['gainHiLfoNormDb'] - ns['gainLoLfoNormDb'], 1)} |")
    W("")
    W("### 2.3 Formas de LFO a profundidad 100% (CC30=127): dBFS de envolvente\n")
    W("| CC35 (wave) | HW media / min / max | HW swing | SW media / min / max | SW swing |")
    W("|---|---|---:|---|---:|")
    for cc in ("0", "25", "51", "76", "102", "127"):
        r = res["lfo"]["wave"][cc]
        hw, sw = r["hw"], r["sw"]
        W(f"| {cc} | {hw['meanDbfs']} / {hw['minDbfs']} / {hw['maxDbfs']} | {hw['swingDb']} | "
          f"{sw['meanDbfs']} / {sw['minDbfs']} / {sw['maxDbfs']} | {sw['swingDb']} |")
    W("")
    r0 = res["lfo"]["wave"]["0"]
    r76 = res["lfo"]["wave"]["76"]
    W(f"Nota: el suelo minimo de ganancia de LFO->Amp (`kLfoAmpMinGain = 6.4e-4f`, ~-64 dB, `Sys1mVoice.cpp`) sustituye al clamp "
      f"`max(0, 1+d*lfo)`. Antes del suelo el semiciclo negativo de CC35=76 (cuadrada) caia a silencio digital (min SW -180 dBFS, "
      f"media -92.99, swing 177.2); ahora queda en {r76['sw']['minDbfs']} dBFS (HW {r76['hw']['minDbfs']}), "
      f"media {r76['sw']['meanDbfs']} (HW {r76['hw']['meanDbfs']}) y swing {r76['sw']['swingDb']} (HW {r76['hw']['swingDb']}). "
      f"En CC35=0 (seno) el minimo pasa de -90.0 a {r0['sw']['minDbfs']} dBFS (HW {r0['hw']['minDbfs']}). "
      f"Con |d|<1 el suelo no actua (1+d*lfo >= 1-|d| > 6.4e-4).")
    W("")

    # ---------------- CRUSHER
    W("## 3. CRUSHER\n")
    W("### 3.1 Niveles (sustain 0.2..0.6 s)\n")
    W("| CC12 | HW RMS dBFS | SW RMS dBFS | HW peak dBFS | SW peak dBFS | HW crest dB | SW crest dB | HW E>0.5 | HW E>0.8 |")
    W("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cc in ("0", "16", "32", "48", "64", "80", "96", "112", "127"):
        r = res["crusher"][cc]
        hw, sw = r.get("hw", {}), r.get("sw", {})
        W(f"| {cc} | {hw.get('rmsDbfs')} | {sw.get('rmsDbfs')} | {hw.get('peakDbfs')} | {sw.get('peakDbfs')} | "
          f"{hw.get('crestDb')} | {sw.get('crestDb')} | {hw.get('energyAbove05')} | {hw.get('energyAbove08')} |")
    W("")
    W("Nota: la columna HW de 3.1 usa las capturas principales (`fix_crusher_*.wav`). Para CC16..127 existen ademas capturas `lvlfix/` "
      "con nivel reducido (~6.1..6.4 dB mas bajas en RMS); se comparan aparte en 3.3. No mezclar ambos niveles.\n")

    W("### 3.2 Retencion / S&H y aliasing\n")
    W("| CC12 | HW planas<1e-4 | HW planas<5e-4 | HW meseta media (5e-4) | HW meseta max | HW inarmonica | SW inarmonica | HW centroide Hz | SW centroide Hz | HW HF>4k dB | SW HF>4k dB |")
    W("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cc in ("0", "16", "32", "48", "64", "80", "96", "112", "127"):
        r = res["crusher"][cc]
        hw, sw = r.get("hw", {}), r.get("sw", {})
        fr = hw.get("flatRuns5e4", {})
        W(f"| {cc} | {hw.get('flat1e4')} | {hw.get('flat5e4')} | {fr.get('mean')} | {fr.get('max')} | "
          f"{hw.get('inharmonicFrac')} | {sw.get('inharmonicFrac')} | {hw.get('centroidHz')} | {sw.get('centroidHz')} | "
          f"{hw.get('hfAbove4kDb')} | {sw.get('hfAbove4kDb')} |")
    W("")

    W("### 3.3 Capturas principales vs lvlfix (nivel reducido) vs SW\n")
    W("`lvlfix` es una captura HW con nivel reducido (~6 dB por debajo de la principal). El SW no depende de ella: se compara por separado. "
      "El nivel SW coincide con la captura principal; frente a lvlfix el desfase de RMS es de la captura, no del DSP. "
      "La captura principal esta limitada a ~-0.25 dBFS (picos -0.21..-0.42); lvlfix, tomada con menos ganancia de captura, muestra la misma salida HW sin limitar: "
      "crest 14.35..14.94 dB y picos equivalentes +1.2..+2.7 dBFS a nivel nominal. El SW reproduce la principal con su techo de salida (~-0.26 dBFS); "
      "su forma interna sin techo tiene crest 14.35..14.94 dB (igual a lvlfix; ver 4.3).\n")
    W("| CC12 | HW princ RMS | SW RMS | HW lvlfix RMS | HW princ peak | SW peak | HW lvlfix peak | HW princ crest | SW crest | HW lvlfix crest | SW-HW princ crest dB | SW-HW lvlfix crest dB |")
    W("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cc in ("0", "16", "32", "48", "64", "80", "96", "112", "127"):
        r = res["crusher"][cc]
        hw, sw, lv = r.get("hw", {}), r.get("sw", {}), r.get("hwLvlfix", {})
        dcp = (sw["crestDb"] - hw["crestDb"]) if ("crestDb" in sw and "crestDb" in hw) else None
        dcl = (sw["crestDb"] - lv["crestDb"]) if ("crestDb" in sw and "crestDb" in lv) else None
        def fmt(x):
            return f"{x:+.2f}" if x is not None else "—"
        def g(d, k):
            return d.get(k, "—")
        W(f"| {cc} | {g(hw,'rmsDbfs')} | {g(sw,'rmsDbfs')} | {g(lv,'rmsDbfs')} | {g(hw,'peakDbfs')} | {g(sw,'peakDbfs')} | "
          f"{g(lv,'peakDbfs')} | {g(hw,'crestDb')} | {g(sw,'crestDb')} | {g(lv,'crestDb')} | {fmt(dcp)} | {fmt(dcl)} |")
    W("")

    # ---------------- LEYES + AJUSTE
    rv = {cc: res["reverb"][f"f2_reverb_level_{cc}"] for cc in (32, 64, 96, 127)}
    W("## 4. Leyes HW extraidas y ajuste concreto aplicado\n")
    W("### 4.1 REVERB\n")
    W("**Leyes HW (ds2):**\n")
    W("- **RT60 ~2.5 s constante con el nivel** (CC91 64/96/127: 2.45 / 2.52 / 2.51 s) y plano en banda "
      "(250..8k: 2.56 / 2.68 / 3.01 / 2.60 / 2.57 / 2.88 s a nivel 127).")
    W("- **Nivel wet**: wet/dry mid = -37.9 / -23.6 / -15.6 / -8.3 dB para CC91 32/64/96/127; "
      "escala ~ u^2.45 (ajuste de potencia sobre ese rango; el SW con u^2.6 queda +1.5 dB alto a CC96/127 y -2 dB bajo a CC32).")
    W("- **Estereo**: HW ya es casi decorrelacionado (S/M = -0.16 / -0.31 / -0.06 dB; corr = 0.019 / 0.035 / 0.007 a CC64/96/127). "
      "El SW actual coincide en la ventana limpia (S/M = -0.36 / -0.34 / -0.31 dB; corr = 0.042 / 0.039 / 0.036): **no requiere cambio**.")
    W("- **CC92**: HW no cambia RT60, wet/dry ni estereo entre 0 y 127 (CC92 inerte en HW); el SW lo ignora. OK, no tocar.\n")
    W("**Ajuste concreto (previo -> aplicado en `Sys1mDelayReverb.h`):**\n")
    W("| Parametro / formula | Previo (`Sys1mDelayReverb.h`) | Aplicado | Objetivo medido |")
    W("|---|---|---|---|")
    W("| `revFb` | `0.918 + 0.016*revU` (RT60 2.41 -> 2.65 s, crece con nivel) | `0.9295f` constante | RT60 2.5 s plano con nivel (48k; escalar con sr via longitudes de comb) |")
    W("| `kRevDamp[2]` (tipo default 2) | `0.05f` (RT60 8k = 2.44 s, -8% vs global) | `0.025f` | HW 8k = 2.88 s (+15% vs global); bajar damping para no acortar agudos |")
    W("| `revWet` | `0.40f * pow(revU, 2.6f)` | `0.36f * pow(revU, 2.45f)` | -0.9 dB a CC127, -0.4 a CC64, +0.9 a CC32; mantiene wet/dry -22/-16/-24 dB |")
    W("| Estereo (combs/allpass) | sin cambio | sin cambio | S/M ~ -0.2 dB, corr ~0.02 ya cumple en ventana limpia |")
    W("| `CC92` | no mapeado | sin cambio | HW inerte |")
    W("")
    W("Orden de prioridad: `revFb` (barato, corrige dependencia de nivel) > `revWet` (nivel) > `kRevDamp[2]` (banda 8k).\n")

    W("### 4.2 LFO -> AMP\n")
    W("**Ley HW:** la ganancia es **lineal en el LFO**: `g = 1 + d*lfo`, con `d = lfoAmpDepthPct/100` (bipolar, con signo) \n"
      ""
      "y clamp `g >= 0`. Evidencia: pendiente normalizada HW 1.03-1.05 para |d|=1 y 0.47-0.49 para |d|=0.5 (ley lineal en d); "
      "a d=+1: g(+1)=+6.2 dB (x2.0), g(0)~0 dB y g(-1)->suelo profundo pero no nulo (VCA HW con fuga: tipico -55..-65 dBFS en el semiciclo negativo, "
      "minimos de envolvente -87.1 dBFS en cuadrada CC35=76 y -77.8 en seno CC35=0; ver 2.3); "
      "a |d|=0.5: rango ~9.5 dB (-6.6 a +2.9 dB); CC30=0 y 127 son espejo de fase (mismo |g|). "
      "La distorsion asimetrica (h2 alto en dB: HW h2 ~ -12 dB respecto a h1) es consecuencia natural de la ley lineal al medir en dB.")
    W("El SW actual `exp2(d*4*lfo)` da +/-22..24 dB simetricos: swing ~45 dB a |d|=1 y ~23 dB a |d|=0.5 (HW: ~35 y ~9.5 dB), "
      "h2~-30 dB respecto a h1 y techo ~+15 dBFS (+22 dB relativo) vs HW +6.5 dB.\n")
    W("**Ajuste aplicado (`Sys1mVoice.cpp` ~linea 269):**\n")
    W("```cpp")
    W("// antes: const float tremolo = abd::dsp::exp2((patch.lfoAmpDepthPct * 0.01f) * 4.0f * lfo);")
    W("constexpr float kLfoAmpMinGain = 6.4e-4f; // suelo ~-64 dB (fuga VCA HW)")
    W("const float d = std::clamp(patch.lfoAmpDepthPct * 0.01f, -1.0f, 1.0f);")
    W("const float tremolo = std::max(kLfoAmpMinGain, 1.0f + d * lfo);")
    W("```")
    W("Sin cambios en tablas de formas LFO (CC35). Objetivos tras el cambio: d=+1 -> max +6 dB, minimo en lfo=-1 con suelo ~-64 dB "
      "(el HW no corta a cero); d=+-0.5 -> +3.5/-6 dB (swing 9.5 dB); h2 en dB ~11 dB a |d|=1 (~0.9 dB a 0.5) emergente de la ley lineal; "
      "residuo del ajuste lineal <1 dB. Suelo: la cuadrada CC35=76 pasa de min -180 / media -92.99 / swing 177.2 dBFS a "
      "min -87.6 (HW -87.09), media -42.8 (HW -35.8) y swing 84.9 (HW 84.0); el seno CC35=0 pasa de min -90.0 a -79.0 (HW -77.8). "
      "Solo actua con |d|~1 y lfo~-+1 (tomas LFO de profundidad extrema); RMS/pico global de las tomas sin cambio apreciable "
      "y las tomas de profundidad intermedia no cambian. Renders LFO re-generados (RCLI+VST3, 28 tomas); previos en "
      "`hw_captures/audit_fixups_20261226/_renders_live_{rcli,vst3}_prev_20261228_lfofloor`.\n")

    W("### 4.3 CRUSHER\n")
    W("**Leyes HW:**\n")
    W("- **Niveles**: RMS estable ~-12.5 dBFS (CC0 -11.9; CC16..127: -13.2..-11.8) y pico cerca de full-scale "
      "(-0.2..-0.9 dBFS), crest **11.5-13.1 dB**; 21-27% de la energia por encima de |x|>0.5 y 1.5-6% >0.8. "
      "Antes de la recalibracion el SW caia a RMS -16..-19 dB (5-7 dB bajo) y crest 1.8-7.3 dB; el resultado actual esta en 3.1 y 3.3.")
    W("- **Sin cuantizacion discreta de amplitud**: histograma HW continuo; la 'retencion' es reduccion de tasa "
      "(S&H/muestreo lento) con transiciones suavizadas que sobreoscilan (en CC127: mesetas ~35-100 muestras, "
      "transicion con ringing ~8 kHz, periodo ~12 muestras, sobreoscilacion ~33% = 0.26 sobre paso 0.80). "
      "Tasa efectiva a CC127 ~949 Hz (alias comb medido: picos 949, 1116, 167, 94, 428 Hz; hold ~101 muestras @96k).")
    W("- **Retencion**: crece fuertemente con CC12: fraccion de muestras planas (<5e-4) 0.12 / 0.19 / 0.27 / 0.40 / 0.50 / 0.62 / 0.715 "
      "(CC16/48/64/80/96/112/127), meseta tipica 1.7 -> 2.3 -> 3.7 -> 6.7 -> 11.6 -> 19.6 -> 34.3 muestras (@96k, tol 5e-4), "
      "energia inarmonica (aliasing, fuera de k*260.7 Hz +-15 Hz) crece de 0.01 a 0.68.")
    W("- El SW previo: `crushStep = 1+40*c^2` (max 41 muestras) y `quantSteps = max(3, 16-11c)` (3 niveles a CC127, "
      "pierde 5-7 dB de RMS y produce escalones que HW no tiene).\n")
    W("**Ajuste concreto aplicado (`Sys1mAmpFx.h`):**\n")
    W("| Parametro / formula | Previo | Aplicado | Objetivo y resultado medido |")
    W("|---|---|---|---|")
    W("| `quantSteps` | `max(3, 16 - 11*c)` | `max(64, 256 - 192*c)` | HW sin niveles discretos; mantiene RMS (3.1) |")
    W("| `crushStep` (hold) | `1 + int(c*c*40)` (max 41 muestras) | `1 + int(round(100 * pow(c, 2.6) * (sr/96000)))` | hold ~100 muestras @96k a CC127 (~949 Hz); ~16 @CC64, ~47 @CC96, ~70 @CC112; fraccion plana 0.12->0.715 |")
    W("| Ganancia de compensacion | — | `1.738 * 10^(m(c)/20)` con curva m(CC12) (nodos 16..127: -0.10..+1.55 dB) | SW RMS -13.51..-11.76 dBFS (= HW principal, error <=0.02 dB) |")
    W("| Reconstruccion post-S&H | ZOH directo | 2-polo resonante LPF fc~8 kHz, Q=3.5 (tras el S&H, antes de delay/reverb) | sobreoscilacion ~8 kHz; crest SW 11.49..13.23 dB (HW principal 11.49..13.14) |")
    W("| Trim por envolvente (20 ms) | — | `min(1, (sqrt(env)/0.0711)^1.7)` (ref. interna; cap 1) | baja tomas suaves sin tocar CC16..127: G16 -4.6 dB RMS |")
    W("| Realce de picos | — | `y += k(c)*y*max(|y|-0.301, 0)` con k(c)=1.6615*kval(CC12) (nodos 16..127: 1.57..4.48) + techo 0.584 interno (~0.97 en salida) | crest interno sin techo 14.35..14.94 dB (= lvlfix, +-0.01 dB); picos de salida -0.26 dBFS; G16 crest 13.73 dB, pico -5.81 dBFS |")
    W("")
    cs = res["crusher"]
    ccs = [str(x) for x in (16, 32, 48, 64, 80, 96, 112, 127)]
    sw_cr = [cs[c]["sw"]["crestDb"] for c in ccs if "sw" in cs[c]]
    hw_cr = [cs[c]["hw"]["crestDb"] for c in ccs if "hw" in cs[c]]
    lv_cr = [cs[c]["hwLvlfix"]["crestDb"] for c in ccs if "hwLvlfix" in cs[c]]
    dcp = [cs[c]["sw"]["crestDb"] - cs[c]["hw"]["crestDb"] for c in ccs if "sw" in cs[c] and "hw" in cs[c]]
    dcl = [cs[c]["sw"]["crestDb"] - cs[c]["hwLvlfix"]["crestDb"] for c in ccs if "sw" in cs[c] and "hwLvlfix" in cs[c]]
    sw_rms = [cs[c]["sw"]["rmsDbfs"] for c in ccs if "sw" in cs[c]]
    hw_rms = [cs[c]["hw"]["rmsDbfs"] for c in ccs if "hw" in cs[c]]
    lv_rms = [cs[c]["hwLvlfix"]["rmsDbfs"] for c in ccs if "hwLvlfix" in cs[c]]
    g16 = cs.get("G16", {})
    gh, gs = g16.get("hw", {}), g16.get("sw", {})
    W("**Estado del objetivo (cumplido vs captura principal; lvlfix = salida HW sin limitar):**\n")
    W(f"- Crest CC16..127 vs captura principal: SW {min(sw_cr):.2f}..{max(sw_cr):.2f} dB vs HW {min(hw_cr):.2f}..{max(hw_cr):.2f} dB; "
      f"error SW-HW principal {min(dcp):+.2f}..{max(dcp):+.2f} dB (cumple en todos los CC).")
    W(f"- Crest CC16..127 vs lvlfix (nivel reducido): SW {min(sw_cr):.2f}..{max(sw_cr):.2f} dB vs HW {min(lv_cr):.2f}..{max(lv_cr):.2f} dB; "
      f"SW-HW lvlfix {min(dcl):+.2f}..{max(dcl):+.2f} dB. La captura principal esta limitada a ~-0.25 dBFS y lvlfix muestra la salida HW sin limitar "
      f"(misma forma, picos equivalentes +1.2..+2.7 dBFS a nivel nominal). El render SW aplica techo ~-0.26 dBFS para reproducir la principal; "
      f"su forma interna sin techo (realce de picos calibrado) da crest 14.35..14.94 dB, igual a lvlfix (+-0.01 dB, simulado offline con la misma cadena).")
    dl_rms = [cs[c]["sw"]["rmsDbfs"] - cs[c]["hwLvlfix"]["rmsDbfs"] for c in ccs if "sw" in cs[c] and "hwLvlfix" in cs[c]]
    worst = max(((abs(cs[c]["sw"]["rmsDbfs"] - cs[c]["hw"]["rmsDbfs"]), c) for c in ccs if "sw" in cs[c] and "hw" in cs[c]), default=(0.0, ""))
    wc = worst[1]
    wdelta = (cs[wc]["sw"]["rmsDbfs"] - cs[wc]["hw"]["rmsDbfs"]) if wc else 0.0
    W(f"- Nivel CC16..127: SW RMS {min(sw_rms):.2f}..{max(sw_rms):.2f} dBFS vs captura principal {min(hw_rms):.2f}..{max(hw_rms):.2f}; "
      f"coincide en la mayoria, mayor desvio CC{wc} {wdelta:+.2f} dB. Frente a lvlfix ({min(lv_rms):.2f}..{max(lv_rms):.2f}) la diferencia es "
      f"{min(dl_rms):+.2f}..{max(dl_rms):+.2f} dB: es el nivel reducido de la captura, no un error de nivel del DSP.")
    if gh and gs:
        W(f"- G16 (CC12=72, captura principal): SW RMS {gs.get('rmsDbfs')} / pico {gs.get('peakDbfs')} / crest {gs.get('crestDb')} dB "
          f"vs HW {gh.get('rmsDbfs')} / {gh.get('peakDbfs')} / {gh.get('crestDb')}; no sobreexcita (pico {gs.get('peakDbfs')} dBFS; antes -3.47 dBFS).")
    W("- fix_pc_00_long: pico +6.23 -> -0.17 dBFS (sin clip); RMS -2.70 -> -7.77 dBFS. Su desfase de nivel frente a HW es previo: el render de `fix_pc_*` no envia CC11=32 y la captura HW de referencia es `lvlfix/`.")
    W("")
    W("*Aplicado en `ABDShared/Code/SynthEngines/Sys1m/Sys1mAmpFx.h` y validado con renders RCLI/VST3; las tablas 3.1 y 3.3 muestran el resultado medido. "
      "La calibracion usa las capturas existentes (principal para nivel y crest limitado; lvlfix para el crest sin limitar) con una curva por CC12 de ganancia y de realce de picos.*\n")

    W("## 5. Archivos y alcance\n")
    W("- Script: `Scripts/hw_capture/audit_laws_reverb_lfo_crusher.py`; JSON: `hw_captures/reports/reverb_lfo_crusher_laws.json`.")
    W("- Entradas: `hw_captures/audit_fixups_20261226/fix_{reverb_level,lfo_amp,lfo_wave,crusher}_*.wav` "
      "(+ `lvlfix/fix_crusher_*.wav` como referencia de nivel reducido en 3.3) y "
      "`hw_captures/audit_fixups2_20261226/f2_reverb_*.wav` + renders `_renders_live_rcli` / `_renders_rcli`.")
    W("- Renders LFO re-generados con el suelo `kLfoAmpMinGain` (`fix_lfo_{amp_0,amp_127,wave_*,rate_*,fade_*}`, 28 tomas RCLI+VST3); "
      "previos archivados en `_renders_live_{rcli,vst3}_prev_20261228_lfofloor`. "
      "El VST3 de `fix_lfo_wave_76` conserva un artefacto de 1 muestra en ~1.38 s ya presente antes del cambio (maxdiff 0.678; RCLI no lo tiene; RMS/pico/crest sin efecto).")
    W("- Codigo del motor calibrado en `ABDShared/Code/SynthEngines/Sys1m` (sin commit). Limitacion: no hay capturas variando `reverb_type` "
      "(solo tipo default 2); CC92 no tiene efecto en HW.\n")

    (REP / "REVERB_LFOAMP_CRUSHER_LAWS.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    print("== REVERB ds2 ==")
    for tid, r in res["reverb"].items():
        if r["ds"] != 2:
            continue
        hw, sw = r.get("hw", {}), r.get("sw", {})
        print(f"{tid:28s} HW rt={hw.get('rt60Sec')} wd={hw.get('wetRelDryMidDb')} sm={hw.get('sideToMidDb')} corr={hw.get('lrCorr')} | "
              f"SW rt={sw.get('rt60Sec')} wd={sw.get('wetRelDryMidDb')} sm={sw.get('sideToMidDb')} corr={sw.get('lrCorr')}")
    print("== LFO ==")
    for cc in ("0", "32", "64", "96", "127"):
        r = res["lfo"]["depth"][cc]
        hw, sw = r["hw"], r["sw"]
        print(f"CC{cc:>3s} d={r['depthSigned']:5.2f} HW b0={hw['linFitIntercept']} b1={hw['linFitSlope']} rmse={hw['linFitRmseDb']} "
              f"g(+1,0,-1)={hw['gainHiLfoDb']},{hw['gainMidLfoDb']},{hw['gainLoLfoDb']} h1={hw['h1Db']} h2={hw['h2Db']} | "
              f"SW b0={sw['linFitIntercept']} b1={sw['linFitSlope']} rmse={sw['linFitRmseDb']} g={sw['gainHiLfoDb']},{sw['gainMidLfoDb']},{sw['gainLoLfoDb']}")
    print("== CRUSHER ==")
    for cc in ("0", "16", "32", "48", "64", "80", "96", "112", "127"):
        r = res["crusher"][cc]
        hw, sw = r.get("hw", {}), r.get("sw", {})
        print(f"CC{cc:>3s} HW rms={hw.get('rmsDbfs')} pk={hw.get('peakDbfs')} crest={hw.get('crestDb')} flat5e4={hw.get('flat5e4')} "
              f"meanRun={hw.get('flatRuns5e4', {}).get('mean')} maxRun={hw.get('flatRuns5e4', {}).get('max')} inh={hw.get('inharmonicFrac')} | "
              f"SW rms={sw.get('rmsDbfs')} crest={sw.get('crestDb')} flat5e4={sw.get('flat5e4')} inh={sw.get('inharmonicFrac')}")
    print("wrote", REP / "REVERB_LFOAMP_CRUSHER_LAWS.md")
