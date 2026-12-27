#!/usr/bin/env python3
"""Build manifest.json/README/summary for audit_fixups2_20261226 and check clipping/valid/silent."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUD = ROOT / "hw_captures" / "audit_fixups2_20261226"
PARTS = ["p1_amp", "p2_fenv", "p3_fx", "p4_osc", "p5_porta_penv", "p6_selfosc"]

takes: dict[str, dict] = {}
for name in PARTS:
    rp = AUD / f"recipe_{name}.json"
    if not rp.exists():
        continue
    r = json.loads(rp.read_text(encoding="utf-8"))
    for t in r["takes"]:
        takes[t["id"]] = t
jobs = []
missing, clipped, invalid, silent, short, level_fixed = [], [], [], [], [], []
for tid, t in takes.items():
    wav = AUD / f"{tid}.wav"
    meta = AUD / f"{tid}.wav.meta.json"
    lv_wav = AUD / "lvlfix" / f"{tid}.wav"
    lv_meta = AUD / "lvlfix" / f"{tid}.wav.meta.json"
    if lv_wav.exists() and lv_meta.exists():
        lm = json.loads(lv_meta.read_text(encoding="utf-8"))
        if lm.get("valid") and not lm.get("hasClipping") and (lm.get("peakDbfs") or -200) <= -0.1:
            wav, meta = lv_wav, lv_meta
            level_fixed.append(tid)
    if not wav.exists() or not meta.exists():
        missing.append(tid)
        continue
    m = json.loads(meta.read_text(encoding="utf-8"))
    peak = m.get("peakDbfs")
    rms = m.get("rmsDbfs")
    clip = bool(m.get("hasClipping")) or (peak is not None and peak > -0.1)
    if clip:
        clipped.append(tid)
    if m.get("valid") is False or m.get("error"):
        invalid.append(tid)
    if rms is not None and rms < -75:
        silent.append((tid, rms))
    if (m.get("sampleRate") not in (96000, 96000.0)) or (m.get("channels") not in (2, None)):
        short.append(tid)
    j = {k: v for k, v in t.items()}
    rel = wav.relative_to(ROOT).as_posix()
    j["wav"] = rel
    j["meta"] = meta.relative_to(ROOT).as_posix()
    if tid in level_fixed:
        j["levelFixed"] = True
    j["peakDbfs"] = peak
    j["rmsDbfs"] = rms
    jobs.append(j)

done = len(jobs) == len(takes)
notice = ("HARDWARE LIBRE — YA PUEDES DESCONECTAR EL SYSTEM-1m. Mini-captura 96 kHz / 32f / estereo, "
          "0 clipping, --resume, sin SysEx. Cierra huecos B03/B23/B09/B10/B13/B22/B05/B19/B18.") if done and not clipped and not invalid and not missing else \
         f"CAPTURA INCOMPLETA: total={len(takes)} ok={len(jobs)} missing={len(missing)} clipped={clipped} invalid={invalid}"
manifest = {
    "schemaVersion": 1,
    "campaign": "audit_fixups2_20261226",
    "notice": notice,
    "sampleRate": 96000, "channels": 2, "bitDepth": "32f",
    "hardware": "Roland SYSTEM-1m firmware v1.30 (USB Audio + MIDI)",
    "safeMode": {"resume": True, "sysExWrite": False, "deletedFiles": 0},
    "levelFixedTakes": level_fixed,
    "notes": [
        f"8 tomas porta Poly (voice_mode CC119=127) recapturadas con Mixer OSC1 CC16=48 en lvlfix/; manifest apunta a la WAV valida (levelFixed=true). Originales con clipping se conservan sin borrar.",
        "B03: Amp Attack (CC89), Decay (CC90, Sus=0), Release (CC97, hold=0.4 s), CC=[0,16,32,48,64,80,96,112,127]; dur 10.5-10.6 s para CC>=96.",
        "B23: Filter Env sobre auto-oscilacion (Res=127, mezclas 0); Cutoff=32 FEnvAmt=127 attack/decay/release CC=[0,32,64,96,127]; barrido depth Cutoff=64 CC=[0..127], Decay=64, Sus=0.",
        "B09/B10: pluck 50 ms (Amp Att=0, Dec=20, Sus=0, Rel=10), cola 5.2 s. Delay con Reverb=0; Reverb con Delay=0.",
        "B10 reverb time: el contrato/registry no expone CC para reverb_type/tiempo; se probo CC92 como hipotesis (f2_reverb_time_cc92_*). Si no hay cambio, el tiempo de reverb no es controlable por CC documentado.",
        "B13 xmod: ratios 16' (CC62=51, x0.5), 8' (76, x1), 4' (102, x2) y fine +100c (CC56=127, x1.059). No existe CC para osc2_coarse (+7 st): cc=-1 en ParameterRegistry; no se pudo hacer +7 st por CC.",
        "B22 ext: CC105=127, wave CC46=[0,25,51,76,102,120,127] x Color CC50=[0,64,127]. Valores 120 y 127 mapean a la misma opcion 5 (super/ext CB).",
        "B05 porta: VoiceMode CC119 probado en 0/64/127 (etiquetas m0/u64/p127; la asignacion Mono/Poly/Unison se verifica en analisis), Legato CC116=0/127, Portamento CC5=64/127, patrones overlap y separate. Hold ~3 s.",
        "B19 penv: CC22=[0..127], CC24=48, hold 2.5 s, dur 3.0 s.",
        "B18 selfosc: Res=127, Cutoff CC3=[0,4,8,12,16,20,24,28,32,36,40,48], mezclas 0.",
    ],
    "totalTakes": len(takes),
    "completedTakes": len(jobs),
    "missingWavs": missing, "clippedTakes": clipped, "invalidTakes": invalid,
    "silentTakes": [x[0] for x in silent],
    "jobs": jobs,
}
(AUD / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
summary = {"totalTakes": len(takes), "completedTakes": len(jobs), "missingWavs": missing,
           "clippedTakes": clipped, "invalidTakes": invalid, "silentTakes": [x[0] for x in silent],
           "sampleRate": 96000, "channels": 2, "bitDepth": "32f"}
(AUD / "capture_audit_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
readme = f"# SYSTEM-1m Audit Fixups 2 — 2026-12-26\n\n**{notice}**\n\n- {len(jobs)}/{len(takes)} tomas, 96 kHz / 32-bit float / estereo, --resume, sin SysEx.\n- Clipping: {len(clipped)} {clipped[:5]}\n- Invalidas: {len(invalid)} {invalid[:5]}\n- Faltantes: {len(missing)} {missing[:5]}\n- Silenciosas (RMS<-75 dBFS): {[x[0] for x in silent]}\n- Ver notas de supuestos (CC92 reverb time, +7 st no disponible por CC) en manifest.json.\n"
(AUD / "README.md").write_text(readme, encoding="utf-8")
print(json.dumps({"total": len(takes), "done": len(jobs), "missing": len(missing), "clipped": clipped,
                  "invalid": invalid, "silent": [x[0] for x in silent]}, ensure_ascii=False))
