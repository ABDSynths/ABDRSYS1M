#!/usr/bin/env python3
"""Print HW / RCLI / VST comparison from audit_fixups2_swhw.json."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

A = Path(__file__).resolve().parents[2] / "hw_captures" / "audit_fixups2_20261226"
res = json.loads((A / "audit_fixups2_swhw.json").read_text(encoding="utf-8"))


def table(title, keys, scale=1.0, nd=2):
    print(f"\n== {title} ==")
    for k in res["hw"][keys[0]][keys[1]]:
        row = []
        for src in ("hw", "rcli", "vst"):
            d = res[src][keys[0]][keys[1]][k]
            for p in keys[2:]:
                d = d.get(p, {}) if isinstance(d, dict) else {}
            try:
                row.append(f"{float(d)*scale:.{nd}f}")
            except Exception:
                row.append("—")
        cc = res["hw"][keys[0]][keys[1]][k].get("cc", k)
        print(f"CC{cc:>4}  HW {row[0]:>9}  RCLI {row[1]:>9}  VST {row[2]:>9}")


def med(title, sec, sub, field1, field2=None, scale=1.0, nd=2):
    row = {}
    for src in ("hw", "rcli", "vst"):
        xs = []
        for k, d in res[src][sec][sub].items():
            v = d.get(field1, {}) if isinstance(d, dict) else {}
            if isinstance(v, dict) and field2:
                v = v.get(field2)
            try:
                xs.append(float(v) * scale)
            except Exception:
                pass
        row[src] = float(np.median(xs)) if xs else float("nan")
    print(f"{title:36s} n={len(res['hw'][sec][sub]):3d}  HW {row['hw']:.{nd}f}  RCLI {row['rcli']:.{nd}f}  VST {row['vst']:.{nd}f}")
    return row


table("AMP attack t90 (s)", ("amp_env", "attack", "t90Ms"), 0.001, 3)
table("AMP decay tau (s)", ("amp_env", "decay", "decayTauMs"), 0.001, 3)
table("AMP release rel20 (s)", ("amp_env", "release", "rel20Ms"), 0.001, 4)
table("FENV attack rise90 (ms)", ("fenv", "attack", "rise90Ms"), 1, 0)
table("FENV decay fall90 (ms)", ("fenv", "decay", "fall90Ms"), 1, 0)
table("FENV depth oct", ("fenv", "depth", "excursionOct"), 1, 2)

print("\n== DELAY ==")
for k in sorted(res["hw"]["delay"]["time"], key=int):
    vals = []
    for src in ("hw", "rcli", "vst"):
        d = res[src]["delay"]["time"].get(k, {})
        sp = d.get("spacingMs", 0)
        vals.append(f"{sp:6.1f}")
    print(f"CC{int(k):3d} spacing ms  HW {vals[0]}  RCLI {vals[1]}  VST {vals[2]}")
med("DELAY tail RMS (dBFS)", "delay", "level", "tailRmsDbfs")
med("DELAY tail L-R maxdiff", "delay", "level", "maxAbsLRDiff", nd=4)
med("REVERB tail RMS (dBFS)", "reverb", "level", "tailRmsDbfs")
med("REVERB RT60 (s)", "reverb", "level", "rt60Sec")
med("REVERB sideToMid (dB)", "reverb", "level", "sideToMidDb")
med("REVERB L/R corr", "reverb", "level", "lrCorr", nd=3)
med("REVERB CC92 RT60 (s)", "reverb", "time_cc92", "rt60Sec")

print("\n== XMOD centroid Hz ==")
for k in sorted(res["hw"]["osc"]["xmod"]):
    h = res["hw"]["osc"]["xmod"][k]; r = res["rcli"]["osc"]["xmod"].get(k, {}); v = res["vst"]["osc"]["xmod"].get(k, {})
    print(f"{k:26s} HW {h.get('centroidHz',0):7.1f} R {r.get('centroidHz',0):7.1f} V {v.get('centroidHz',0):7.1f} | rms HW {h.get('rmsDbfs',0):6.1f} R {r.get('rmsDbfs',0):6.1f}")

print("\n== EXT waves ==")
for k in sorted(res["hw"]["osc"]["ext"]):
    h = res["hw"]["osc"]["ext"][k]; r = res["rcli"]["osc"]["ext"].get(k, {}); v = res["vst"]["osc"]["ext"].get(k, {})
    print(f"{k:26s} HW rms {h.get('rmsDbfs',0):6.1f} cen {h.get('centroidHz',0):6.0f} | R {r.get('rmsDbfs',0):6.1f} {r.get('centroidHz',0):6.0f} | V {v.get('rmsDbfs',0):6.1f} {v.get('centroidHz',0):6.0f}")

print("\n== PORTA glideTauMs ==")
for k in sorted(res["hw"]["porta"]):
    print(f"{k:34s}", " ".join(f"{src}={res[src]['porta'].get(k, {}).get('glideTauMs', '—')}" for src in ("hw", "rcli", "vst")))

print("\n== PENV ==")
for k in sorted(res["hw"]["penv"], key=int):
    h = res["hw"]["penv"][k]; r = res["rcli"]["penv"].get(k, {}); v = res["vst"]["penv"].get(k, {})
    print(f"CC{int(k):3d} extSt HW {h.get('excursionSt',0):6.2f} R {r.get('excursionSt',0):6.2f} V {v.get('excursionSt',0):6.2f} | settleMs HW {h.get('settleMs',0):6.0f} R {r.get('settleMs',0):6.0f} V {v.get('settleMs',0):6.0f}")

print("\n== SELFOSC ==")
for k in sorted(res["hw"]["selfosc"], key=int):
    h = res["hw"]["selfosc"][k]; r = res["rcli"]["selfosc"].get(k, {}); v = res["vst"]["selfosc"].get(k, {})
    print(f"CC{int(k):3d} f0 HW {h.get('f0Hz',0):7.2f} R {r.get('f0Hz',0):7.2f} V {v.get('f0Hz',0):7.2f} | rms HW {h.get('rmsDbfs',0):6.1f} R {r.get('rmsDbfs',0):6.1f} V {v.get('rmsDbfs',0):6.1f}")
