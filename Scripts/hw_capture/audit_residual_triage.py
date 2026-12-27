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


def analyze_take(hw_p, r_p, v_p, dur, note_off):
    out = {}
    a_hw, sr = load(hw_p)
    floor, qmin = local_floor(a_hw, sr)
    wins = phase_windows(dur, note_off)
    a_r = load(r_p)[0] if r_p.exists() else None
    a_v = load(v_p)[0] if v_p.exists() else None
    for ph, (t0, t1) in wins.items():
        h = phase_rms(a_hw, sr, t0, t1)
        r = phase_rms(a_r, sr, t0, t1) if a_r is not None else None
        v = phase_rms(a_v, sr, t0, t1) if a_v is not None else None
        margin = h - floor
        out[ph] = {
            "hw": round(h, 2),
            "rcli": round(r, 2) if r is not None else None,
            "vst": round(v, 2) if v is not None else None,
            "rcliMinusHw": round(r - h, 2) if r is not None else None,
            "vstMinusHw": round(v - h, 2) if v is not None else None,
            "marginDb": round(margin, 2),
            "measurable": bool(margin >= MARGIN_DB),
            "solid": bool(margin >= SOLID_DB),
        }
    # decay check in tail (real tail vs floor/noise)
    t0, t1 = wins["tail"]
    if t1 - t0 >= 0.4:
        n = 4
        edges = np.linspace(t0, t1, n + 1)
        seg = [phase_rms(a_hw, sr, edges[i], edges[i + 1]) for i in range(n)]
        slope = (seg[-1] - seg[0]) / max(1e-6, (t1 - t0))
        out["tailTraj"] = [round(x, 1) for x in seg]
        out["tailSlopeDbPerSec"] = round(slope, 1)
    # presence of digital silence in HW (>=100 ms continuous below -200 dBFS frames)
    out["floorDbfs"] = round(floor, 2)
    out["quietestDbfs"] = round(qmin, 2)
    out["hwDurSec"] = round(len(a_hw) / sr, 3)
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
        rows[tid] = analyze_take(t["hw"], t["rcli"], t["vst"], t["dur"], t["noteOff"])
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

# ---------- summary ----------
def med(xs):
    xs = [x for x in xs if x is not None]
    return float(np.median(xs)) if xs else None


fam_summary = {}
for fam, info in res["families"].items():
    rows = info["takes"]
    entry = {}
    for ph in info["phases"]:
        meas = [r for r in rows.values() if r[ph]["measurable"]]
        non = [r for r in rows.values() if not r[ph]["measurable"]]
        marginal = [k for k, r in rows.items() if r[ph]["measurable"] and not r[ph]["solid"]]
        deltas = [abs(r[ph]["rcliMinusHw"]) for r in meas if r[ph]["rcliMinusHw"] is not None]
        big = [abs(r[ph]["rcliMinusHw"]) for r in meas if r[ph]["rcliMinusHw"] is not None and abs(r[ph]["rcliMinusHw"]) >= 3.0]
        hw_vals = [r[ph]["hw"] for r in rows.values()]
        entry[ph] = {
            "n": len(rows), "measurable": len(meas), "notMeasurable": len(non),
            "hwMin": round(min(hw_vals), 1) if hw_vals else None,
            "hwMax": round(max(hw_vals), 1) if hw_vals else None,
            "medianAbsDeltaDb": round(med(deltas), 2) if deltas else None,
            "takesAbsDeltaGe3": len(big),
            "nonMeasurableIds": sorted(k for k, r in rows.items() if not r[ph]["measurable"])[:40],
            "marginalIds": sorted(marginal)[:40],
        }
    fam_summary[fam] = entry
res["summary"] = fam_summary

