#!/usr/bin/env python3
"""Paso 0: triaje de residuales con capturas existentes (solo lectura, no toca el motor).

- Piso de ruido HW de referencia desde hw_captures/audit_fixups_20261226/_hw_reset_init.wav.
- Para cada familia residual: RMS por fase (attack/sustain/tail) HW/RCLI/VST,
  piso local HW (100 ms mas silencioso) y veredicto medible/no-medible (HW >= piso+6 dB).
- Chequeo de decaimiento en la cola (real vs piso) para presets/onboard.
- Cobertura de funciones en golden G01..G20 y onboard pc_00..63.
Escribe hw_captures/reports/residual_triage.json y RESIDUAL_TRIAGE.md.
No modifica el motor ni los renders.
"""
from __future__ import annotations

import json
import math
import re
from collections import OrderedDict
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
A1 = ROOT / "hw_captures" / "audit_fixups_20261226"
A2 = ROOT / "hw_captures" / "audit_fixups2_20261226"
REP = ROOT / "hw_captures" / "reports"
CORPUS = ROOT / "hw_captures" / "presets_corpus"
MARGIN_DB = 6.0
SOLID_DB = 12.0


def db(v: float) -> float:
    return 20.0 * math.log10(max(float(v), 1e-12))


def load(path: Path):
    a, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return a, int(sr)


# ---------- noise floor ----------
idle_p = A1 / "_hw_reset_init.wav"
if idle_p.exists():
    a, sr = load(idle_p)
    HW_IDLE_DB = db(float(np.sqrt(np.mean(a ** 2))))
else:
    HW_IDLE_DB = -114.0


def local_floor(a, sr) -> tuple[float, float]:
    """Piso local HW: RMS del bloque de 100 ms mas silencioso; nunca por debajo del piso idle."""
    m = 0.5 * (a[:, 0] + a[:, 1])
    fl = max(1, int(sr * 0.01))
    n = len(m) // fl
    if n < 10:
        return HW_IDLE_DB, -240.0
    e2 = np.mean(m[: n * fl].reshape(n, fl) ** 2, axis=1)
    sm = np.convolve(e2, np.ones(10) / 10.0, mode="valid")
    qmin = db(float(np.sqrt(np.min(sm))))
    return max(qmin, HW_IDLE_DB), qmin


def phase_rms(a, sr, t0, t1):
    i0 = max(0, min(len(a), int(round(t0 * sr))))
    i1 = max(i0 + 16, min(len(a), int(round(t1 * sr))))
    s = a[i0:i1]
    m = 0.5 * (s[:, 0] + s[:, 1])
    return db(float(np.sqrt(np.mean(m ** 2))))


def phase_windows(dur, note_off):
    return OrderedDict(
        attack=(0.0, min(max(0.05, 0.25 * note_off), dur)),
        sustain=(max(0.05, 0.55 * note_off), min(dur, max(0.06, 0.95 * note_off))),
        tail=(min(dur - 0.01, note_off + 0.15), min(dur, note_off + 2.0)),
    )


def phase_clip_frac(a, sr, t0, t1):
    i0 = max(0, min(len(a), int(round(t0 * sr))))
    i1 = max(i0 + 16, min(len(a), int(round(t1 * sr))))
    s = a[i0:i1]
    return float(np.mean(np.abs(s) > 0.999)) if len(s) else 0.0


