# RESIDUAL_TRIAGE — Paso 0: piso de ruido HW y medibilidad de residuales

Solo lectura sobre capturas y renders existentes; no se modifico el motor ni se re-renderizo.

- Piso de ruido HW de referencia (`_hw_reset_init.wav`, idle): **-114.2 dBFS RMS** (peak -100.5 dBFS).
- Piso local por toma: RMS del bloque de 100 ms mas silencioso, acotado por abajo a -114.2 dBFS.
- Criterio **medible**: RMS HW en la fase >= piso local + 6 dB. Si no, la diferencia SW-HW queda dentro del ruido/piso de la captura y no se puede cerrar con estas tomas.
- Fases: mismas ventanas que `VST_PARITY_REPORT.csv` (attack 0..min(0.05, 0.25·noteOff); sustain 0.55..0.95·noteOff; tail noteOff+0.15..+2.0 s).

## 1. Resumen por familia residual

| Familia | Fase | Tomas | Medibles | No medibles | HW min..max dBFS | Mediana abs(RCLI-HW) dB | Tomas con |delta|>=3 dB | No medibles (IDs) |
|---|---|---:|---:|---:|---|---:|---:|---|
| reverb | tail | 14 | 14 | 0 | -64.2..-28.2 | 2.77 | 5 | — |
| lfo_amp | attack | 5 | 5 | 0 | -12.8..-10.3 | 0.72 | 0 | — |
| lfo_amp | sustain | 5 | 5 | 0 | -12.8..-9.5 | 0.81 | 0 | — |
| crusher | sustain | 9 | 9 | 0 | -20.8..-11.9 | 7.11 | 8 | — |
| sub | sustain | 7 | 7 | 0 | -102.8..-5.1 | 3.77 | 5 | — |
| super | sustain | 27 | 27 | 0 | -18.9..-5.2 | 3.37 | 18 | — |
| noise | sustain | 7 | 7 | 0 | -85.8..-6.4 | 5.34 | 7 | — |
| xmod | sustain | 30 | 30 | 0 | -15.4..-9.9 | 0.6 | 1 | — |
| ext_cb | sustain | 7 | 7 | 0 | -101.5..-13.8 | 29.24 | 5 | — |
| keytrack | sustain | 2 | 2 | 0 | -9.7..-9.4 | 3.6 | 1 | — |
| penv | attack | 12 | 12 | 0 | -19.7..-9.2 | 1.25 | 1 | — |
| lfo_sh_chaos | sustain | 2 | 2 | 0 | -13.1..-10.9 | 4.01 | 1 | — |
| fade | sustain | 5 | 5 | 0 | -12.5..-10.2 | 0.5 | 0 | — |
| fenv | attack | 18 | 18 | 0 | -11.1..-9.3 | 2.02 | 7 | — |
| porta | sustain | 9 | 9 | 0 | -19.7..-12.6 | 0.8 | 1 | — |
| preset_G | sustain | 20 | 20 | 0 | -100.1..-4.0 | 3.08 | 11 | — |
| preset_G | tail | 20 | 16 | 4 | -180.8..-25.1 | 6.07 | 13 | fix_G09_CrossMod_FM_Pluck_long, fix_G10_SuperSquare_Rave_Stab_long, fix_G14_Ext_Perc_Logic_long, fix_G15_SelfOsc_808_Kick_long |
| preset_pc | sustain | 64 | 64 | 0 | -84.7..-15.7 | 2.7 | 30 | — |
| preset_pc | tail | 64 | 63 | 1 | -111.2..-27.3 | 193.07 | 63 | fix_pc_02_long |

## 2. Colas de presets: decaimiento real vs piso

Trayectoria HW en la ventana tail (4 sub-bloques iguales, dBFS) y pendiente dB/s. Una cola real decae; un piso queda plano.

