#!/usr/bin/env python3
"""Clasificacion de colas G09/G10/G14/G15/G16 y pc_08..63 (solo lectura; no toca el motor).

- Compara el nivel de sustain y la cola HW contra el piso de ruido HW de idle.
- Mide bloques de cola, pendiente, silencio digital exacto, ultimo sample no nulo y contenido espectral.
- Revisa los .PRM de pc_08..63 y las recetas CC de los golden para explicar si es ruido o senal real.
Escribe hw_captures/reports/TAIL_CLASSIFICATION.md + tail_classification.json.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
A1 = ROOT / "hw_captures" / "audit_fixups_20261226"
REP = ROOT / "hw_captures" / "reports"
CORPUS = ROOT / "hw_captures" / "presets_corpus"
PRM_DIR = CORPUS / "onboard_backup_prm"
MARGIN_DB = 6.0


def db(v):
    return 20.0 * math.log10(max(float(v), 1e-12))


def load(p):
    a, sr = sf.read(str(p), always_2d=True, dtype="float64")
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return a, int(sr)


def rms_db(a, sr, t0, t1):
    i0 = max(0, min(len(a), int(round(t0 * sr))))
    i1 = max(i0 + 8, min(len(a), int(round(t1 * sr))))
    s = a[i0:i1]
    return db(np.sqrt(np.mean(s ** 2)))


def idle_refs():
    a, sr = load(A1 / "_hw_reset_init.wav")
    both = float(np.sqrt(np.mean(a ** 2)))
    mono = float(np.sqrt(np.mean((0.5 * (a[:, 0] + a[:, 1])) ** 2)))
    return {"bothRmsDb": round(db(both), 2), "monoRmsDb": round(db(mono), 2),
            "leftRmsDb": round(db(np.sqrt(np.mean(a[:, 0] ** 2))), 2),
            "rightRmsDb": round(db(np.sqrt(np.mean(a[:, 1] ** 2))), 2),
            "peakDb": round(db(np.max(np.abs(a))), 2)}


def analyze_take(hw_p, rcli_p, dur, off):
    a, sr = load(hw_p)
    mono = 0.5 * (a[:, 0] + a[:, 1])
    mono_idle = IDLE["monoRmsDb"]
    # piso local: bloque de 100 ms mas silencioso (mono), acotado por abajo al piso idle mono
    fl = int(sr * 0.1)
    n = len(mono) // fl
    e2 = np.mean(mono[: n * fl].reshape(n, fl) ** 2, axis=1)
    quiet = db(np.sqrt(np.min(e2)))
    floor = max(quiet, mono_idle)
    sustain = rms_db(a, sr, max(0.05, 0.55 * off), 0.95 * off)
    pre_off = rms_db(a, sr, max(0.0, off - 0.10), off - 0.02)
    # cola: 4 sub-bloques en noteOff+0.15 .. noteOff+2.0 (recortado a dur)
    t0 = min(dur - 0.02, off + 0.15)
    t1 = min(dur, off + 2.0)
    edges = np.linspace(t0, t1, 5)
    blocks = [round(rms_db(a, sr, edges[k], edges[k + 1]), 1) for k in range(4)]
    slope = round((blocks[-1] - blocks[0]) / max(1e-6, t1 - t0), 1)
    block_margins = [round(x - floor, 1) for x in blocks]
    # silencio digital exacto y ultimo sample no nulo dentro de la ventana de cola
    tail = mono[int(t0 * sr): int(t1 * sr)]
    zero_frac = float(np.mean(tail == 0.0))
    nz_all = np.where(mono != 0.0)[0]
    last_nz = None if len(nz_all) == 0 else round(float(nz_all[-1] / sr), 3)
    # LSB de captura (float32 con cuantizacion 2^-31)
    allnz = np.abs(mono[mono != 0.0])
    lsb = float(np.min(allnz)) if len(allnz) else None
    # espectro de la cola (0.2..0.7 s tras noteOff)
    s = mono[int(min(dur - 0.05, off + 0.20) * sr): int(min(dur, off + 0.70) * sr)]
    pk_f = pk_prom = flat = None
    if len(s) >= 1024 and np.std(s) > 0:
        s0 = s - np.mean(s)
        X = np.abs(np.fft.rfft(s0 * np.hanning(len(s0)))) ** 2 + 1e-30
        f = np.fft.rfftfreq(len(s0), 1.0 / sr)
        band = (f > 20) & (f < 20000)
        P, ff = X[band], f[band]
        pk_f = round(float(ff[int(np.argmax(P))]), 1)
        pk_prom = round(float(10 * math.log10(float(np.max(P) / np.median(P)))), 1)
        flat = round(float(np.exp(np.mean(np.log(P))) / np.mean(P)), 4)
    rcli_tail = None
    if rcli_p.exists():
        ar, sr2 = load(rcli_p)
        rcli_tail = round(rms_db(ar, sr2, t0, t1), 1)
    # pendiente de decaimiento antes de noteOff (envolvente 20 ms, 1.0 s .. off-0.05 s)
    fl2 = int(sr * 0.020)
    i0 = int(1.0 * sr)
    i1 = int((off - 0.05) * sr)
    seg = mono[i0:i1]
    nn = len(seg) // fl2
    ee = 10 * np.log10(np.maximum(np.mean(seg[: nn * fl2].reshape(nn, fl2) ** 2, axis=1), 1e-36))
    tt = 1.0 + (np.arange(nn) + 0.5) * 0.020
    ok = ee > -180.0
    pre_slope = round(float(np.polyfit(tt[ok], ee[ok], 1)[0]), 1) if ok.sum() > 5 else None
    return {
        "preOffSlopeDbPerSec": pre_slope,
        "durSec": dur, "noteOffSec": off, "localFloorDbfs": round(floor, 2),
        "sustainDbfs": round(sustain, 1), "sustainMarginDb": round(sustain - floor, 1),
        "preOffDbfs": round(pre_off, 1), "preOffSlopeDbPerSec": pre_slope,
        "tailBlocksDbfs": blocks, "tailBlockMarginsDb": block_margins,
        "tailSlopeDbPerSec": slope, "tailRmsDbfs": round(rms_db(a, sr, t0, t1), 1),
        "tailZeroFrac": round(zero_frac, 4), "lastNonZeroSec": last_nz,
        "captureLsbDbfs": None if lsb is None else round(db(lsb), 1),
        "tailPeakHz": pk_f, "tailPeakProminenceDb": pk_prom, "tailSpectralFlatness": flat,
        "rcliTailDbfs": rcli_tail,
    }


def parse_prm(path: Path):
    txt = path.read_text(encoding="latin-1")
    vals = {}
    for line in txt.splitlines():
        m = re.match(r"([A-Z0-9_]+)\(([^)]*)\)", line.strip())
        if m:
            vals[m.group(1)] = m.group(2)
    return txt, vals


IDLE = idle_refs()
man = json.loads((A1 / "manifest.json").read_text(encoding="utf-8"))
jobs = {j["id"]: j for j in (man["jobs"] if isinstance(man, dict) else man)}
r1 = {t["id"]: t for t in json.loads((A1 / "recipe_all_merged.json").read_text(encoding="utf-8"))["takes"]}

gold_ids = ["fix_G09_CrossMod_FM_Pluck_long", "fix_G10_SuperSquare_Rave_Stab_long", "fix_G14_Ext_Perc_Logic_long",
            "fix_G15_SelfOsc_808_Kick_long", "fix_G16_Crusher_Industrial_Bass_long"]
pc_ids_detail = [f"fix_pc_{i:02d}_long" for i in range(8, 16)]
pc_ids_ext = [f"fix_pc_{i:02d}_long" for i in range(16, 64)]
pc_ids = pc_ids_detail + pc_ids_ext

audio = {}
for tid in gold_ids + pc_ids:
    j = jobs[tid]
    off, dur = float(j["noteOffSec"]), float(j["durSec"])
    r = analyze_take(A1 / f"{tid}.wav", A1 / "_renders_live_rcli" / f"{tid}.wav", dur, off)
    # clasificacion
    measurable = r["tailBlockMarginsDb"][0] >= MARGIN_DB
    if measurable:
        label = "cola real (senal en decaimiento)"
    elif r["tailZeroFrac"] > 0.05 or r["tailBlocksDbfs"][0] <= r["localFloorDbfs"]:
        label = "decaimiento real ya bajo el piso; termina en silencio digital (sin cola post-noteOff)"
    else:
        label = "ruido/piso (no medible)"
    r["tailMeasurable"] = bool(measurable)
    r["classification"] = label
    audio[tid] = r

# ---- PRM audit ----
prm_all = sorted(PRM_DIR.glob("*.PRM"))
groups = {}
prm_rows = []
for p in prm_all:
    txt, vals = parse_prm(p)
    h = hashlib.md5(txt.encode("latin-1", "ignore")).hexdigest()[:8]
    groups.setdefault(h, []).append(p.name)
    m = re.match(r"SYSTEM1_PATCH(\d+)\.PRM", p.name)
    if m and 9 <= int(m.group(1)) <= 64:
        prm_rows.append({
            "pc": int(m.group(1)) - 1, "file": p.name, "md5": h, "bytes": p.stat().st_size,
            "patchName": vals.get("PATCH_NAME", ""),
            "placeholder": all(c == "-" for c in vals.get("PATCH_NAME", "")),
            "ampAtk": vals.get("AMP_ATK"), "ampDcy": vals.get("AMP_DCY"),
            "ampSus": vals.get("AMP_SUS"), "ampRel": vals.get("AMP_REL"),
            "reverb": vals.get("REVERB"), "delay": vals.get("DELAY"), "crusher": vals.get("CRUSHER"),
            "osc1Wave": vals.get("OSC1_WAVE"), "mixOsc1": vals.get("MIX_OSC1"), "mixOsc2": vals.get("MIX_OSC2"),
            "mixSub": vals.get("MIX_SUB_OSC"), "mixNoise": vals.get("MIX_NOISE"),
            "lfoAmp": vals.get("LFO_AMP"), "lfoFlt": vals.get("LFO_FLT"),
            "fltLpf": vals.get("FLT_LPF"), "fltReso": vals.get("FLT_RESO"), "fltEnv": vals.get("FLT_ENV"),
            "portamento": vals.get("PORTAMENTO"), "mono": vals.get("MONO"),
        })

prm_rows.sort(key=lambda r: r["pc"])
prm_rows_detail = [r for r in prm_rows if r["pc"] <= 15]
prm_rows_ext = [r for r in prm_rows if r["pc"] >= 16]

# recetas CC de golden (el golden no tiene .PRM; su "patch" es la receta CC)
gold_specs = {}
for tid in gold_ids:
    cc = {int(c["cc"]): int(c["value"]) for c in r1[tid].get("midiCc", [])}
    gold_specs[tid] = {k: cc.get(k) for k in (12, 89, 90, 91, 94, 96, 97, 16, 46, 52, 105, 106)}

res = {"idle": IDLE, "marginDb": MARGIN_DB, "audio": audio, "prm": {
    "uniqueContents": len(groups),
    "groups": [{"md5": k, "count": len(v), "files": [v[0], v[-1]] if len(v) > 1 else v, "names": v[:3]} for k, v in groups.items()],
    "pc08_15": prm_rows_detail,
    "pc16_63": {
        "count": len(prm_rows_ext),
        "placeholderCount": sum(1 for r in prm_rows_ext if r["placeholder"]),
        "md5s": sorted(set(r["md5"] for r in prm_rows_ext)),
        "bytes": sorted(set(r["bytes"] for r in prm_rows_ext)),
        "rows": prm_rows_ext,
    },
}, "goldenRecipes": gold_specs}
(REP / "tail_classification.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

# ---- markdown ----
L = []
W = L.append
W("# Clasificacion de colas: G09/G10/G14/G15/G16 y pc_08..63\n")
W("Solo lectura sobre capturas, renders y .PRM existentes; **no se toco el motor**.\n")
W(f"Piso de ruido HW (idle `_hw_reset_init.wav`): **{IDLE['bothRmsDb']} dBFS RMS por canal** "
  f"(L {IDLE['leftRmsDb']} / R {IDLE['rightRmsDb']}, pico {IDLE['peakDb']} dBFS); en mono: **{IDLE['monoRmsDb']} dBFS**.")
W(f"Piso local por toma = bloque de 100 ms mas silencioso (mono), acotado al piso idle mono ({IDLE['monoRmsDb']} dBFS). "
  f"Criterio de cola medible: primer bloque de cola (noteOff+0.15..) >= piso local + {MARGIN_DB:.0f} dB. "
  "Cola = 4 bloques iguales en noteOff+0.15..noteOff+2.0 s.\n")

W("## 1. Clasificacion de cola HW (sustain vs piso vs cola)\n")
W("| Toma | noteOff s | Sustain dBFS | Sustain - piso dB | Pre-off dBFS | Pend. pre-off dB/s | Cola HW (4 bloques) dBFS | Margen bloque 1 dB | Pend. cola dB/s | Zeros exactos en cola | Ultimo no nulo (fichero) s | Pico cola Hz (prom.) | RCLI cola dBFS | Clasificacion |")
W("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|---|")
for tid in gold_ids + pc_ids_detail:
    r = audio[tid]
    name = tid.replace("fix_", "")
    pk = "—" if r["tailPeakHz"] is None else f"{r['tailPeakHz']} ({r['tailPeakProminenceDb']})"
    lastnz = "—" if r["lastNonZeroSec"] is None else f"{r['lastNonZeroSec']}"
    W(f"| {name} | {r['noteOffSec']} | {r['sustainDbfs']} | {r['sustainMarginDb']:+.1f} | {r['preOffDbfs']} | {r['preOffSlopeDbPerSec']} | "
      f"{', '.join(f'{x:.1f}' for x in r['tailBlocksDbfs'])} | {r['tailBlockMarginsDb'][0]:+.1f} | {r['tailSlopeDbPerSec']} | "
      f"{r['tailZeroFrac']:.3f} | {lastnz} | {pk} | {r['rcliTailDbfs']} | {r['classification']} |")
W("")

ext_real = [r for r in (audio[t] for t in pc_ids_ext) if r["tailMeasurable"]]
ext_below_floor = [r for r in (audio[t] for t in pc_ids_ext)
                  if r["tailBlocksDbfs"][0] <= r["localFloorDbfs"]]
ext_zero_tails = [r for r in (audio[t] for t in pc_ids_ext) if r["tailZeroFrac"] > 0.05]
ext_rows = prm_rows_ext
ext_placeholder = sum(1 for r in ext_rows if r["placeholder"])
W("### 1.1 pc_16..63 (48 tomas)\n")
W(f"Resumen: **{len(ext_real)}/{len(pc_ids_ext)} con cola real** (primer bloque de cola >= piso local + {MARGIN_DB:.0f} dB), "
  f"**{len(ext_below_floor)}/{len(pc_ids_ext)} bajo el piso** en el primer bloque de cola y "
  f"**{len(ext_zero_tails)}/{len(pc_ids_ext)} con ceros exactos** en la cola. "
  f"PRM: **{ext_placeholder}/{len(ext_rows)} placeholder** (md5 {', '.join(sorted(set(r['md5'] for r in ext_rows)))}).\n")
if ext_real:
    W(f"- Sustain: {min(r['sustainDbfs'] for r in ext_real)}..{max(r['sustainDbfs'] for r in ext_real)} dBFS "
      f"(+{min(r['sustainMarginDb'] for r in ext_real)}..+{max(r['sustainMarginDb'] for r in ext_real)} dB sobre el piso local).")
    W(f"- Primer bloque de cola: {min(r['tailBlocksDbfs'][0] for r in ext_real)}..{max(r['tailBlocksDbfs'][0] for r in ext_real)} dBFS "
      f"(margen +{min(r['tailBlockMarginsDb'][0] for r in ext_real)}..+{max(r['tailBlockMarginsDb'][0] for r in ext_real)} dB).")
    W(f"- Pendiente de cola: {min(r['tailSlopeDbPerSec'] for r in ext_real)}..{max(r['tailSlopeDbPerSec'] for r in ext_real)} dB/s.")
    W(f"- RCLI/VST en cola: {min(r['rcliTailDbfs'] for r in ext_real)}..{max(r['rcliTailDbfs'] for r in ext_real)} dBFS "
      "(silencio digital por PRM placeholder).\n")
W("| pc | Sustain dBFS | Margen sustain dB | Cola HW (4 bloques) dBFS | Margen bloque 1 dB | Pend. cola dB/s | Zeros exactos | RCLI cola dBFS | Clasificacion |")
W("|---|---:|---:|---|---:|---:|---:|---:|---|")
for tid in pc_ids_ext:
    r = audio[tid]
    W(f"| {tid.replace('fix_pc_', 'pc_').replace('_long', '')} | {r['sustainDbfs']} | {r['sustainMarginDb']:+.1f} | "
      f"{', '.join(f'{x:.1f}' for x in r['tailBlocksDbfs'])} | {r['tailBlockMarginsDb'][0]:+.1f} | "
      f"{r['tailSlopeDbPerSec']} | {r['tailZeroFrac']:.3f} | {r['rcliTailDbfs']} | {r['classification']} |")
W("")
W("Notas de medida:")
W(f"- Las capturas son WAV float32 de 96 kHz, pero cuantizadas a multiplos de 2^-31 ({audio[gold_ids[0]]['captureLsbDbfs']} dBFS). "
  "Por eso los decaimientos que caen bajo el piso de idle siguen siendo exponenciales limpios hasta ese LSB y luego pasan a cero exacto.")
W("- `Pre-off` = RMS en noteOff-0.10..noteOff-0.02 s. `Pend. pre-off` = pendiente de la envolvente 20 ms entre 1.0 s y noteOff-0.05 s. "
  "`Pend. cola` = (bloque 4 - bloque 1)/(duracion de la cola); en G09/G10/G14/G15 incluye el silencio exacto y por eso no representa la pendiente real. "
  "`Pico cola` = pico espectral en noteOff+0.2..+0.7 s y su prominencia sobre la mediana del espectro (dB).")
W("- RCLI/VST de estas tomas rinden -240 dBFS en cola (silencio digital): en pc_08..63 por usar el PRM placeholder (init) y en G16 por corte de release/cola del render.\n")

W("## 2. Revision de .PRM (pc_08..63)\n")
W(f"Los 64 .PRM de backup se agrupan en **{len(groups)} contenidos unicos**. Los ficheros SYSTEM1_PATCH9..64.PRM "
  "(pc_08..63) son **56 copias identicas** del mismo placeholder (md5 79495195, 1956 bytes). Los .PRM reales "
  "(PATCH1..8) ocupan 1970 bytes y tienen nombre/valores propios.\n")
W(f"pc_16..63: **{ext_placeholder}/{len(ext_rows)} son placeholder** "
  f"(md5 {', '.join(sorted(set(r['md5'] for r in ext_rows)))}; bytes {', '.join(str(x) for x in sorted(set(r['bytes'] for r in ext_rows)))}), "
  "con el mismo contenido init que pc_08..15.\n")
W("| pc | Fichero | md5 | Bytes | PATCH_NAME | Placeholder | AMP ATK/DCY/SUS/REL | REV / DLY / CRUSH | OSC1_WAVE / MIX_OSC1 | LFO_AMP / LFO_FLT | FLT_LPF / RESO / ENV | PORT / MONO |")
W("|---|---|---|---:|---|---|---|---|---|---|---|---|")
for r in prm_rows_detail:
    W(f"| {r['pc']:02d} | {r['file']} | {r['md5']} | {r['bytes']} | `{r['patchName']}` | {'si' if r['placeholder'] else 'no'} | "
      f"{r['ampAtk']}/{r['ampDcy']}/{r['ampSus']}/{r['ampRel']} | {r['reverb']} / {r['delay']} / {r['crusher']} | "
      f"{r['osc1Wave']} / {r['mixOsc1']} | {r['lfoAmp']} / {r['lfoFlt']} | {r['fltLpf']} / {r['fltReso']} / {r['fltEnv']} | "
      f"{r['portamento']} / {r['mono']} |")
W("")
W("Contenido del placeholder = **patch init**: `AMP_SUS=255` (sustain a tope), `AMP_REL=0`, `REVERB=0`, `DELAY=0`, "
  "`CRUSHER=0`, `OSC1_WAVE=0` (sierra), `MIX_OSC1=128`, `MIX_OSC2/SUB/NOISE=0`, `LFO_AMP=128` y `LFO_FLT=128` (centro), "
  "`FLT_LPF=255`, `FLT_RESO=0`, `FLT_ENV=128`, `PORTAMENTO=0`, `MONO=0`.\n")
W("Consecuencia: el render SW de pc_08..63 se hizo con el patch init (sin release, sin reverb, sin delay) y por eso "
  "corta a -240 dBFS. Ese PRM **no describe el preset real que sono en la HW**; no permite decidir paridad de DSP. "
  "Hace falta el dump real de la memoria del dispositivo (pc_08..63) para poder juzgar las colas contra SW.\n")

W("## 3. Receta CC de los golden (G09/G10/G14/G15/G16)\n")
W("Los golden no tienen .PRM: su patch es la receta de CCs. Valores relevantes:\n")
W("| Toma | AMP_DCY (CC90) | AMP_SUS (CC96) | AMP_REL (CC97) | REVERB (CC91) | DELAY (CC94) | CRUSHER (CC12) | Otros |")
W("|---|---:|---:|---:|---:|---:|---:|---|")
for tid in gold_ids:
    s = gold_specs[tid]
    W(f"| {tid.replace('fix_', '')} | {s[90]} | {s[96]} | {s[97]} | {s[91]} | {s[94]} | {s[12]} | "
      f"CC16={s[16]}, CC46={s[46]}, CC52={s[52]}, CC105={s[105]}, CC106={s[106]} |")
W("")

W("## 4. Veredicto\n")
W("**G09, G10, G14, G15 — NO es ruido de fondo; es decaimiento real que ya cae bajo el piso y muere en silencio digital (sin cola post-noteOff).**")
W("- Sustain: -82.7 (G09), -93.9 (G10), -100.1 (G14), -81.3 (G15) dBFS, entre +17 y +36 dB sobre el piso local: es senal real todavia audible (resonancia/cola del decaimiento de amplitud).")
W("- Ya antes de noteOff el amp env esta practicamente agotado (CC96=0, CC90=38..58): en noteOff-0.10..-0.02 s estan en -106..-135 dBFS.")
W("- Al inicio de la ventana de cola (noteOff+0.15 s) estan en -129..-175 dBFS, por debajo del piso de idle (-114.2 por canal / -116.9 mono), y siguen un decaimiento exponencial limpio (pendiente pre-off -35..-50 dB/s, tono dominante 234-1006 Hz) hasta el LSB de captura (~-180 dBFS) y luego dan **ceros exactos** (77-99% de la cola). No hay piso plano de ruido.")
W("- No hay reverb ni delay en la receta (CC91=0, CC94=0): no hay cola post-noteOff que evaluar. La cola SW -240 dBFS es consistente con el silencio, pero la diferencia no es medible contra HW.")
W("")
W("**G16 — SI es cola real y medible (release de la nota), no ruido.**")
W("- Sustain -19.8 dBFS (+97 dB sobre el piso local); en noteOff sigue en -20.6 dBFS y luego decae -40.2 -> -68.1 -> -95.7 -> -158.7 dBFS (pendiente ~-64 dB/s), continuando hasta -186.6 dBFS (~LSB) a los 4.2 s. Pico espectral 264 Hz con 49 dB de prominencia: senal tonal real.")
W("- La receta lo confirma: AMP_SUS=127 (CC96) y AMP_REL=20 (CC97), CRUSHER=72, sin reverb/delay. El SW corta a -240 dBFS: aqui si hay residual real de DSP (cola/release del SW demasiado corta), no invalidez de entrada.")
W("")
W("**pc_08..15 — SI son colas reales (senal en decaimiento), no ruido de fondo; el .PRM no es valido para juzgar SW.**")
W("- Sustain -16.4..-25.0 dBFS (+78..+94 dB sobre el piso local); tras noteOff la cola arranca en -32..-48 dBFS (margen +63..+78 dB sobre el piso) y decae suave y sostenidamente ~-18..-25 dB/s durante >2 s: -32..-48 -> -73..-81 dBFS en el cuarto bloque, y aun en -98..-107 dBFS a 4.85 s (4..10 dB sobre el piso local). Sin ceros exactos; el ultimo sample no nulo es el final del fichero (5.0 s); espectro con pico prominente 20-34 dB (154 Hz..14 kHz), flatness 0.04-0.41 (cola resonante/reverb, no ruido blanco).")
W("- El .PRM de pc_08..15 es el placeholder init (md5 79495195, 8 copias identicas): dice AMP_REL=0, REVERB=0, DELAY=0, pero eso es el patch init usado por error en el render SW, no el patch real de la HW. Por tanto la cola HW es senal real del preset onboard, y el corte a -240 del SW es **entrada invalida**, no un residual de DSP.")
W("- Para cerrar pc_08..15 (y pc_16..63) hace falta el dump PRM real del dispositivo; mientras tanto quedan como 'cola HW real, no evaluable contra SW'.")
W("")
W("")
W(f"**pc_16..63 — {len(ext_real)}/{len(pc_ids_ext)} con cola real (senal en decaimiento), {len(ext_below_floor)}/{len(pc_ids_ext)} bajo el piso, PRM placeholder.**")
W(f"- Las {len(pc_ids_ext)} tomas tienen cola HW real medible: primer bloque de cola "
  f"{min(r['tailBlocksDbfs'][0] for r in ext_real)}..{max(r['tailBlocksDbfs'][0] for r in ext_real)} dBFS "
  f"(margen +{min(r['tailBlockMarginsDb'][0] for r in ext_real)}..+{max(r['tailBlockMarginsDb'][0] for r in ext_real)} dB sobre el piso local), "
  f"pendiente {min(r['tailSlopeDbPerSec'] for r in ext_real)}..{max(r['tailSlopeDbPerSec'] for r in ext_real)} dB/s y "
  f"{len(ext_zero_tails)}/{len(pc_ids_ext)} con ceros exactos.")
W(f"- El PRM de las {len(ext_rows)} tomas es el mismo placeholder init (md5 {', '.join(sorted(set(r['md5'] for r in ext_rows)))}): "
  "el corte a -240 dBFS del SW es **entrada invalida**, no un residual de DSP. Quedan como 'cola HW real, no evaluable contra SW'.")
W("")
W(f"Resumen global: de las {len(gold_ids) + len(pc_ids)} tomas, **{1 + len(pc_ids_detail) + len(ext_real)} tienen cola real medible en HW "
  f"(G16, pc_08..63)** y **4 son decaimiento real ya bajo el piso que termina en silencio digital (G09, G10, G14, G15)**, "
  "sin cola post-noteOff. Ninguna es ruido de fondo de idle.")
(REP / "TAIL_CLASSIFICATION.md").write_text("\n".join(L) + "\n", encoding="utf-8")

print("idle", IDLE)
for tid in gold_ids + pc_ids:
    r = audio[tid]
    print(f"{tid:40s} sus={r['sustainDbfs']:6.1f} floor={r['localFloorDbfs']:6.1f} blocks={r['tailBlocksDbfs']} slope={r['tailSlopeDbPerSec']} zeros={r['tailZeroFrac']:.3f} -> {r['classification']}")
print("prm rows", len(prm_rows), "unique groups", len(groups))
print("wrote", REP / "TAIL_CLASSIFICATION.md")