def analyze_take(hw_p, r_p, v_p, dur, note_off, main_p=None, level_fixed=False):
    out = {}
    a_cap, sr = load(hw_p)
    a_main = None
    if level_fixed and main_p is not None and Path(main_p).exists() and Path(main_p).resolve() != Path(hw_p).resolve():
        a_main, _ = load(main_p)
    floor_cap, qmin_cap = local_floor(a_cap, sr)
    floor_main, qmin_main = local_floor(a_main, sr) if a_main is not None else (floor_cap, qmin_cap)
    wins = phase_windows(dur, note_off)
    a_r = load(r_p)[0] if r_p.exists() else None
    a_v = load(v_p)[0] if v_p.exists() else None
    tail_ref, tail_floor, tail_qmin = a_cap, floor_cap, qmin_cap
    for ph, (t0, t1) in wins.items():
        h_cap = phase_rms(a_cap, sr, t0, t1)
        h_main = phase_rms(a_main, sr, t0, t1) if a_main is not None else None
        main_clip = phase_clip_frac(a_main, sr, t0, t1) if a_main is not None else None
        if level_fixed and a_main is not None and main_clip == 0.0:
            # lvlfix = nivel reducido: se compara nivel contra la captura principal (sin clipping en la fase)
            ref, ref_name, comparable, floor, qmin = h_main, "main", True, floor_main, qmin_main
        elif level_fixed:
            ref, ref_name, comparable, floor, qmin = h_cap, "lvlfix-reduced", False, floor_cap, qmin_cap
        else:
            ref, ref_name, comparable, floor, qmin = h_cap, "hw", True, floor_cap, qmin_cap
        if ph == "tail":
            tail_ref, tail_floor, tail_qmin = (a_main, floor_main, qmin_main) if ref_name == "main" else (a_cap, floor_cap, qmin_cap)
        r = phase_rms(a_r, sr, t0, t1) if a_r is not None else None
        v = phase_rms(a_v, sr, t0, t1) if a_v is not None else None
        margin = ref - floor
        out[ph] = {
            "hw": round(ref, 2),
            "hwCapture": round(h_cap, 2),
            "hwMain": round(h_main, 2) if h_main is not None else None,
            "levelRef": ref_name,
            "levelFixed": bool(level_fixed),
            "levelComparable": bool(comparable),
            "rcli": round(r, 2) if r is not None else None,
            "vst": round(v, 2) if v is not None else None,
            "rcliMinusHw": round(r - ref, 2) if r is not None else None,
            "vstMinusHw": round(v - ref, 2) if v is not None else None,
            "marginDb": round(margin, 2),
            "measurable": bool(margin >= MARGIN_DB),
            "solid": bool(margin >= SOLID_DB),
        }
    # decay check in tail (real tail vs floor/noise)
    t0, t1 = wins["tail"]
    if t1 - t0 >= 0.4:
        n = 4
        edges = np.linspace(t0, t1, n + 1)
        seg = [phase_rms(tail_ref, sr, edges[i], edges[i + 1]) for i in range(n)]
        slope = (seg[-1] - seg[0]) / max(1e-6, (t1 - t0))
        out["tailTraj"] = [round(x, 1) for x in seg]
        out["tailSlopeDbPerSec"] = round(slope, 1)
    # presence of digital silence in HW (>=100 ms continuous below -200 dBFS frames)
    out["floorDbfs"] = round(tail_floor, 2)
    out["quietestDbfs"] = round(tail_qmin, 2)
    out["hwDurSec"] = round(len(a_cap) / sr, 3)
    return out


# ---------- datasets ----------
takes = {}
r1 = json.loads((A1 / "recipe_all_merged.json").read_text(encoding="utf-8"))["takes"]
m1 = json.loads((A1 / "manifest.json").read_text(encoding="utf-8"))
jobs1 = {j["id"]: j for j in (m1["jobs"] if isinstance(m1, dict) else m1)}
for t in r1:
    tid = t["id"]
    j = jobs1.get(tid, {})
    hw = Path(j.get("wav", ""))
    if not hw.is_absolute():
        hw = ROOT / hw
    if not hw.exists():
        hw = A1 / f"{tid}.wav"
    takes[tid] = {
        "ds": 1,
        "hw": hw,
        "hwMain": A1 / f"{tid}.wav",
        "levelFixed": bool(j.get("levelFixed")) or ("lvlfix" in str(hw).replace("\\", "/")),
        "rcli": A1 / "_renders_live_rcli" / f"{tid}.wav",
        "vst": A1 / "_renders_live_vst3" / f"{tid}.wav",
        "dur": float(t.get("durSec", j.get("durSec", 1.0))),
        "noteOff": float(t.get("noteOffSec", j.get("noteOffSec", 0.6))),
    }
m2 = json.loads((A2 / "manifest.json").read_text(encoding="utf-8"))
for j in (m2["jobs"] if isinstance(m2, dict) else m2):
    tid = j["id"]
    hw = Path(j["wav"])
    if not hw.is_absolute():
        hw = ROOT / hw
    takes[tid] = {
        "ds": 2,
        "hw": hw,
        "hwMain": None,
        "levelFixed": False,
        "rcli": A2 / "_renders_rcli" / f"{tid}.wav",
        "vst": A2 / "_renders_vst3" / f"{tid}.wav",
        "dur": float(j.get("durSec", 1.0)),
        "noteOff": float(j.get("noteOffSec", 0.6)),
    }

FAMILIES = OrderedDict([
    ("reverb", {"phase": ("tail",), "pat": [r"^fix_reverb_.*", r"^f2_reverb_.*"]}),
    ("lfo_amp", {"phase": ("attack", "sustain"), "pat": [r"^fix_lfo_amp_.*"]}),
    ("crusher", {"phase": ("sustain",), "pat": [r"^fix_crusher_.*"]}),
    ("sub", {"phase": ("sustain",), "pat": [r"^fix_sub_.*"]}),
    ("super", {"phase": ("sustain",), "pat": [r"^fix_color_super.*"]}),
    ("noise", {"phase": ("sustain",), "pat": [r"^fix_noise_.*"]}),
    ("xmod", {"phase": ("sustain",), "pat": [r"^fix_xmod_.*", r"^f2_xmod_.*"]}),
    ("ext_cb", {"phase": ("sustain",), "pat": [r"^fix_osc1_ext_wave_127$", r"^f2_ext_wave_12[07]_col_.*"]}),
    ("keytrack", {"phase": ("sustain",), "pat": [r"^fix_keytrack_sos_127_(60|84)$"]}),
    ("penv", {"phase": ("attack",), "pat": [r"^fix_penv_.*"]}),
    ("lfo_sh_chaos", {"phase": ("sustain",), "pat": [r"^fix_lfo_wave_(102|127)$"]}),
    ("fade", {"phase": ("sustain",), "pat": [r"^fix_lfo_fade_.*"]}),
    ("fenv", {"phase": ("attack",), "pat": [r"^fix_fenv_sos_.*"]}),
    ("porta", {"phase": ("sustain",), "pat": [r"^fix_porta_.*"]}),
    ("preset_G", {"phase": ("sustain", "tail"), "pat": [r"^fix_G.*"]}),
    ("preset_pc", {"phase": ("sustain", "tail"), "pat": [r"^fix_pc_.*"]}),
])