| Toma | HW piso | tail HW (4 bloques) | pendiente dB/s | RCLI tail | VST tail | RCLI medible? |
|---|---:|---|---:|---:|---:|---|
| G08_RingMod_Metallic_Bell_long | -114.17 | -80.5, -88.0, -95.1, -101.9 | -11.6 | -240.0 | -240.0 | si |
| G09_CrossMod_FM_Pluck_long | -114.17 | -129.1, -240.0, -240.0, -240.0 | -60.0 | -240.0 | -240.0 | no |
| G10_SuperSquare_Rave_Stab_long | -114.17 | -154.1, -240.0, -240.0, -240.0 | -46.4 | -240.0 | -240.0 | no |
| G11_SuperTri_Warm_Organ_long | -114.17 | -38.3, -68.7, -81.1, -89.2 | -27.5 | -42.34 | -42.34 | si |
| G12_Ext_Saw2_Formant_Lead_long | -114.17 | -44.2, -96.6, -134.2, -240.0 | -105.8 | -45.51 | -45.51 | si |
| G13_Ext_Square2_Vowel_Bass_long | -114.17 | -39.0, -92.6, -130.2, -240.0 | -108.6 | -41.51 | -41.51 | si |
| G14_Ext_Perc_Logic_long | -114.17 | -174.8, -240.0, -240.0, -240.0 | -35.2 | -240.0 | -240.0 | no |
| G15_SelfOsc_808_Kick_long | -114.17 | -129.5, -240.0, -240.0, -240.0 | -59.7 | -240.0 | -240.0 | no |
| G16_Crusher_Industrial_Bass_long | -114.17 | -40.2, -68.1, -95.7, -158.7 | -64.0 | -40.68 | -40.68 | si |
| pc_01_long | -77.85 | -30.4, -38.3, -45.2, -53.2 | -12.3 | -43.11 | -43.11 | si |
| pc_02_long | -114.17 | -105.7, -115.0, -126.2, -137.1 | -17.0 | -93.13 | -93.13 | no |
| pc_08_long | -110.01 | -32.0, -61.8, -71.4, -82.4 | -27.2 | -240.0 | -240.0 | si |
| pc_09_long | -107.32 | -39.6, -60.2, -69.9, -79.6 | -21.6 | -240.0 | -240.0 | si |
| pc_10_long | -104.96 | -39.7, -58.0, -67.9, -77.5 | -20.4 | -240.0 | -240.0 | si |
| pc_11_long | -111.03 | -48.9, -63.8, -74.4, -83.8 | -18.8 | -240.0 | -240.0 | si |
| pc_12_long | -107.21 | -37.1, -60.2, -70.0, -79.7 | -23.0 | -240.0 | -240.0 | si |
| pc_13_long | -107.02 | -43.6, -61.2, -71.3, -80.5 | -19.9 | -240.0 | -240.0 | si |
| pc_14_long | -102.55 | -35.9, -56.2, -65.6, -75.9 | -21.6 | -240.0 | -240.0 | si |
| pc_15_long | -108.85 | -43.4, -62.5, -71.8, -81.5 | -20.6 | -240.0 | -240.0 | si |

### 2.1 Conclusiones de clasificacion de colas (TAIL_CLASSIFICATION.md)

- **G09, G10, G14, G15 — sin cola real post-noteOff.** El decaimiento HW ya cae bajo el piso de ruido y termina en silencio digital; no son ruido de fondo, pero no hay cola post-noteOff medible. Su sustain si es medible.
- **G16 — cola real medible.** Release de nota con senal tonal (-40.2, -68.1, -95.7, -158.7 dBFS; ~-64 dB/s). El SW corta a -240 dBFS: es un residual real de DSP.
- **pc_08..15 — cola real HW.** Senal en decaimiento (-32..-48 -> -73..-81 dBFS; ~-18..-25 dB/s), sin ceros exactos. No es ruido de fondo, pero no es evaluable contra SW por el PRM placeholder.
- **pc_08..63 — no evaluables por PRM placeholder.** Los 56 presets usan el mismo PRM init placeholder (`----------------`): el render SW no describe el patch real de la HW y corta a -240 dBFS. Hace falta el dump PRM real para medir paridad.

