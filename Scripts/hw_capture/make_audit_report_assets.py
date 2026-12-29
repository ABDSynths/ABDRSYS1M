"""Generate VST_PARITY_REPORT.md tables and ab_listen/ pairs from existing audit data.
Reads: hw_captures/reports/VST_PARITY_REPORT.csv, hw_captures/audit_fixups_20261226/{audit_special.json,manifest.json,recipe_all_merged.json}
Writes: hw_captures/reports/VST_PARITY_REPORT.md, hw_captures/reports/ab_listen/*.wav + README.txt
"""
from __future__ import annotations
import csv, json, math, shutil, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUD = ROOT / "hw_captures" / "audit_fixups_20261226"
REP = ROOT / "hw_captures" / "reports"
AB = REP / "ab_listen"
CSV = REP / "VST_PARITY_REPORT.csv"

rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
special = json.loads((AUD / "audit_special.json").read_text(encoding="utf-8"))
manifest = json.loads((AUD / "manifest.json").read_text(encoding="utf-8"))
hw, rc, vc = special["hw"], special["rcli"], special.get("vstc", special.get("vst"))

def f(x):
    try:
        return float(x)
    except Exception:
        return None

def fmt(x, nd=1):
    if x is None:
        return "—"
    if isinstance(x, (int, float)) and (math.isnan(x) or math.isinf(x)):
        return "—"
    return f"{x:.{nd}f}"

def med(vals):
    vals = [v for v in vals if v is not None]
    return statistics.median(vals) if vals else None

# ---------- ab_listen ----------
PAIRS = [
    ("01_amp_release_127", "fix_amp_release_127", "Release largo CC127: HW vs VST live tras fixes B03."),
    ("02_amp_decay_127", "fix_amp_decay_127", "Decay lento CC127: HW tau ~3.35 s vs VST live tras fixes B03."),
    ("03_lfo_pitch_127", "fix_lfo_pitch_127", "LFO->Pitch al maximo: HW ~12 st (24 st p95-p5) vs VST live tras fix B06."),
    ("04_lfo_amp_0", "fix_lfo_amp_0", "LFO->Amp al maximo: HW ~49 dB de swing vs VST live tras fix B07."),
    ("05_hpf_pole_c2_127", "fix_hpf_pole_c2_127", "HPF al maximo sobre C2: HW vs VST live (1er orden, fc max 2 kHz) tras fix B04."),
    ("06_crusher_112", "fix_crusher_112", "Crusher CC112: HW crest ~14.6 dB vs VST live tras fix B08 (residual)."),
    ("07_reverb_level_127", "fix_reverb_level_127", "Reverb max: HW cola/RT60 vs VST live tras fix B10."),
    ("08_osc1_ext_wave_127", "fix_osc1_ext_wave_127", "Banco Extended, wave 127 (Color 0): HW casi mudo; residual documentado en B22."),
]
AB.mkdir(parents=True, exist_ok=True)
jobs = {j["id"]: j for j in manifest["jobs"]}
ab_lines = [
    "ab_listen — pares A/B para escucha",
    "Formato: WAV 96 kHz, 32-bit float, estereo. RMS real sin normalizar.",
    "*_HW.wav  = captura de hardware Roland SYSTEM-1m (v1.30), toma del manifest final (lvlfix/ cuando aplica).",
    "*_VST.wav = render de ABDRSYS1M.vst3 live (build-dry/Release, fuente viva) SIN compensaciones artificiales;",
    "            wrapper VST3 con B01 corregido (stepCount=param_range). RenderCli y VST3 salen de la misma fuente.",
    "",
]
for name, tid, why in PAIRS:
    j = jobs[tid]
    hw_src = Path(j["wav"])
    if not hw_src.is_absolute():
        hw_src = ROOT / hw_src
    vst_src = AUD / "_renders_live_vst3" / f"{tid}.wav"
    if not hw_src.exists():
        raise SystemExit(f"missing HW {hw_src}")
    if not vst_src.exists():
        raise SystemExit(f"missing VST {vst_src}")
    shutil.copy2(hw_src, AB / f"{name}_HW.wav")
    shutil.copy2(vst_src, AB / f"{name}_VST.wav")
    ab_lines.append(f"{name}: {why}  [take={tid}]")
(AB / "README.txt").write_text("\n".join(ab_lines) + "\n", encoding="utf-8")