res = {"hwIdleFloorDbfs": round(HW_IDLE_DB, 2), "marginDb": MARGIN_DB, "families": {}}
for fam, spec in FAMILIES.items():
    rx = [re.compile(p) for p in spec["pat"]]
    ids = sorted(tid for tid in takes if any(r.search(tid) for r in rx))
    rows = {}
    for tid in ids:
        t = takes[tid]
        if not t["hw"].exists():
            continue
        rows[tid] = analyze_take(t["hw"], t["rcli"], t["vst"], t["dur"], t["noteOff"],
                                 main_p=t.get("hwMain"), level_fixed=t.get("levelFixed", False))
    res["families"][fam] = {"phases": list(spec["phase"]), "takes": rows}

# ---------- preset feature coverage ----------
def prm_vals(path: Path) -> dict:
    vals = {}
    if not path.exists():
        return vals
    for line in path.read_text(encoding="latin-1").splitlines():
        m = re.match(r"([A-Z0-9_]+)\((-?\d+)\)", line.strip())
        if m:
            vals[m.group(1)] = int(m.group(2))
    return vals


def cc_choice(cc: int, max_opt: int = 5) -> int:
    return (cc * max_opt + 63) // 127


cov = {}
gold = json.loads((CORPUS / "golden_presets_catalog.json").read_text(encoding="utf-8"))["presets"]
g_feats = OrderedDict((k, []) for k in ("reverb", "delay", "lfo_amp", "lfo_pitch", "lfo_filter", "lfo_fade",
                                       "crusher", "sub", "noise", "xmod", "super", "ext"))
for p in gold:
    c = {int(k): int(v) for k, v in p["baseCcs"].items()}
    on = {
        "reverb": c.get(91, 0) > 0,
        "delay": c.get(94, 0) > 0,
        "lfo_amp": c.get(30, 64) != 64,
        "lfo_pitch": c.get(26, 64) != 64,
        "lfo_filter": c.get(28, 64) != 64,
        "lfo_fade": c.get(27, 0) > 0,
        "crusher": c.get(12, 0) > 0,
        "sub": c.get(18, 0) > 0,
        "noise": c.get(19, 0) > 0,
        "xmod": c.get(52, 0) > 0,
        "super": cc_choice(c.get(46, 0)) >= 3 or cc_choice(c.get(61, 0)) >= 3,
        "ext": c.get(105, 0) > 0 or c.get(106, 0) > 0,
    }
    for k, v in on.items():
        if v:
            g_feats[k].append(p["id"])
cov["golden"] = g_feats

onb = json.loads((CORPUS / "onboard_presets_catalog.json").read_text(encoding="utf-8"))["presets"]
o_feats = OrderedDict((k, []) for k in g_feats)
for p in onb:
    v = prm_vals(Path(p["prm"]))
    name = f"pc_{p['pc']:02d}"
    on = {
        "reverb": v.get("REVERB", 0) > 0,
        "delay": v.get("DELAY", 0) > 0,
        "lfo_amp": v.get("LFO_AMP", 128) != 128,
        "lfo_pitch": v.get("LFO_PITCH", 128) != 128,
        "lfo_filter": v.get("LFO_FLT", 128) != 128,
        "lfo_fade": v.get("LFO_FADE", 0) > 0,
        "crusher": v.get("CRUSHER", 0) > 0,
        "sub": v.get("MIX_SUB_OSC", 0) > 0,
        "noise": v.get("MIX_NOISE", 0) > 0,
        "xmod": v.get("OSC1_CRS_MOD", 0) > 0,
        "super": v.get("OSC1_WAVE", 0) >= 3 or v.get("OSC2_WAVE", 0) >= 3,
        "ext": v.get("OSC1_EX", 0) != 0 or v.get("OSC2_EX", 0) != 0,
    }
    for k, x in on.items():
        if x:
            o_feats[k].append(name)
cov["onboard"] = o_feats
res["coverage"] = {
    "golden": {k: {"count": len(v), "ids": v} for k, v in g_feats.items()},
    "onboard": {k: {"count": len(v), "ids": v} for k, v in o_feats.items()},
    "nGolden": len(gold), "nOnboard": len(onb),
}