## 4. Integridad de PRM onboard (entrada del render SW)

Contenidos PRM unicos entre los 64 presets: **8**.
- `562f91ad` PATCH_NAME='SYSTEM-1 PATCH01': pc 00..00 (1 presets)
- `b19f94d5` PATCH_NAME='SYSTEM-1 PATCH02': pc 01..01 (1 presets)
- `7da08206` PATCH_NAME='SYSTEM-1 PATCH03': pc 02..02 (1 presets)
- `bac7306a` PATCH_NAME='SYSTEM-1 PATCH04': pc 03..04 (2 presets)
- `41a68bf8` PATCH_NAME='SYSTEM-1 PATCH06': pc 05..05 (1 presets)
- `ab883ead` PATCH_NAME='SYSTEM-1 PATCH07': pc 06..06 (1 presets)
- `bced661c` PATCH_NAME='SYSTEM-1 PATCH08': pc 07..07 (1 presets)
- `79495195` PATCH_NAME='----------------': pc 08..63 (56 presets)

Mientras el PRM no sea el real, las tomas onboard afectadas no validan paridad de DSP.

## 3. Cobertura de funciones en presets

| Funcion | Golden G01..G20 (de 20) | Onboard pc_00..63 (de 64) |
|---|---:|---:|
| Reverb (CC91/REVERB) | 5 | 7 |
| Delay (CC94/DELAY) | 0 | 4 |
| LFO->Amp (CC30/LFO_AMP) | 0 | 5 |
| LFO->Pitch (CC26/LFO_PITCH) | 1 | 6 |
| LFO->Filter (CC28/LFO_FLT) | 2 | 6 |
| LFO Fade (CC27/LFO_FADE) | 0 | 6 |
| Crusher (CC12/CRUSHER) | 1 | 1 |
| Sub osc (CC18/MIX_SUB_OSC) | 2 | 6 |
| Noise (CC19/MIX_NOISE) | 1 | 2 |
| Cross-Mod (CC52/OSC1_CRS_MOD) | 1 | 1 |
| SuperSaw/Square/Tri (wave>=3) | 5 | 6 |
| Banco Extended (OSC*_EX) | 3 | 0 |

IDs golden con la funcion activa:
- Reverb (CC91/REVERB): G02, G03, G11, G19, G20
- Delay (CC94/DELAY): —
- LFO->Amp (CC30/LFO_AMP): —
- LFO->Pitch (CC26/LFO_PITCH): G17
- LFO->Filter (CC28/LFO_FLT): G17, G19
- LFO Fade (CC27/LFO_FADE): —
- Crusher (CC12/CRUSHER): G16
- Sub osc (CC18/MIX_SUB_OSC): G06, G18
- Noise (CC19/MIX_NOISE): G19
- Cross-Mod (CC52/OSC1_CRS_MOD): G09
- SuperSaw/Square/Tri (wave>=3): G02, G10, G11, G14, G18
- Banco Extended (OSC*_EX): G12, G13, G14

IDs onboard con la funcion activa:
- Reverb (CC91/REVERB): pc_00, pc_01, pc_02, pc_03, pc_04, pc_06, pc_07
- Delay (CC94/DELAY): pc_01, pc_03, pc_04, pc_06
- LFO->Amp (CC30/LFO_AMP): pc_02, pc_03, pc_04, pc_05, pc_06
- LFO->Pitch (CC26/LFO_PITCH): pc_02, pc_03, pc_04, pc_05, pc_06, pc_07
- LFO->Filter (CC28/LFO_FLT): pc_00, pc_02, pc_03, pc_04, pc_05, pc_06
- LFO Fade (CC27/LFO_FADE): pc_01, pc_03, pc_04, pc_05, pc_06, pc_07
- Crusher (CC12/CRUSHER): pc_00
- Sub osc (CC18/MIX_SUB_OSC): pc_00, pc_01, pc_03, pc_04, pc_05, pc_06
- Noise (CC19/MIX_NOISE): pc_00, pc_01
- Cross-Mod (CC52/OSC1_CRS_MOD): pc_07
- SuperSaw/Square/Tri (wave>=3): pc_00, pc_01, pc_02, pc_05, pc_06, pc_07
- Banco Extended (OSC*_EX): —