# ---------- parity report ----------
L = []
W = L.append
W("# VST_PARITY_REPORT — SYSTEM-1m HW vs ABDRSYS1M (RenderCli / VST3)\n")
W("Fecha: 2026-12-26. Datos: `hw_captures/audit_fixups_20261226/` (424 tomas, 96 kHz / 32f / estereo).")
W("CSV completo por toma y fase: `hw_captures/reports/VST_PARITY_REPORT.csv` (1272 filas = 424 tomas x 3 fases).")
W("Metricas especializadas: `hw_captures/audit_fixups_20261226/audit_special.json`.\n")
W("## 1. Metodo y fuentes\n")
W("- **Fases**: `attack` 0 .. min(0.05 s, 0.25*noteOff); `sustain` 0.55*noteOff .. 0.95*noteOff; `tail` noteOff+0.15 s .. noteOff+2.0 s. La ventana `tail` de 2 s trunca releases largos; para ADSR/Release se usan las metricas especializadas con hold de 9-10 s.")
W("- **RMS real sin normalizar** (dBFS); no se aplica normalizacion de ganancia. `bands5Db.sub` con compuerta de piso cuando aplica; en barridos modulados se usa distribucion de centroide por frames p05/p50/p95.")
W("- **Binarios auditados (live, misma fuente viva)**: RenderCli `build-dsp/Release/Sys1mRenderCli.exe` y VST3 `build-dry/Release/ABDRSYS1M.vst3`, recompilados desde `ABDShared/Code/SynthEngines/Sys1m` + `ABDRSYS1M` tras aplicar tandas 1-3. Renders en `_renders_live_rcli/` y `_renders_live_vst3/` (424/424); sin compensaciones artificiales (B01 corregido en el wrapper).")
W("- **Lineas C++**: el snapshot de fuente `_source_snapshot/` es copia 10:08. A las 10:46 otro proceso reemplazo `Source/Dsp/*.h` por cabeceras de reenvio a `SynthEngines/Sys1m`; por eso las lineas citadas en el informe de bugs son las del snapshot auditado.")
W("- **CC11 Expression**: las tomas `lvlfix` pc_00/02/05/07 usan CC11=32 (atenuacion HW). El VST3 no expone parametro Expression, por lo que esas 4 tomas onboard salen ~+12 dB en VST; se documenta y no se usa como bug de DSP.")
W("- **Capturas lvlfix (nivel reducido)**: 22 tomas se recapturaron con ganancia de captura menor (manifest `levelFixed`) porque la captura principal quedo marcada con clipping; la receta MIDI/PRM es identica y el nivel grabado queda ~4..21 dB por debajo de la principal. Por eso el RMS/pico de `lvlfix` NO se usa como referencia de nivel: el CSV trae `level_ref`, `levelref_rmsDbfs`, `levelref_comparable` y `*_minus_levelref_rmsDb` (referencia = captura principal si no tiene muestras a full-scale en la fase; si la principal tiene clipping, `level_ref=lvlfix-reduced` y la fila no es comparable en nivel). Las metricas de forma (centroide, f0, bandas, crest) siguen usando la captura del manifest.")
W("- **VST3 audit**: `ABDAudioLab_Cli.exe vst3 audit --plugin build-dry\\Release\\ABDRSYS1M.vst3 --midi-note 60` -> valid=true, deterministic=true, maxAbsDiff=0.0, 48000 Hz; inspect en `vst_inspect.json` (71 parametros reales + 2096 pseudo-MIDI).\n")

W("## 2. Bug critico del wrapper VST3 (stepped +1) — CORREGIDO (B01)\n")
W("`ABDShared/SDKs/clap-wrapper/src/detail/vst3/parameter.cpp:124` fijaba `stepCount = param_range + 1`. `asClapValue(v) = v*stepCount + min` y el engine redondea, por lo que toda opcion discrete se desplazaba +1.")
W("- Fix aplicado: `auto steps = param_range;` en `parameter.cpp:124`; wrapper recompilado y VST3 live reconstruido.")
W("- Verificado: inspect `OSC 1 Range` stepCount=5, `Voice Mode` stepCount=2; render `#2=0.6` (nota 60) -> f0 261.5 Hz = 8`; `#60=0.5` -> Mono (1 voz); `vst3 audit` valid=true, deterministic=true, maxAbsDiff=0.0.")
W("- `vstcorr` en el CSV es el VST3 live SIN compensacion (identico a `vst`); se conserva por compatibilidad. Renders: `_renders_live_vst3/` y `_renders_live_rcli/`.\n")
W("### 2.1 Delta global por fase (mediana, dB RMS)")
W("`VST - HW` usa la referencia de nivel (`levelref`): captura principal cuando la toma es `lvlfix` y la principal no tiene muestras a full-scale en la fase. Las filas `lvlfix-reduced` (principal con clipping) se excluyen.")
W("| Fase | filas | filas nivel | VST - RCLI | VST - HW (ref. nivel) | p10..p90 |")
W("|---|---:|---:|---:|---:|---|")
for ph in ("attack", "sustain", "tail"):
    rr = [r for r in rows if r["phase"] == ph]
    rl = [r for r in rr if str(r.get("levelref_comparable")) in ("1", "True")]
    a = med([f(r["vst_minus_rcli_rmsDb"]) for r in rr])
    c = med([f(r["vst_minus_levelref_rmsDb"]) for r in rl])
    vals = sorted(v for v in (f(r["vst_minus_levelref_rmsDb"]) for r in rl) if v is not None)
    p10 = vals[int(0.1 * (len(vals) - 1))] if vals else None
    p90 = vals[int(0.9 * (len(vals) - 1))] if vals else None
    W(f"| {ph} | {len(rr)} | {len(rl)} | {fmt(a,2)} | {fmt(c,2)} | {fmt(p10,1)} .. {fmt(p90,1)} |")
