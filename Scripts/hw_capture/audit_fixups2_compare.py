#!/usr/bin/env python3
"""Compare HW vs live RenderCli vs live VST3 on audit_fixups2_20261226 using the exact HW metric functions."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import soundfile as sf

import audit_fixups2_analysis as A

AUD = A.A
HW_LOAD = A.load


def make_loader(sub: str | None):
    def loader(tid):
        if sub is None:
            return HW_LOAD(tid)
        p = AUD / sub / f"{tid}.wav"
        a, sr = sf.read(str(p), always_2d=True, dtype="float64")
        if a.shape[1] == 1:
            a = np.repeat(a, 2, axis=1)
        return a, int(sr)
    return loader


def run_all(loader):
    A.load = loader
    res = {}
    for name, key in (("amp_env_metrics", "amp_env"), ("fenv_metrics", "fenv"),
                      ("delay_metrics", "delay"), ("reverb_metrics", "reverb"),
                      ("osc_metrics", "osc"), ("porta_metrics", "porta"),
                      ("penv_metrics", "penv"), ("selfosc_metrics", "selfosc")):
        res[key] = getattr(A, name)()
    return res


def dig(d, path):
    cur = d
    for p in path:
        cur = cur.get(p, {}) if isinstance(cur, dict) else {}
    return cur


def table(title, section, path, scale=1.0, nd=2, filt=None, sub=None):
    print(f"\n== {title} ==")
    print("item".ljust(28), "HW".rjust(10), "RCLI".rjust(10), "VST".rjust(10))
    hw = res["hw"][section][sub] if sub else res["hw"][section]
    for k, hd in hw.items():
        if filt and not filt(k):
            continue
        label = hd.get("cc", k) if isinstance(hd, dict) else k
        row = []
        for src in ("hw", "rcli", "vst"):
            base = res[src][section][sub] if sub else res[src][section]
            v = dig(base, [k] + path)
            try:
                row.append(f"{float(v) * scale:.{nd}f}")
            except Exception:
                row.append("—")
        print(str(label).ljust(28), *[x.rjust(10) for x in row])


def med_table(title, section, sub, path, field, scale=1.0, nd=2):
    vals = {}
    for src in ("hw", "rcli", "vst"):
        xs = []
        for k, d in res[src][section][sub].items():
            v = dig(d, [path, field]) if path else d.get(field)
            try:
                xs.append(float(v) * scale)
            except Exception:
                pass
        vals[src] = float(np.median(xs)) if xs else float("nan")
    print(f"{title:36s} n={len(res['hw'][section][sub]):3d}  HW {vals['hw']:.{nd}f}  RCLI {vals['rcli']:.{nd}f}  VST {vals['vst']:.{nd}f}")


if __name__ == "__main__":
    res = {"hw": run_all(HW_LOAD),
           "rcli": run_all(make_loader("_renders_rcli")),
           "vst": run_all(make_loader("_renders_vst3"))}
    out = AUD / "audit_fixups2_swhw.json"
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote", out)

    table("AMP attack t90 (s)", "amp_env", ["t90Ms"], 0.001, 3, sub="attack")
    table("AMP decay tau (s)", "amp_env", ["decayTauMs"], 0.001, 3, sub="decay")
    table("AMP release rel20 (s)", "amp_env", ["rel20Ms"], 0.001, 4, sub="release")
    table("FENV attack rise90 (ms)", "fenv", ["rise90Ms"], 1, 0, sub="attack")
    table("FENV decay fall90 (ms)", "fenv", ["fall90Ms"], 1, 0, sub="decay")
    table("FENV release fall90 (ms)", "fenv", ["relFall90Ms"], 1, 0, sub="release")
    table("FENV depth oct", "fenv", ["excursionOct"], 1, 2, sub="depth")
    print("\n== DELAY ==")
    for k in sorted(res["hw"]["delay"]["time"], key=int):
        h = res["hw"]["delay"]["time"][k]
        line = f"CC{int(k):3d}"
        for src in ("hw", "rcli", "vst"):
            d = res[src]["delay"]["time"].get(k, {})
            line += f"  {src} sp={d.get('spacingMs', 0):6.1f}ms"
        print(line)
    med_table("DELAY wet firstEchoRelDry (dB)", "delay", "level", [], "firstEchoRelDryDb", 1, 2)
    med_table("DELAY tail RMS (dBFS)", "delay", "level", [], "tailRmsDbfs", 1, 2)
    med_table("DELAY tailL-R maxdiff", "delay", "level", [], "maxAbsLRDiff", 1, 4)
    med_table("REVERB tail RMS (dBFS)", "reverb", "level", [], "tailRmsDbfs", 1, 2)
    med_table("REVERB RT60 (s)", "reverb", "level", [], "rt60Sec", 1, 2)
    med_table("REVERB sideToMid (dB)", "reverb", "level", [], "sideToMidDb", 1, 2)
    med_table("REVERB L/R corr", "reverb", "level", [], "lrCorr", 1, 3)
    med_table("REVERB CC92 RT60 (s)", "reverb", "time_cc92", [], "rt60Sec", 1, 2)
    print("\n== XMOD centroid Hz ==")
    for k in sorted(res["hw"]["osc"]["xmod"]):
        h = res["hw"]["osc"]["xmod"][k]
        r = res["rcli"]["osc"]["xmod"].get(k, {})
        v = res["vst"]["osc"]["xmod"].get(k, {})
        print(f"{k:26s} HW {h.get('centroidHz',0):7.1f}  R {r.get('centroidHz',0):7.1f}  V {v.get('centroidHz',0):7.1f}  rms HW {h.get('rmsDbfs',0):6.1f} R {r.get('rmsDbfs',0):6.1f}")
    print("\n== EXT waves ==")
    for k in sorted(res["hw"]["osc"]["ext"]):
        h = res["hw"]["osc"]["ext"][k]
        r = res["rcli"]["osc"]["ext"].get(k, {})
        v = res["vst"]["osc"]["ext"].get(k, {})
        print(f"{k:26s} HW rms {h.get('rmsDbfs',0):6.1f} cen {h.get('centroidHz',0):6.0f} | R {r.get('rmsDbfs',0):6.1f} {r.get('centroidHz',0):6.0f} | V {v.get('rmsDbfs',0):6.1f} {v.get('centroidHz',0):6.0f}")
    print("\n== PORTA glideTauMs ==")
    for k in sorted(res["hw"]["porta"]):
        row = [str(k)]
        for src in ("hw", "rcli", "vst"):
            row.append(str(res[src]["porta"].get(k, {}).get("glideTauMs", "—")))
        print("  ".join(x.ljust(12) for x in row))
    
    print("\n== PENV ==")
    for k in sorted(res["hw"]["penv"], key=int):
        h = res["hw"]["penv"][k]
        r = res["rcli"]["penv"].get(k, {})
        v = res["vst"]["penv"].get(k, {})
        print(f"CC{int(k):3d} ext st HW {h.get('excursionSt',0):6.2f} R {r.get('excursionSt',0):6.2f} V {v.get('excursionSt',0):6.2f} | settle ms HW {h.get('settleMs',0):6.0f} R {r.get('settleMs',0):6.0f} V {v.get('settleMs',0):6.0f}")
    print("\n== SELFOSC ==")
    for k in sorted(res["hw"]["selfosc"], key=int):
        h = res["hw"]["selfosc"][k]
        r = res["rcli"]["selfosc"].get(k, {})
        v = res["vst"]["selfosc"].get(k, {})
        print(f"CC{int(k):3d} f0 HW {h.get('f0Hz',0):7.2f} R {r.get('f0Hz',0):7.2f} V {v.get('f0Hz',0):7.2f} | rms HW {h.get('rmsDbfs',0):6.1f} R {r.get('rmsDbfs',0):6.1f} V {v.get('rmsDbfs',0):6.1f}")