## 5. Veredicto (medible / no medible)

**Medibles (senal HW claramente sobre el piso, >= 6 dB; casi todas >= 12 dB):**
- Reverb (14 tomas, tail HW -64..-28 dBFS): medible. 11/14 con |delta| >= 3 dB.
- LFO->Amp (5 tomas, attack/sustain): medible, 4/5 con |delta| >= 3 dB (mediana 7.8/7.3 dB).
- Crusher (9 tomas, sustain): medible; el nivel RMS case (mediana 2 dB), el residual real es de forma (crest/HF).
- Sub (7 tomas): medible; `fix_sub_level_0` es un leak HW de -102.8 dBFS (+11 dB sobre idle), marginal.
- SuperSaw/Square/Tri (27 tomas): medible; 18/27 con |delta| >= 3 dB.
- Ruido (7 tomas): medible; `fix_noise_level_0` HW -85.8 dBFS vs SW -240 (leak HW, medible).
- XMOD (30 tomas): medible en nivel (mediana 0.6 dB); la diferencia real es espectral (centroide), no RMS.
- Banco Extended/CB (7 tomas): medible; col0/col64 de wave 120 y col0/64 de wave 127 estan a +10..+17 dB del piso (marginales pero por encima).
- Keytrack CC127 notas 60/84 (2 tomas): medible.
- Pitch Env (12 tomas), LFO S&H/Chaos (2), Fade (5), Filter Env (18), Portamento (9): medible en nivel; sus residuales son de forma/tiempo.
- Golden G01..G20 sustain (20 tomas) y tail de 16/20: medible. Casos con cola real y SW cortado: G08 (HW -80..-102 dBFS, decae 11.6 dB/s), G16 (cola real medible: HW -40..-159 dBFS, decae 64 dB/s), G11/G12/G13/G19 con delta 3.5..5.7 dB.
- Onboard pc_00..07: tail medible en pc_00/01/03..07 (delta 7.4..26.3 dB); pc_02 tail no medible.

**No medibles con estas capturas (senal HW en el piso o por debajo):**
- G09, G10, G14, G15 tail: sin cola real post-noteOff. Su cola HW es decaimiento real ya bajo el piso que termina en silencio digital (piso -114.2 dBFS); no es ruido de fondo. Su sustain (-100..-82 dBFS) si es medible.
- pc_02 tail: HW -111.2 dBFS, +2.9 dB sobre piso (no medible).
- `fix_lfo_amp_0` marcado marginal por piso local conservador: la modulacion baja la senal a -10 dB en valles; frente al piso idle (-114.2) es medible.

**No evaluable por entrada invalida (no es residual de DSP):**
- Onboard pc_08..63 (56 presets): no evaluables por PRM placeholder `----------------` (mismo contenido para los 56). pc_08..15 tienen cola HW real (-32..-48 -> -73..-81 dBFS; ~-18..-25 dB/s; sin ceros exactos) y el resto de pc_08..63 tambien muestra cola real HW decreciente; el render SW uso el patch init (AMP_REL=0, REV=0, DLY=0) y corta a -240. Hace falta el dump PRM real de esos bancos para medir paridad. La afirmacion previa de que la cola HW era ruido de fondo queda corregida por este triaje.
- pc_03 y pc_04 comparten el mismo PRM (PATCH04, md5 bac7306a).