(REP / "residual_triage.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

# ---------- markdown ----------
L = []
W = L.append
W("# RESIDUAL_TRIAGE — Paso 0: piso de ruido HW y medibilidad de residuales\n")
W("Solo lectura sobre capturas y renders existentes; no se modifico el motor ni se re-renderizo.\n")
W(f"- Piso de ruido HW de referencia (`_hw_reset_init.wav`, idle): **{HW_IDLE_DB:.1f} dBFS RMS** (peak -100.5 dBFS).")
W(f"- Piso local por toma: RMS del bloque de 100 ms mas silencioso, acotado por abajo a {HW_IDLE_DB:.1f} dBFS.")
W(f"- Criterio **medible**: RMS HW en la fase >= piso local + {MARGIN_DB:.0f} dB. Si no, la diferencia SW-HW queda dentro del ruido/piso de la captura y no se puede cerrar con estas tomas.")
W("- Fases: mismas ventanas que `VST_PARITY_REPORT.csv` (attack 0..min(0.05, 0.25·noteOff); sustain 0.55..0.95·noteOff; tail noteOff+0.15..+2.0 s).\n")

W("## 1. Resumen por familia residual\n")
W("| Familia | Fase | Tomas | Medibles | No medibles | HW min..max dBFS | Mediana abs(RCLI-HW) dB | Tomas con |delta|>=3 dB | No medibles (IDs) |")
W("|---|---|---:|---:|---:|---|---:|---:|---|")
for fam, info in res["families"].items():
    for ph in info["phases"]:
        s = fam_summary[fam][ph]
        nid = ", ".join(s["nonMeasurableIds"][:6]) + (" ..." if len(s["nonMeasurableIds"]) > 6 else "")
        W(f"| {fam} | {ph} | {s['n']} | {s['measurable']} | {s['notMeasurable']} | {s['hwMin']}..{s['hwMax']} | {s['medianAbsDeltaDb']} | {s['takesAbsDeltaGe3']} | {nid or '—'} |")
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
W("- Crusher (9 tomas, sustain): medible; el nivel RMS case (mediana 2 dB), el residual real es de forma (crest/HF).")
W("- Sub (7 tomas): medible; `fix_sub_level_0` es un leak HW de -102.8 dBFS (+11 dB sobre idle), marginal.")
W("- SuperSaw/Square/Tri (27 tomas): medible; 18/27 con |delta| >= 3 dB.")
W("- Ruido (7 tomas): medible; `fix_noise_level_0` HW -85.8 dBFS vs SW -240 (leak HW, medible).")
W("- XMOD (30 tomas): medible en nivel (mediana 0.6 dB); la diferencia real es espectral (centroide), no RMS.")
W("- Banco Extended/CB (7 tomas): medible; col0/col64 de wave 120 y col0/64 de wave 127 estan a +10..+17 dB del piso (marginales pero por encima).")
W("- Keytrack CC127 notas 60/84 (2 tomas): medible.")
W("- Pitch Env (12 tomas), LFO S&H/Chaos (2), Fade (5), Filter Env (18), Portamento (9): medible en nivel; sus residuales son de forma/tiempo.")
W("- Golden G01..G20 sustain (20 tomas) y tail de 16/20: medible. Casos con cola real y SW cortado: G08 (HW -80..-102 dBFS, decae 11.6 dB/s), G16 (cola real medible: HW -40..-159 dBFS, decae 64 dB/s), G11/G12/G13/G19 con delta 3.5..5.7 dB.")
W("- Onboard pc_00..07: tail medible en pc_00/01/03..07 (delta 7.4..26.3 dB); pc_02 tail no medible.")
W("")
W("**No medibles con estas capturas (senal HW en el piso o por debajo):**")
W("- G09, G10, G14, G15 tail: sin cola real post-noteOff. Su cola HW es decaimiento real ya bajo el piso que termina en silencio digital (piso -114.2 dBFS); no es ruido de fondo. Su sustain (-100..-82 dBFS) si es medible.")
W("- pc_02 tail: HW -111.2 dBFS, +2.9 dB sobre piso (no medible).")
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