# ---------- crusher split: captura principal vs lvlfix (nivel reducido) ----------
def seg_stats(a, sr, t0, t1):
    i0 = max(0, min(len(a), int(round(t0 * sr))))
    i1 = max(i0 + 16, min(len(a), int(round(t1 * sr))))
    s = a[i0:i1]
    m = 0.5 * (s[:, 0] + s[:, 1])
    r = float(np.sqrt(np.mean(m ** 2)))
    pk = float(np.max(np.abs(m)))
    return db(r), db(pk), db(pk) - db(r)


def take_stats(path: Path, dur, note_off):
    a, sr = load(path)
    t0, t1 = phase_windows(dur, note_off)["sustain"]
    r, pk, cr = seg_stats(a, sr, t0, t1)
    return {"rms": round(r, 2), "peak": round(pk, 2), "crest": round(cr, 2)}


crusher_split = {}
cids = [f"fix_crusher_{cc}" for cc in (0, 16, 32, 48, 64, 80, 96, 112, 127)] + ["fix_G16_Crusher_Industrial_Bass_long"]
for tid in cids:
    t = takes.get(tid)
    main = A1 / f"{tid}.wav"
    if t is None or not main.exists():
        continue
    used = t["hw"]
    is_lvl = "lvlfix" in str(used).replace("\\", "/")
    crusher_split[tid] = {
        "hwManifest": str(used),
        "hwPrincipal": take_stats(main, t["dur"], t["noteOff"]),
        "sw": take_stats(t["rcli"], t["dur"], t["noteOff"]) if t["rcli"].exists() else None,
        "hwLvlfix": take_stats(used, t["dur"], t["noteOff"]) if (is_lvl and used.exists()) else None,
    }
res["crusherSplit"] = crusher_split

# ---------- summary ----------
def med(xs):
    xs = [x for x in xs if x is not None]
    return float(np.median(xs)) if xs else None


fam_summary = {}
for fam, info in res["families"].items():
    rows = info["takes"]
    entry = {}
    for ph in info["phases"]:
        meas_all = [r for r in rows.values() if r[ph]["measurable"]]
        non = [r for r in rows.values() if not r[ph]["measurable"]]
        marginal = [k for k, r in rows.items() if r[ph]["measurable"] and not r[ph]["solid"]]
        # nivel: solo filas con referencia de nivel valida (excluye lvlfix-reduced)
        meas = [r for r in meas_all if r[ph].get("levelComparable", True)]
        noncomp = sorted(k for k, r in rows.items() if not r[ph].get("levelComparable", True))
        deltas = [abs(r[ph]["rcliMinusHw"]) for r in meas if r[ph]["rcliMinusHw"] is not None]
        big = [abs(r[ph]["rcliMinusHw"]) for r in meas if r[ph]["rcliMinusHw"] is not None and abs(r[ph]["rcliMinusHw"]) >= 3.0]
        hw_vals = [r[ph]["hw"] for r in rows.values()]
        entry[ph] = {
            "n": len(rows), "measurable": len(meas_all), "notMeasurable": len(non),
            "hwMin": round(min(hw_vals), 1) if hw_vals else None,
            "hwMax": round(max(hw_vals), 1) if hw_vals else None,
            "medianAbsDeltaDb": round(med(deltas), 2) if deltas else None,
            "takesAbsDeltaGe3": len(big),
            "levelNonComparable": len(noncomp),
            "levelNonComparableIds": noncomp[:40],
            "nonMeasurableIds": sorted(k for k, r in rows.items() if not r[ph]["measurable"])[:40],
            "marginalIds": sorted(marginal)[:40],
        }
    fam_summary[fam] = entry
res["summary"] = fam_summary

# ---------- lvlfix refs (capturas a nivel reducido) ----------
lvlfix_refs = {}
for tid, t in sorted(takes.items()):
    if not t.get("levelFixed") or t.get("hwMain") is None or not t["hwMain"].exists() or not t["hw"].exists():
        continue
    a_cap, sr = load(t["hw"])
    a_main, _ = load(t["hwMain"])
    wins = phase_windows(t["dur"], t["noteOff"])
    refs, offs = {}, {}
    for ph, (t0, t1) in wins.items():
        if t1 - t0 < 0.03:
            continue
        clip = phase_clip_frac(a_main, sr, t0, t1)
        refs[ph] = "main" if clip == 0.0 else "lvlfix-reduced"
        offs[ph] = round(phase_rms(a_cap, sr, t0, t1) - phase_rms(a_main, sr, t0, t1), 1)
    lvlfix_refs[tid] = {"refs": refs, "lvlfixMinusMainDb": offs}
res["lvlfixRefs"] = lvlfix_refs