W("\nVST3 live y RenderCli salen de la misma fuente: la mediana VST - RCLI es ~0.0 dB en las tres fases. Las diferencias contra HW se deben al DSP y se detallan por bloque en la seccion 5.\n")
W("## 3. Bloques x fase (medianas; RMS dBFS real, sin normalizar)\n")
W("| Bloque | Fase | n (nivel) | HW (ref. nivel) | RCLI | VSTcorr | RCLI-HW | VSTcorr-HW | VSTcorr-RCLI | dCentroide VSTcorr-RCLI % |")
W("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
groups = []
for r in rows:
    if r["group"] not in groups:
        groups.append(r["group"])
for g in groups:
    for ph in ("attack", "sustain", "tail"):
        rr = [r for r in rows if r["group"] == g and r["phase"] == ph]
        rl = [r for r in rr if str(r.get("levelref_comparable")) in ("1", "True")]
        if not rl:
            continue
        wh = med([f(r["levelref_rmsDbfs"]) for r in rl]); wr = med([f(r["rcli_rmsDbfs"]) for r in rl]); wv = med([f(r["vstcorr_rmsDbfs"]) for r in rl])
        dc = med([f(r["vstcorr_minus_rcli_centroidPct"]) for r in rl])
        W(f"| {g} | {ph} | {len(rl)} | {fmt(wh,1)} | {fmt(wr,1)} | {fmt(wv,1)} | {fmt(med([f(r['rcli_minus_levelref_rmsDb']) for r in rl]),1)} | {fmt(med([f(r['vstcorr_minus_levelref_rmsDb']) for r in rl]),1)} | {fmt(med([f(r['vstcorr_minus_rcli_rmsDb']) for r in rl]),1)} | {fmt(dc,1)} |")
W("\nLas columnas de RMS (HW, deltas contra HW) usan la referencia de nivel; se excluyen las fases `lvlfix-reduced` (captura principal con clipping; no hay referencia de nivel valida). Centroide/forma no dependen del nivel y usan la captura del manifest.")

def preset_table(title, prefix, max_idx=None):
    W(f"\n### {title}\n")
    W("RMS dBFS real por fase, formato `HW / RCLI / VSTcorr`.\n")
    W("| Toma | attack | sustain | tail |")
    W("|---|---|---|---|")
    ids = []
    for r in rows:
        if r["phase"] == "attack" and r["take_id"].startswith(prefix) and r["take_id"] not in ids:
            ids.append(r["take_id"])
    ids.sort()
    if max_idx is not None:
        ids = [i for i in ids if i.startswith(f"fix_pc_{max_idx:02d}_") or True][:max_idx]
        # explicit pc_00..pc_15 filter
        ids = [i for i in ids if any(i.startswith(f"fix_pc_{n:02d}_") for n in range(16))]
    for tid in ids:
        cells = []
        for ph in ("attack", "sustain", "tail"):
            r = next((x for x in rows if x["take_id"] == tid and x["phase"] == ph), None)
            hwv = f(r.get("levelref_rmsDbfs")) if r and r.get("levelref_rmsDbfs") not in (None, "") else (f(r["hw_rmsDbfs"]) if r else None)
            mark = "†" if (r and str(r.get("hw_level_fixed")) == "1" and str(r.get("levelref_comparable")) not in ("1", "True")) else ""
            cells.append(f"{fmt(hwv,1)}{mark} / {fmt(f(r['rcli_rmsDbfs']),1)} / {fmt(f(r['vstcorr_rmsDbfs']),1)}" if r else "—")
        W(f"| {tid.replace('fix_', '')} | " + " | ".join(cells) + " |")

W("\n## 4. Presets\n")
preset_table("4.1 Golden G01..G20", "fix_G")
preset_table("4.2 Onboard pc_00..pc_15", "fix_pc_", max_idx=16)
W("\nNota: el dataset contiene 64 tomas onboard (`fix_pc_00_long`..`fix_pc_63_long` si estan en el manifest/CSV); aqui se listan las 16 solicitadas. pc_00/02/05/07 usan CC11=32 y VST no tiene Expression: su VSTcorr sale ~+12 dB vs HW. En las tomas `lvlfix` la columna HW muestra la captura principal cuando no tiene clipping en la fase; `†` marca fase sin referencia de nivel comparable (se muestra lvlfix, nivel reducido). pc_08..63: el PRM de backup es un placeholder (`----------------`, mismo contenido); la cola HW es una cola real decreciente, pero el render SW usa ese PRM placeholder y corta a -240: esas tomas no validan paridad (ver `RESIDUAL_TRIAGE.md`). pc_03 y pc_04 comparten PRM.\n")

# ---------- isolated sweep tables ----------
W("## 5. Barridos aislados y contrato de parametros (HW / RCLI / VSTcorr)\n")

W("### 5.1 Amp ADSR (envolvente RMS, hold largo)\n")
W("| CC | Attack t90 ms (HW/RCLI/VSTc) | Decay tau ms | Sustento vs pico dB (CC=127) | Release t20 ms | Release t30 ms |")
W("|---|---|---|---|---|---|")
for cc in (64, 85, 106, 127):
    a = hw["amp"]["attack"].get(f"fix_amp_attack_{cc}", {}); b = rc["amp"]["attack"].get(f"fix_amp_attack_{cc}", {}); c = vc["amp"]["attack"].get(f"fix_amp_attack_{cc}", {})
    ad = hw["amp"]["decay"].get(f"fix_amp_decay_{cc}", {}); bd = rc["amp"]["decay"].get(f"fix_amp_decay_{cc}", {}); cd = vc["amp"]["decay"].get(f"fix_amp_decay_{cc}", {})
    ar = hw["amp"]["release"].get(f"fix_amp_release_{cc}", {}); br = rc["amp"]["release"].get(f"fix_amp_release_{cc}", {}); cr = vc["amp"]["release"].get(f"fix_amp_release_{cc}", {})
    W(f"| {cc} | {fmt(a.get('t90Ms'),0)} / {fmt(b.get('t90Ms'),0)} / {fmt(c.get('t90Ms'),0)} | {fmt(ad.get('decayTauMs'),0)} / {fmt(bd.get('decayTauMs'),0)} / {fmt(cd.get('decayTauMs'),0)} | {fmt(ad.get('sustainRelPeakDb'),1)} / {fmt(bd.get('sustainRelPeakDb'),1)} / {fmt(cd.get('sustainRelPeakDb'),1)} | {fmt(ar.get('release20Ms'),0)} / {fmt(br.get('release20Ms'),0)} / {fmt(cr.get('release20Ms'),0)} | {fmt(ar.get('release30Ms'),0)} / {fmt(br.get('release30Ms'),0)} / {fmt(cr.get('release30Ms'),0)} |")

W("\n### 5.2 Portamento (notas legato 36->48)\n")
W("| Toma | glide50 ms / glide90 ms HW | RCLI | VSTcorr |")
W("|---|---|---|---|")
for k in sorted(hw["porta"]):
    a = hw["porta"][k]; b = rc["porta"].get(k, {}); c = vc["porta"].get(k, {})
    W(f"| {k.replace('fix_porta_', '')} | {fmt(a.get('glide50Ms'),0)} / {fmt(a.get('glide90Ms'),0)} | {fmt(b.get('glide50Ms'),0)} / {fmt(b.get('glide90Ms'),0)} | {fmt(c.get('glide50Ms'),0)} / {fmt(c.get('glide90Ms'),0)} |")
W("\nTras el fix B05, RCLI aplica portamento en Mono/Poly segun CC119 y ley tau=0.17*exp(4.24*(sqrt(p/1.15)-0.504)); residual: a CC>=96 el glide inicial SW es mas lento que HW (glide50 HW ~45-130 ms vs RCLI 340-895 ms) y en Unison HW conserva glide mientras RCLI no. En estas tomas el render VST del CLI no proceso el segundo noteOn (pitch constante): no evaluable con este render; usar VST3 host.")

W("### 5.3 Pitch Env (bipolar, CC117/118 profundo/decay)\n")
W("| Toma | minCents HW / RCLI / VSTc | maxCents HW / RCLI / VSTc |")
W("|---|---|---|")
for k in sorted(hw["penv"]):
    if "depth" not in k and "decay" not in k:
        continue
    a = hw["penv"][k]; b = rc["penv"].get(k, {}); c = vc["penv"].get(k, {})
    W(f"| {k.replace('fix_penv_', '')} | {fmt(a.get('minCents'),0)} / {fmt(b.get('minCents'),0)} / {fmt(c.get('minCents'),0)} | {fmt(a.get('maxCents'),0)} / {fmt(b.get('maxCents'),0)} / {fmt(c.get('maxCents'),0)} |")

W("\n### 5.4 Filtro LPF (pendiente y H1) y HPF (polo)\n")
W("| Toma | RMS dBFS HW/RCLI/VSTc | H1 dB HW/RCLI/VSTc | Pendiente dB/oct HW/RCLI/VSTc |")
W("|---|---|---|---|")
for k in ["fix_lpfslope_saw_0_32", "fix_lpfslope_saw_0_64", "fix_lpfslope_saw_0_96", "fix_lpfslope_saw_127_48", "fix_lpfslope_saw_127_64", "fix_lpfslope_saw_127_96"]:
    a = hw["filt"]["lpf"].get(k, {}); b = rc["filt"]["lpf"].get(k, {}); c = vc["filt"]["lpf"].get(k, {})
    W(f"| {k.replace('fix_lpfslope_saw_', '')} | {fmt(a.get('rmsDbfs'),1)} / {fmt(b.get('rmsDbfs'),1)} / {fmt(c.get('rmsDbfs'),1)} | {fmt(a.get('h1Db'),1)} / {fmt(b.get('h1Db'),1)} / {fmt(c.get('h1Db'),1)} | {fmt(a.get('slopeDbOct'),1)} / {fmt(b.get('slopeDbOct'),1)} / {fmt(c.get('slopeDbOct'),1)} |")
W("\nHPF (saw C2=261.5 Hz / C1=130.8 Hz, CC79):\n")
W("| Toma | RMS dBFS HW/RCLI/VSTc | H2..H8 rel H1 dB HW | RCLI | VSTc |")
W("|---|---|---|---|---|")
for k in ["fix_hpf_pole_c2_0", "fix_hpf_pole_c2_64", "fix_hpf_pole_c2_127", "fix_hpf_pole_c1_0", "fix_hpf_pole_c1_64", "fix_hpf_pole_c1_127"]:
    a = hw["filt"]["hpf"].get(k, {}); b = rc["filt"]["hpf"].get(k, {}); c = vc["filt"]["hpf"].get(k, {})
    def hs(d):
        return ",".join(f"{x:.1f}" for x in d.get("h1toH8Db", [])[1:8])
    W(f"| {k.replace('fix_hpf_pole_', '')} | {fmt(a.get('rmsDbfs'),1)} / {fmt(b.get('rmsDbfs'),1)} / {fmt(c.get('rmsDbfs'),1)} | {hs(a)} | {hs(b)} | {hs(c)} |")

W("\n### 5.5 Keytrack, Self-osc y LFO\n")
W("| Toma | HW f0 Hz | RCLI f0 Hz | VSTc f0 Hz |")
W("|---|---:|---:|---:|")
for k in sorted(hw["keytrack"]):
    if not k.startswith("fix_keytrack_sos_"):
        continue
    a = hw["keytrack"][k]; b = rc["keytrack"].get(k, {}); c = vc["keytrack"].get(k, {})
    W(f"| {k.replace('fix_keytrack_', '')} | {fmt(a.get('f0Hz'),1)} | {fmt(b.get('f0Hz'),1)} | {fmt(c.get('f0Hz'),1)} |")
W("")
W("| LFO Rate CC | HW Hz | RCLI Hz | VSTc Hz |")
W("|---|---:|---:|---:|")
for k in sorted(hw["lfo"]["rate"], key=lambda x: int(x.split("_")[-1])):
    a = hw["lfo"]["rate"][k]; b = rc["lfo"]["rate"].get(k, {}); c = vc["lfo"]["rate"].get(k, {})
    W(f"| {k.split('_')[-1]} | {fmt(a.get('modRateHz'),2)} | {fmt(b.get('modRateHz'),2)} | {fmt(c.get('modRateHz'),2)} |")
W("")
W("| LFO Depth CC | Pitch range cents HW/RCLI/VSTc | Filter centroide p05-p95 Hz HW/RCLI/VSTc | Amp env min..max dB HW/RCLI/VSTc |")
W("|---|---|---|---|")
for cc in (0, 32, 64, 96, 127):
    ap = hw["lfo"]["pitch"].get(f"fix_lfo_pitch_{cc}", {}); bp = rc["lfo"]["pitch"].get(f"fix_lfo_pitch_{cc}", {}); cp = vc["lfo"]["pitch"].get(f"fix_lfo_pitch_{cc}", {})
    af = hw["lfo"]["filter"].get(f"fix_lfo_filter_{cc}", {}); bf = rc["lfo"]["filter"].get(f"fix_lfo_filter_{cc}", {}); cf = vc["lfo"]["filter"].get(f"fix_lfo_filter_{cc}", {})
    aa = hw["lfo"]["amp"].get(f"fix_lfo_amp_{cc}", {}); ba = rc["lfo"]["amp"].get(f"fix_lfo_amp_{cc}", {}); ca = vc["lfo"]["amp"].get(f"fix_lfo_amp_{cc}", {})
    W(f"| {cc} | {fmt(ap.get('rangeCents'),0)} / {fmt(bp.get('rangeCents'),0)} / {fmt(cp.get('rangeCents'),0)} | {fmt(af.get('cenP05'),0)}-{fmt(af.get('cenP95'),0)} / {fmt(bf.get('cenP05'),0)}-{fmt(bf.get('cenP95'),0)} / {fmt(cf.get('cenP05'),0)}-{fmt(cf.get('cenP95'),0)} | {fmt(aa.get('envMinDbfs'),1)}..{fmt(aa.get('envMaxDbfs'),1)} / {fmt(ba.get('envMinDbfs'),1)}..{fmt(ba.get('envMaxDbfs'),1)} / {fmt(ca.get('envMinDbfs'),1)}..{fmt(ca.get('envMaxDbfs'),1)} |")

W("\n### 5.6 Osciladores (sub, color, xmod, noise, waves)\n")
W("| Toma | HW rms / cen / f0 | RCLI rms / cen / f0 | VSTc rms / cen / f0 |")
W("|---|---|---|---|")
for k in ["fix_sub_1oct", "fix_sub_2oct"]:
    a = hw["osc"]["sub"].get(k, {}); b = rc["osc"]["sub"].get(k, {}); c = vc["osc"]["sub"].get(k, {})
    W(f"| {k.replace('fix_', '')} | {fmt(a.get('rmsDbfs'),1)} / {fmt(a.get('centroidHz'),0)} / {fmt(a.get('f0_2Db') or a.get('f0_4Db'),1)} | {fmt(b.get('rmsDbfs'),1)} / {fmt(b.get('centroidHz'),0)} / {fmt(b.get('f0_2Db') or b.get('f0_4Db'),1)} | {fmt(c.get('rmsDbfs'),1)} / {fmt(c.get('centroidHz'),0)} / {fmt(c.get('f0_2Db') or c.get('f0_4Db'),1)} |")
for k in sorted(hw["osc"]["color"]):
    if "supersaw_" not in k and "supertri_" not in k:
        continue
    if k.split("_")[-1] not in ("0", "32", "64", "80", "96", "112", "127"):
        continue
    a = hw["osc"]["color"].get(k, {}); b = rc["osc"]["color"].get(k, {}); c = vc["osc"]["color"].get(k, {})
    W(f"| {k.replace('fix_color_', '')} spread c | {fmt(a.get('spreadCentsStd'),1)} / side {fmt(a.get('sideDbfs'),0)} | {fmt(b.get('spreadCentsStd'),1)} / side {fmt(b.get('sideDbfs'),0)} | {fmt(c.get('spreadCentsStd'),1)} / side {fmt(c.get('sideDbfs'),0)} |")
for k in ["fix_xmod_osc2mute_0", "fix_xmod_osc2mute_32", "fix_xmod_osc2mute_64", "fix_xmod_osc2mute_96", "fix_xmod_osc2mute_127", "fix_xmod_osc2on_127"]:
    a = hw["osc"]["xmod"].get(k, {}); b = rc["osc"]["xmod"].get(k, {}); c = vc["osc"]["xmod"].get(k, {})
    W(f"| {k.replace('fix_', '')} | {fmt(a.get('rmsDbfs'),1)} / {fmt(a.get('centroidHz'),0)} / {fmt(a.get('f0Hz'),1)} | {fmt(b.get('rmsDbfs'),1)} / {fmt(b.get('centroidHz'),0)} / {fmt(b.get('f0Hz'),1)} | {fmt(c.get('rmsDbfs'),1)} / {fmt(c.get('centroidHz'),0)} / {fmt(c.get('f0Hz'),1)} |")
for k in ["fix_noise_white", "fix_noise_pink", "fix_noise_level_32", "fix_noise_level_64", "fix_noise_level_96", "fix_noise_level_127"]:
    a = hw["osc"]["noise"].get(k, {}); b = rc["osc"]["noise"].get(k, {}); c = vc["osc"]["noise"].get(k, {})
    W(f"| {k.replace('fix_', '')} | {fmt(a.get('rmsDbfs'),1)} / pend {fmt(a.get('slopeDbOct'),2)} / — | {fmt(b.get('rmsDbfs'),1)} / pend {fmt(b.get('slopeDbOct'),2)} / — | {fmt(c.get('rmsDbfs'),1)} / pend {fmt(c.get('slopeDbOct'),2)} / — |")
for k in ["fix_osc1_std_wave_0", "fix_osc1_std_wave_25", "fix_osc1_std_wave_51", "fix_osc1_std_wave_76", "fix_osc1_std_wave_102", "fix_osc1_std_wave_127", "fix_osc1_ext_wave_127", "fix_osc1_std_wave_127"]:
    a = hw["osc"]["ext_wave"].get(k, {}); b = rc["osc"]["ext_wave"].get(k, {}); c = vc["osc"]["ext_wave"].get(k, {})
    W(f"| {k.replace('fix_osc1_', '')} | {fmt(a.get('rmsDbfs'),1)} / {fmt(a.get('centroidHz'),0)} / {fmt(a.get('f0Hz'),1)} | {fmt(b.get('rmsDbfs'),1)} / {fmt(b.get('centroidHz'),0)} / {fmt(b.get('f0Hz'),1)} | {fmt(c.get('rmsDbfs'),1)} / {fmt(c.get('centroidHz'),0)} / {fmt(c.get('f0Hz'),1)} |")
W("\nPWM: duty por fraccion positiva (senal AC) HW 0.4997 (CC0) -> 0.9286 (CC127); RCLI 0.5027 -> 0.9481; VSTc 0.5021 -> 0.9482. Coincide; el valor medio ~0.50 en HW es por eliminacion de DC. No hay bug PWM relevante.\n")

W("### 5.7 FX: Delay, Reverb, Tone, Crusher\n")
W("Delay level (cola tras noteOff):\n")
W("| CC | tail rms dBFS HW/RCLI/VSTc | tail side dBFS HW/RCLI/VSTc | width HW/RCLI/VSTc |")
W("|---|---|---|---|")
for k in sorted(hw["fx"]["delay_level"], key=lambda x: int(x.split("_")[-1])):
    a = hw["fx"]["delay_level"][k]; b = rc["fx"]["delay_level"].get(k, {}); c = vc["fx"]["delay_level"].get(k, {})
    cc = k.split("_")[-1]
    W(f"| {cc} | {fmt(a.get('tailRmsDbfs'),1)} / {fmt(b.get('tailRmsDbfs'),1)} / {fmt(c.get('tailRmsDbfs'),1)} | {fmt(a.get('tailSideDbfs'),1)} / {fmt(b.get('tailSideDbfs'),1)} / {fmt(c.get('tailSideDbfs'),1)} | {fmt(a.get('tailWidth'),2)} / {fmt(b.get('tailWidth'),2)} / {fmt(c.get('tailWidth'),2)} |")
W("\nReverb:\n")
W("| CC | tail rms dBFS HW/RCLI/VSTc | RT60 s HW/RCLI/VSTc | tail side dBFS HW/RCLI/VSTc | width HW/RCLI/VSTc |")
W("|---|---|---|---|---|")
for k in sorted(hw["fx"]["reverb"], key=lambda x: int(x.split("_")[-1]) if x.split("_")[-1].isdigit() else 999):
    a = hw["fx"]["reverb"][k]; b = rc["fx"]["reverb"].get(k, {}); c = vc["fx"]["reverb"].get(k, {})
    cc = k.split("_")[-1]
    W(f"| {cc} | {fmt(a.get('tailRmsDbfs'),1)} / {fmt(b.get('tailRmsDbfs'),1)} / {fmt(c.get('tailRmsDbfs'),1)} | {fmt(a.get('rt60EstSec'),2)} / {fmt(b.get('rt60EstSec'),2)} / {fmt(c.get('rt60EstSec'),2)} | {fmt(a.get('tailSideDbfs'),1)} / {fmt(b.get('tailSideDbfs'),1)} / {fmt(c.get('tailSideDbfs'),1)} | {fmt(a.get('tailWidth'),2)} / {fmt(b.get('tailWidth'),2)} / {fmt(c.get('tailWidth'),2)} |")
W("\nTone (ruido; pendiente por octava) y Crusher:\n")
W("| CC | Tone pendiente dB/oct HW/RCLI/VSTc | Crusher crest dB HW princ / HW lvlfix / RCLI / VSTc | Crusher RMS dBFS HW princ / RCLI / VSTc | Crusher HF>4k dB HW lvlfix/RCLI/VSTc |")
W("|---|---|---|---|---|")
for cc in (0, 16, 32, 48, 64, 80, 96, 112, 127):
    at = hw["tone_crush"]["tone"].get(f"fix_tone_{cc}", {}); bt = rc["tone_crush"]["tone"].get(f"fix_tone_{cc}", {}); ct = vc["tone_crush"]["tone"].get(f"fix_tone_{cc}", {})
    ac = hw["tone_crush"]["crusher"].get(f"fix_crusher_{cc}", {}); bc = rc["tone_crush"]["crusher"].get(f"fix_crusher_{cc}", {}); cvc = vc["tone_crush"]["crusher"].get(f"fix_crusher_{cc}", {})
    crest_main = ac.get("crestDbMain", ac.get("crestDb"))
    crest_lvl = ac.get("crestDb") if ac.get("lvlfixReduced") else None
    rms_main = ac.get("rmsDbfsMain", ac.get("rmsDbfs"))
    W(f"| {cc} | {fmt(at.get('slopeDbOct'),2)} / {fmt(bt.get('slopeDbOct'),2)} / {fmt(ct.get('slopeDbOct'),2)} | {fmt(crest_main,1)} / {fmt(crest_lvl,1)} / {fmt(bc.get('crestDb'),1)} / {fmt(cvc.get('crestDb'),1)} | {fmt(rms_main,1)} / {fmt(bc.get('rmsDbfs'),1)} / {fmt(cvc.get('rmsDbfs'),1)} | {fmt(ac.get('hfAbove4kDb'),1)} / {fmt(bc.get('hfAbove4kDb'),1)} / {fmt(cvc.get('hfAbove4kDb'),1)} |")
W("\nCrusher: `HW lvlfix` es la captura de nivel reducido (manifest); `HW princ` es la captura principal (nivel nominal). Nivel y crest del crusher se comparan contra la principal: tras la calibracion por CC (curvas de ganancia y realce de picos en `Sys1mAmpFx.h`), RCLI/VSTc coinciden con `HW princ` (RMS -13.51..-11.76 dBFS; crest 11.49..13.14 dB; error <=0.14 dB en ventana 0.2..0.6 s y acorde en esta tabla). `HW lvlfix` es la misma salida HW sin limitar (crest 14.35..14.94 dB, picos +1.2..+2.7 dBFS equivalentes a nivel nominal): el render SW lleva techo a ~-0.26 dBFS que reproduce el limitador de la captura principal, y su forma interna sin techo iguala el crest de lvlfix (±0.01 dB). Ver `REVERB_LFOAMP_CRUSHER_LAWS.md` 3.3.")

W("\n## 6. VST3 live vs RenderCli (misma fuente)\n")
W("RenderCli y VST3 se recompilaron desde la misma fuente viva; B01 corregido en el wrapper. La mediana VST - RCLI es ~0.0 dB en attack/sustain/tail. No hay compensaciones artificiales.\n")
W("## 7. Limitaciones\n")
W("- Tomas `lvlfix` recapturadas a nivel reducido (22 tomas, manifest `levelFixed`; misma receta, nivel ~4..21 dB bajo la principal). Su RMS/pico no es referencia de nivel: en el CSV, `level_ref`/`*_minus_levelref_rmsDb` dan la comparacion contra la principal cuando no tiene clipping; si la principal tiene clipping la fase queda como `lvlfix-reduced` (no comparable) y se excluye de medianas de nivel.")
W("- `fix_penv_decay_64` y varias tomas `penv` tienen artefactos de deteccion de tono al inicio.")
W("- CC11 Expression: VST3 no expone parametro Expression; pc_00/02/05/07 con CC11=32 salen ~+12 dB en VST.")
W("- Tomas `pc_08..63`: PRM de backup placeholder; cola HW real decreciente (-18..-27 dB/s) frente a SW -240. No evaluables hasta tener el PRM real; ver `RESIDUAL_TRIAGE.md`.")
(REP / "VST_PARITY_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("wrote", REP / "VST_PARITY_REPORT.md", "lines", len(L))
print("ab_listen pairs:", len(PAIRS))