(REP / "residual_triage.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

# ---------- markdown ----------
L = []
W = L.append
W("# RESIDUAL_TRIAGE — Paso 0: piso de ruido HW y medibilidad de residuales\n")
W("Solo lectura sobre capturas y renders existentes; no se modifico el motor ni se re-renderizo.\n")
W(f"- Piso de ruido HW de referencia (`_hw_reset_init.wav`, idle): **{HW_IDLE_DB:.1f} dBFS RMS** (peak -100.5 dBFS).")
W(f"- Piso local por toma: RMS del bloque de 100 ms mas silencioso, acotado por abajo a {HW_IDLE_DB:.1f} dBFS.")
W(f"- Criterio **medible**: RMS HW en la fase >= piso local + {MARGIN_DB:.0f} dB. Si no, la diferencia SW-HW queda dentro del ruido/piso de la captura y no se puede cerrar con estas tomas.")
W("- Fases: mismas ventanas que `VST_PARITY_REPORT.csv` (attack 0..min(0.05, 0.25·noteOff); sustain 0.55..0.95·noteOff; tail noteOff+0.15..+2.0 s).")
W("- **Capturas lvlfix (nivel reducido)**: 22 tomas se recapturaron con ganancia menor (manifest `levelFixed`; misma receta MIDI/PRM, nivel grabado ~4..21 dB por debajo de la principal). Para metricas de nivel se usa la captura principal cuando no tiene muestras a full-scale en la fase (`levelRef=main`); si la principal tiene clipping en la fase se mantiene lvlfix y la comparacion de nivel se marca no comparable (`levelRef=lvlfix-reduced`, excluida de medianas y de |delta|>=3). Crest/forma siguen usando la captura del manifest. Ver 1.2.\n")

W("## 1. Resumen por familia residual\n")
W("| Familia | Fase | Tomas | Medibles | No medibles | HW min..max dBFS | Mediana abs(RCLI-HW) dB | Tomas con |delta|>=3 dB | lvlfix nivel no comp. | No medibles (IDs) |")
W("|---|---|---:|---:|---:|---|---:|---:|---:|---|")
for fam, info in res["families"].items():
    for ph in info["phases"]:
        s = fam_summary[fam][ph]
        nid = ", ".join(s["nonMeasurableIds"][:6]) + (" ..." if len(s["nonMeasurableIds"]) > 6 else "")
        ncomp = s.get("levelNonComparable", 0)
        W(f"| {fam} | {ph} | {s['n']} | {s['measurable']} | {s['notMeasurable']} | {s['hwMin']}..{s['hwMax']} | {s['medianAbsDeltaDb']} | {s['takesAbsDeltaGe3']} | {ncomp or '—'} | {nid or '—'} |")
W("")
W("Mediana abs(RCLI-HW) y |delta|>=3 se calculan solo con filas `levelComparable` (referencia de nivel valida; ver 1.2). `lvlfix nivel no comp.` = fases donde la captura principal tiene clipping y la unica HW es lvlfix (nivel reducido).\n")

W("### 1.1 Crusher: captura principal vs lvlfix (nivel reducido) y estado del objetivo de crest\n")
W("El manifest remapea `fix_crusher_16..127` a `lvlfix/` (captura HW a nivel reducido, ~6-9 dB por debajo de la principal); `fix_crusher_0` usa la captura principal. "
  "La captura principal del crusher no tiene clipping en ninguna fase, asi que la fila `crusher` de la tabla 1 ya compara el nivel contra la principal (`levelRef=main`) y no esta sesgada por el nivel reducido de lvlfix. "
  "Comparacion separada contra ambas referencias (misma ventana sustain de este informe; el SW es el mismo render en ambos casos):\n")
W("| Toma | HW principal RMS / pico / crest | SW RMS / pico / crest | HW lvlfix RMS / pico / crest | dRMS SW-princ | dRMS SW-lvlfix | dCrest SW-princ | dCrest SW-lvlfix |")
W("|---|---|---|---|---:|---:|---:|---:|")

def _f3(d):
    return f"{d['rms']} / {d['peak']} / {d['crest']}" if d else "—"


def _fd(a, b, k):
    return f"{a[k] - b[k]:+.2f}" if (a and b) else "—"


for tid, row in crusher_split.items():
    hp, sw, lv = row["hwPrincipal"], row["sw"], row["hwLvlfix"]
    W(f"| {tid.replace('fix_', '')} | {_f3(hp)} | {_f3(sw)} | {_f3(lv)} | {_fd(sw, hp, 'rms')} | {_fd(sw, lv, 'rms')} | {_fd(sw, hp, 'crest')} | {_fd(sw, lv, 'crest')} |")
W("")

cc_rows = [v for k, v in crusher_split.items() if k.startswith("fix_crusher_")]
lv_rows = [r for r in cc_rows if r["hwLvlfix"] and r["sw"]]
pr_rows = [r for r in cc_rows if r["sw"]]
g16r = crusher_split.get("fix_G16_Crusher_Industrial_Bass_long", {})


def _rng(vals):
    return f"{min(vals):+.2f}..{max(vals):+.2f}" if vals else "—"


d_rms_p = [r["sw"]["rms"] - r["hwPrincipal"]["rms"] for r in pr_rows]
d_rms_l = [r["sw"]["rms"] - r["hwLvlfix"]["rms"] for r in lv_rows]
d_cr_p = [r["sw"]["crest"] - r["hwPrincipal"]["crest"] for r in pr_rows]
d_cr_l = [r["sw"]["crest"] - r["hwLvlfix"]["crest"] for r in lv_rows]
W("**Veredicto crusher:**\n")
worst_rms = max((abs(r["sw"]["rms"] - r["hwPrincipal"]["rms"]) for r in pr_rows), default=0.0)
W(f"- **Nivel**: contra la captura principal, SW-HW = {_rng(d_rms_p)} dB (coincide en la mayoria; mayor desvio {worst_rms:.2f} dB). Contra lvlfix, SW-HW = {_rng(d_rms_l)} dB: es el nivel reducido de la captura lvlfix, no un error de nivel del DSP. No comparar el nivel SW contra lvlfix sin corregir ese offset.")
W(f"- **Crest (cumplido vs captura principal)**: CC16..127 contra la captura principal, SW-HW = {_rng(d_cr_p)} dB. Contra lvlfix, SW-HW = {_rng(d_cr_l)} dB: la captura principal esta limitada a ~-0.25 dBFS y lvlfix muestra la misma salida HW sin limitar (crest ~14.5 dB, picos equivalentes +1.2..+2.7 dBFS a nivel nominal). El render SW lleva techo a ~-0.26 dBFS para reproducir la principal; su forma interna sin techo tiene crest 14.35..14.94 dB (igual a lvlfix; ver `REVERB_LFOAMP_CRUSHER_LAWS.md` 3.3).")
if g16r and g16r.get("sw"):
    hp, sw = g16r["hwPrincipal"], g16r["sw"]
    W(f"- **G16 (CC12=72, captura principal)**: SW RMS/pico/crest {sw['rms']} / {sw['peak']} / {sw['crest']} vs HW {hp['rms']} / {hp['peak']} / {hp['crest']}; no sobreexcita (pico {sw['peak']} dBFS).")
W("")

W("### 1.2 Tomas lvlfix: referencia de nivel por fase\n")
W("22 tomas tienen captura `lvlfix` (nivel reducido, manifest `levelFixed`; misma receta MIDI/PRM). Para nivel se usa la captura principal cuando no tiene muestras a full-scale en la fase (`main`); si la principal tiene clipping en la fase se usa `lvlfix-reduced` y esa fila queda excluida de las metricas de nivel de la tabla 1.\n")
W("| Toma | attack | sustain | tail | lvlfix - principal sustain dB |")
W("|---|---|---|---|---:|")
for _tid, _d in sorted(lvlfix_refs.items()):
    _refs = _d["refs"]; _off = _d["lvlfixMinusMainDb"].get("sustain")
    W(f"| {_tid.replace('fix_', '')} | {_refs.get('attack', '—')} | {_refs.get('sustain', '—')} | {_refs.get('tail', '—')} | {_off:+.1f} |" if _off is not None else f"| {_tid.replace('fix_', '')} | {_refs.get('attack', '—')} | {_refs.get('sustain', '—')} | {_refs.get('tail', '—')} | — |")
W("")

W("## 2. Colas de presets: decaimiento real vs piso\n")
W("Trayectoria HW en la ventana tail (4 sub-bloques iguales, dBFS) y pendiente dB/s. Una cola real decae; un piso queda plano.\n")
W("| Toma | HW piso | tail HW (4 bloques) | pendiente dB/s | RCLI tail | VST tail | RCLI medible? |")
W("|---|---:|---|---:|---:|---:|---|")
for tid in sorted(list(res["families"]["preset_G"]["takes"]) + list(res["families"]["preset_pc"]["takes"])):
    for fam in ("preset_G", "preset_pc"):
        if tid in res["families"][fam]["takes"]:
            r = res["families"][fam]["takes"][tid]
            th = r["tail"]
            if tid.startswith("fix_G") or tid.startswith("fix_pc_"):
                if tid.startswith("fix_G") and not re.match(r"^fix_G(0[89]|1[0-6])", tid):
                    continue
                if tid.startswith("fix_pc_") and not re.match(r"^fix_pc_(0[1-2]|0[89]|1[0-5])_", tid):
                    continue
                W(f"| {tid.replace('fix_', '')} | {r['floorDbfs']} | {', '.join(f'{x:.1f}' for x in r.get('tailTraj', []))} | {r.get('tailSlopeDbPerSec', '—')} | {th['rcli']} | {th['vst']} | {'si' if th['measurable'] else 'no'} |")
W("")

W("### 2.1 Conclusiones de clasificacion de colas (TAIL_CLASSIFICATION.md)\n")
W("- **G09, G10, G14, G15 — sin cola real post-noteOff.** El decaimiento HW ya cae bajo el piso de ruido y termina en silencio digital; no son ruido de fondo, pero no hay cola post-noteOff medible. Su sustain si es medible.")
W("- **G16 — cola real medible.** Release de nota con senal tonal (-40.2, -68.1, -95.7, -158.7 dBFS; ~-64 dB/s). El SW corta a -240 dBFS: es un residual real de DSP.")
W("- **pc_08..15 — cola real HW.** Senal en decaimiento (-32..-48 -> -73..-81 dBFS; ~-18..-25 dB/s), sin ceros exactos. No es ruido de fondo, pero no es evaluable contra SW por el PRM placeholder.")
W("- **pc_08..63 — no evaluables por PRM placeholder.** Los 56 presets usan el mismo PRM init placeholder (`----------------`): el render SW no describe el patch real de la HW y corta a -240 dBFS. Hace falta el dump PRM real para medir paridad.\n")

# prm integrity for onboard
import hashlib
prm_groups = {}
for p in onb:
    pp = Path(p["prm"])
    txt = pp.read_text(encoding="latin-1") if pp.exists() else ""
    key = hashlib.md5(txt.encode("latin-1", "ignore")).hexdigest()[:8]
    nm = re.search(r"PATCH_NAME\(([^)]*)\)", txt)
    prm_groups.setdefault(key, {"pcs": [], "name": nm.group(1) if nm else ""})["pcs"].append(p["pc"])
placeholder_pcs = []
for g in prm_groups.values():
    if all(c == "-" for c in g["name"]) or len(g["pcs"]) > 2:
        placeholder_pcs.extend(g["pcs"])
res["prmIntegrity"] = {
    "uniqueContents": len(prm_groups),
    "groups": [{"md5": k, "name": g["name"], "pcs": g["pcs"]} for k, g in prm_groups.items()],
    "placeholderPcs": sorted(placeholder_pcs),
}
W("## 4. Integridad de PRM onboard (entrada del render SW)\n")
W(f"Contenidos PRM unicos entre los 64 presets: **{len(prm_groups)}**.")
for k, g in prm_groups.items():
    W(f"- `{k}` PATCH_NAME={g['name']!r}: pc {g['pcs'][0]:02d}..{g['pcs'][-1]:02d} ({len(g['pcs'])} presets)")
W("")
W("Mientras el PRM no sea el real, las tomas onboard afectadas no validan paridad de DSP.")
W("")
W("## 3. Cobertura de funciones en presets\n")
W("| Funcion | Golden G01..G20 (de 20) | Onboard pc_00..63 (de 64) |")
W("|---|---:|---:|")
names = {"reverb": "Reverb (CC91/REVERB)", "delay": "Delay (CC94/DELAY)", "lfo_amp": "LFO->Amp (CC30/LFO_AMP)",
         "lfo_pitch": "LFO->Pitch (CC26/LFO_PITCH)", "lfo_filter": "LFO->Filter (CC28/LFO_FLT)",
         "lfo_fade": "LFO Fade (CC27/LFO_FADE)", "crusher": "Crusher (CC12/CRUSHER)", "sub": "Sub osc (CC18/MIX_SUB_OSC)",
         "noise": "Noise (CC19/MIX_NOISE)", "xmod": "Cross-Mod (CC52/OSC1_CRS_MOD)", "super": "SuperSaw/Square/Tri (wave>=3)",
         "ext": "Banco Extended (OSC*_EX)"}
for k in g_feats:
    W(f"| {names[k]} | {res['coverage']['golden'][k]['count']} | {res['coverage']['onboard'][k]['count']} |")
W("")
W("IDs golden con la funcion activa:")
for k in g_feats:
    ids = ", ".join(x.split("_")[0] for x in res["coverage"]["golden"][k]["ids"]) or "—"
    W(f"- {names[k]}: {ids}")
W("")
W("IDs onboard con la funcion activa:")
for k in g_feats:
    ids = ", ".join(res["coverage"]["onboard"][k]["ids"]) or "—"
    W(f"- {names[k]}: {ids}")
W("")
W("## 5. Veredicto (medible / no medible)\n")
W("**Medibles (senal HW claramente sobre el piso, >= 6 dB; casi todas >= 12 dB):**")
W("- Reverb (14 tomas, tail HW -64..-28 dBFS): medible. 11/14 con |delta| >= 3 dB.")
W("- LFO->Amp (5 tomas, attack/sustain): medible, 4/5 con |delta| >= 3 dB (mediana 7.8/7.3 dB).")
W(f"- Crusher (9 tomas, sustain): medible. El nivel de la tabla 1 se compara contra la captura principal (`levelRef=main`; lvlfix es nivel reducido): mediana abs(RCLI-HW) = {fam_summary['crusher']['sustain']['medianAbsDeltaDb']} dB y SW-HW principal {_rng(d_rms_p)} dB. Crest SW-HW principal {_rng(d_cr_p)} dB (objetivo cumplido; frente a lvlfix {_rng(d_cr_l)} dB, diferencia del limitador de captura de la principal; ver 1.1).")
W("- Sub (7 tomas): medible; `fix_sub_level_0` es un leak HW de -102.8 dBFS (+11 dB sobre idle), marginal.")
W("- SuperSaw/Square/Tri (27 tomas): medible; 18/27 con |delta| >= 3 dB.")
W("- Ruido (7 tomas): medible; `fix_noise_level_0` HW -85.8 dBFS vs SW -240 (leak HW, medible).")
W("- XMOD (30 tomas): medible en nivel (mediana 0.6 dB); la diferencia real es espectral (centroide), no RMS.")
W("- Banco Extended/CB (7 tomas): medible; col0/col64 de wave 120 y col0/64 de wave 127 estan a +10..+17 dB del piso (marginales pero por encima).")
W("- Keytrack CC127 notas 60/84 (2 tomas): medible.")
W("- Pitch Env (12 tomas), LFO S&H/Chaos (2), Fade (5), Filter Env (18), Portamento (9): medible en nivel; sus residuales son de forma/tiempo.")
gs_ = fam_summary["preset_G"]["sustain"]; gt_ = fam_summary["preset_G"]["tail"]
W(f"- Golden G01..G20 sustain ({gs_['n']} tomas) y tail de {gt_['measurable']}/{gt_['n']}: medible. Casos con cola real y SW cortado: G08 (HW -80..-102 dBFS, decae 11.6 dB/s), G16 (cola real medible: HW -40..-159 dBFS, decae 64 dB/s), G11/G12/G13/G19 con delta 3.5..5.7 dB.")
pc_takes_ = res["families"]["preset_pc"]["takes"]
pc07_ = [k for k in sorted(pc_takes_) if re.match(r"^fix_pc_0[0-7]_", k)]
def _pc_short(k):
    parts = k.split("_")
    return f"pc_{parts[2]}" if len(parts) > 2 else k
pc_med_ = [_pc_short(k) for k in pc07_ if pc_takes_[k]["tail"]["measurable"]]
pc_nom_ = [_pc_short(k) for k in pc07_ if not pc_takes_[k]["tail"]["measurable"]]
W(f"- Onboard pc_00..07 tail (nivel segun 1.2; pc_00/02/05/07 usan la captura principal donde no tiene clipping): medible en {', '.join(pc_med_) or '—'}; no medible en {', '.join(pc_nom_) or '—'}.")
W("")
W("**No medibles con estas capturas (senal HW en el piso o por debajo):**")
W("- G09, G10, G14, G15 tail: sin cola real post-noteOff. Su cola HW es decaimiento real ya bajo el piso que termina en silencio digital (piso -114.2 dBFS); no es ruido de fondo. Su sustain (-100..-82 dBFS) si es medible.")
pc_nm_written = False
for _k in pc07_:
    if not pc_takes_[_k]["tail"]["measurable"]:
        _r = pc_takes_[_k]["tail"]
        W(f"- {_pc_short(_k)} tail: HW {_r['hw']} dBFS, +{_r['marginDb']} dB sobre piso (no medible; ref. {_r['levelRef']}).")
        pc_nm_written = True
if not pc_nm_written:
    W("- pc_00..07: ninguna cola queda no medible; en pc_02/pc_07 la captura principal no tiene clipping y la comparacion de nivel ya no usa lvlfix (21 dB mas baja).")
W("- `fix_lfo_amp_0` marcado marginal por piso local conservador: la modulacion baja la senal a -10 dB en valles; frente al piso idle (-114.2) es medible.")
W("")
W("**No evaluable por entrada invalida (no es residual de DSP):**")
W("- Onboard pc_08..63 (56 presets): no evaluables por PRM placeholder `----------------` (mismo contenido para los 56). pc_08..15 tienen cola HW real (-32..-48 -> -73..-81 dBFS; ~-18..-25 dB/s; sin ceros exactos) y el resto de pc_08..63 tambien muestra cola real HW decreciente; el render SW uso el patch init (AMP_REL=0, REV=0, DLY=0) y corta a -240. Hace falta el dump PRM real de esos bancos para medir paridad. La afirmacion previa de que la cola HW era ruido de fondo queda corregida por este triaje.")
W("- pc_03 y pc_04 comparten el mismo PRM (PATCH04, md5 bac7306a).")
W("")
(REP / "RESIDUAL_TRIAGE.md").write_text("\n".join(L) + "\n", encoding="utf-8")

# console summary
print("HW idle floor dBFS:", round(HW_IDLE_DB, 2))
for fam, info in res["families"].items():
    for ph in info["phases"]:
        s = fam_summary[fam][ph]
        print(f"{fam:14s} {ph:7s} n={s['n']:3d} meas={s['measurable']:3d} non={s['notMeasurable']:3d} hw={s['hwMin']}..{s['hwMax']} med|d|={s['medianAbsDeltaDb']} ge3={s['takesAbsDeltaGe3']} nonIds={s['nonMeasurableIds'][:4]}")
print("\nCOVERAGE golden/onboard:")
for k in g_feats:
    print(f"{k:10s} G={res['coverage']['golden'][k]['count']:2d}/20 pc={res['coverage']['onboard'][k]['count']:2d}/64")
print("\nwrote", REP / "RESIDUAL_TRIAGE.md", "and residual_triage.json")
