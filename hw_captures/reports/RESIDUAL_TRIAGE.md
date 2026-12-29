# RESIDUAL_TRIAGE — Paso 0: piso de ruido HW y medibilidad de residuales

Solo lectura sobre capturas y renders existentes; no se modifico el motor ni se re-renderizo.

- Piso de ruido HW de referencia (`_hw_reset_init.wav`, idle): **-114.2 dBFS RMS** (peak -100.5 dBFS).
- Piso local por toma: RMS del bloque de 100 ms mas silencioso, acotado por abajo a -114.2 dBFS.
- Criterio **medible**: RMS HW en la fase >= piso local + 6 dB. Si no, la diferencia SW-HW queda dentro del ruido/piso de la captura y no se puede cerrar con estas tomas.
- Fases: mismas ventanas que `VST_PARITY_REPORT.csv` (attack 0..min(0.05, 0.25·noteOff); sustain 0.55..0.95·noteOff; tail noteOff+0.15..+2.0 s).
- **Capturas lvlfix (nivel reducido)**: 22 tomas se recapturaron con ganancia menor (manifest `levelFixed`; misma receta MIDI/PRM, nivel grabado ~4..21 dB por debajo de la principal). Para metricas de nivel se usa la captura principal cuando no tiene muestras a full-scale en la fase (`levelRef=main`); si la principal tiene clipping en la fase se mantiene lvlfix y la comparacion de nivel se marca no comparable (`levelRef=lvlfix-reduced`, excluida de medianas y de |delta|>=3). Crest/forma siguen usando la captura del manifest. Ver 1.2.

## 1. Resumen por familia residual

| Familia | Fase | Tomas | Medibles | No medibles | HW min..max dBFS | Mediana abs(RCLI-HW) dB | Tomas con |delta|>=3 dB | lvlfix nivel no comp. | No medibles (IDs) |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| reverb | tail | 14 | 14 | 0 | -64.2..-28.2 | 2.77 | 5 | — | — |
| lfo_amp | attack | 5 | 5 | 0 | -12.8..-10.3 | 0.72 | 0 | — | — |
| lfo_amp | sustain | 5 | 5 | 0 | -12.8..-9.5 | 0.81 | 0 | — | — |
| crusher | sustain | 9 | 9 | 0 | -13.5..-11.8 | 0.03 | 0 | — | — |
| sub | sustain | 7 | 7 | 0 | -102.8..-5.1 | 3.77 | 5 | — | — |
| super | sustain | 27 | 27 | 0 | -18.9..-5.2 | 3.37 | 18 | — | — |
| noise | sustain | 7 | 7 | 0 | -85.8..-6.4 | 5.34 | 7 | — | — |
| xmod | sustain | 30 | 30 | 0 | -15.4..-9.9 | 0.6 | 1 | — | — |
| ext_cb | sustain | 7 | 7 | 0 | -101.5..-13.8 | 29.24 | 5 | — | — |
| keytrack | sustain | 2 | 2 | 0 | -9.7..-9.4 | 3.6 | 1 | — | — |
| penv | attack | 12 | 12 | 0 | -19.7..-6.8 | 3.22 | 6 | 1 | — |
| lfo_sh_chaos | sustain | 2 | 2 | 0 | -13.1..-10.9 | 4.01 | 1 | — | — |
| fade | sustain | 5 | 5 | 0 | -12.5..-10.2 | 0.5 | 0 | — | — |
| fenv | attack | 18 | 18 | 0 | -11.1..-9.3 | 2.02 | 7 | — | — |
| porta | sustain | 9 | 9 | 0 | -13.2..-12.6 | 0.8 | 2 | — | — |
| preset_G | sustain | 20 | 20 | 0 | -100.1..-4.0 | 2.71 | 10 | — | — |
| preset_G | tail | 20 | 16 | 4 | -180.8..-25.1 | 6.63 | 13 | — | fix_G09_CrossMod_FM_Pluck_long, fix_G10_SuperSquare_Rave_Stab_long, fix_G14_Ext_Perc_Logic_long, fix_G15_SelfOsc_808_Kick_long |
| preset_pc | sustain | 64 | 64 | 0 | -63.3..-15.7 | 2.67 | 28 | 1 | — |
| preset_pc | tail | 64 | 64 | 0 | -89.6..-27.3 | 193.03 | 63 | — | — |

Mediana abs(RCLI-HW) y |delta|>=3 se calculan solo con filas `levelComparable` (referencia de nivel valida; ver 1.2). `lvlfix nivel no comp.` = fases donde la captura principal tiene clipping y la unica HW es lvlfix (nivel reducido).

### 1.1 Crusher: captura principal vs lvlfix (nivel reducido) y estado del objetivo de crest

El manifest remapea `fix_crusher_16..127` a `lvlfix/` (captura HW a nivel reducido, ~6-9 dB por debajo de la principal); `fix_crusher_0` usa la captura principal. La captura principal del crusher no tiene clipping en ninguna fase, asi que la fila `crusher` de la tabla 1 ya compara el nivel contra la principal (`levelRef=main`) y no esta sesgada por el nivel reducido de lvlfix. Comparacion separada contra ambas referencias (misma ventana sustain de este informe; el SW es el mismo render en ambos casos):

| Toma | HW principal RMS / pico / crest | SW RMS / pico / crest | HW lvlfix RMS / pico / crest | dRMS SW-princ | dRMS SW-lvlfix | dCrest SW-princ | dCrest SW-lvlfix |
|---|---|---|---|---:|---:|---:|---:|
| crusher_0 | -11.92 / -7.18 / 4.74 | -12.27 / -7.57 / 4.7 | — | -0.35 | — | -0.04 | — |
| crusher_16 | -13.2 / -0.27 / 12.93 | -13.2 / -0.26 / 12.94 | -19.24 / -4.72 / 14.52 | +0.00 | +6.04 | +0.01 | -1.58 |
| crusher_32 | -12.93 / -0.25 / 12.68 | -12.91 / -0.26 / 12.65 | -20.26 / -5.41 / 14.85 | +0.02 | +7.35 | -0.03 | -2.20 |
| crusher_48 | -13.46 / -0.32 / 13.15 | -13.44 / -0.26 / 13.17 | -19.99 / -5.1 / 14.89 | +0.02 | +6.55 | +0.02 | -1.72 |
| crusher_64 | -12.24 / -0.25 / 11.99 | -12.25 / -0.26 / 11.99 | -20.71 / -6.25 / 14.46 | -0.01 | +8.46 | +0.00 | -2.47 |
| crusher_80 | -13.17 / -0.29 / 12.88 | -13.19 / -0.26 / 12.93 | -19.27 / -4.93 / 14.34 | -0.02 | +6.08 | +0.05 | -1.41 |
| crusher_96 | -12.99 / -0.26 / 12.73 | -12.92 / -0.26 / 12.66 | -20.7 / -6.41 / 14.29 | +0.07 | +7.78 | -0.07 | -1.63 |
| crusher_112 | -13.54 / -0.42 / 13.12 | -13.48 / -0.26 / 13.21 | -19.86 / -5.21 / 14.65 | +0.06 | +6.38 | +0.09 | -1.44 |
| crusher_127 | -11.84 / -0.27 / 11.57 | -11.68 / -0.26 / 11.42 | -20.79 / -6.49 / 14.31 | +0.16 | +9.11 | -0.15 | -2.89 |
| G16_Crusher_Industrial_Bass_long | -19.78 / -6.13 / 13.66 | -19.54 / -5.81 / 13.73 | — | +0.24 | — | +0.07 | — |

**Veredicto crusher:**

- **Nivel**: contra la captura principal, SW-HW = -0.35..+0.16 dB (coincide en la mayoria; mayor desvio 0.35 dB). Contra lvlfix, SW-HW = +6.04..+9.11 dB: es el nivel reducido de la captura lvlfix, no un error de nivel del DSP. No comparar el nivel SW contra lvlfix sin corregir ese offset.
- **Crest (cumplido vs captura principal)**: CC16..127 contra la captura principal, SW-HW = -0.15..+0.09 dB. Contra lvlfix, SW-HW = -2.89..-1.41 dB: la captura principal esta limitada a ~-0.25 dBFS y lvlfix muestra la misma salida HW sin limitar (crest ~14.5 dB, picos equivalentes +1.2..+2.7 dBFS a nivel nominal). El render SW lleva techo a ~-0.26 dBFS para reproducir la principal; su forma interna sin techo tiene crest 14.35..14.94 dB (igual a lvlfix; ver `REVERB_LFOAMP_CRUSHER_LAWS.md` 3.3).
- **G16 (CC12=72, captura principal)**: SW RMS/pico/crest -19.54 / -5.81 / 13.73 vs HW -19.78 / -6.13 / 13.66; no sobreexcita (pico -5.81 dBFS).

### 1.2 Tomas lvlfix: referencia de nivel por fase

22 tomas tienen captura `lvlfix` (nivel reducido, manifest `levelFixed`; misma receta MIDI/PRM). Para nivel se usa la captura principal cuando no tiene muestras a full-scale en la fase (`main`); si la principal tiene clipping en la fase se usa `lvlfix-reduced` y esa fila queda excluida de las metricas de nivel de la tabla 1.

| Toma | attack | sustain | tail | lvlfix - principal sustain dB |
|---|---|---|---|---:|
| crusher_112 | main | main | main | -6.3 |
| crusher_127 | main | main | main | -8.9 |
| crusher_16 | main | main | main | -6.0 |
| crusher_32 | main | main | main | -7.3 |
| crusher_48 | main | main | main | -6.5 |
| crusher_64 | main | main | main | -8.5 |
| crusher_80 | main | main | main | -6.1 |
| crusher_96 | main | main | main | -7.7 |
| pc_00_long | lvlfix-reduced | lvlfix-reduced | main | -20.8 |
| pc_02_long | main | main | main | -21.4 |
| pc_05_long | lvlfix-reduced | main | main | -21.2 |
| pc_07_long | main | main | main | -16.8 |
| penv_decay_106 | main | main | main | -10.7 |
| penv_decay_127 | main | lvlfix-reduced | main | -11.8 |
| penv_decay_64 | main | main | main | -11.3 |
| penv_depth_0 | lvlfix-reduced | main | main | -13.6 |
| penv_depth_127 | main | lvlfix-reduced | main | -15.2 |
| penv_depth_80 | main | main | main | -14.0 |
| porta_mono_32 | main | main | main | -6.5 |
| tone_112 | main | main | main | -4.3 |
| tone_127 | main | main | main | -5.3 |
| tone_96 | main | main | main | -6.3 |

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
| G16_Crusher_Industrial_Bass_long | -114.17 | -40.2, -68.1, -95.7, -158.7 | -64.0 | -63.04 | -63.04 | si |
| pc_01_long | -77.85 | -30.4, -38.3, -45.2, -53.2 | -12.3 | -43.11 | -43.11 | si |
| pc_02_long | -114.17 | -84.1, -93.3, -104.7, -115.5 | -17.0 | -93.13 | -93.13 | si |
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
- Crusher (9 tomas, sustain): medible. El nivel de la tabla 1 se compara contra la captura principal (`levelRef=main`; lvlfix es nivel reducido): mediana abs(RCLI-HW) = 0.03 dB y SW-HW principal -0.35..+0.16 dB. Crest SW-HW principal -0.15..+0.09 dB (objetivo cumplido; frente a lvlfix -2.89..-1.41 dB, diferencia del limitador de captura de la principal; ver 1.1).
- Sub (7 tomas): medible; `fix_sub_level_0` es un leak HW de -102.8 dBFS (+11 dB sobre idle), marginal.
- SuperSaw/Square/Tri (27 tomas): medible; 18/27 con |delta| >= 3 dB.
- Ruido (7 tomas): medible; `fix_noise_level_0` HW -85.8 dBFS vs SW -240 (leak HW, medible).
- XMOD (30 tomas): medible en nivel (mediana 0.6 dB); la diferencia real es espectral (centroide), no RMS.
- Banco Extended/CB (7 tomas): medible; col0/col64 de wave 120 y col0/64 de wave 127 estan a +10..+17 dB del piso (marginales pero por encima).
- Keytrack CC127 notas 60/84 (2 tomas): medible.
- Pitch Env (12 tomas), LFO S&H/Chaos (2), Fade (5), Filter Env (18), Portamento (9): medible en nivel; sus residuales son de forma/tiempo.
- Golden G01..G20 sustain (20 tomas) y tail de 16/20: medible. Casos con cola real y SW cortado: G08 (HW -80..-102 dBFS, decae 11.6 dB/s), G16 (cola real medible: HW -40..-159 dBFS, decae 64 dB/s), G11/G12/G13/G19 con delta 3.5..5.7 dB.
- Onboard pc_00..07 tail (nivel segun 1.2; pc_00/02/05/07 usan la captura principal donde no tiene clipping): medible en pc_00, pc_01, pc_02, pc_03, pc_04, pc_05, pc_06, pc_07; no medible en —.

**No medibles con estas capturas (senal HW en el piso o por debajo):**
- G09, G10, G14, G15 tail: sin cola real post-noteOff. Su cola HW es decaimiento real ya bajo el piso que termina en silencio digital (piso -114.2 dBFS); no es ruido de fondo. Su sustain (-100..-82 dBFS) si es medible.
- pc_00..07: ninguna cola queda no medible; en pc_02/pc_07 la captura principal no tiene clipping y la comparacion de nivel ya no usa lvlfix (21 dB mas baja).
- `fix_lfo_amp_0` marcado marginal por piso local conservador: la modulacion baja la senal a -10 dB en valles; frente al piso idle (-114.2) es medible.

**No evaluable por entrada invalida (no es residual de DSP):**
- Onboard pc_08..63 (56 presets): no evaluables por PRM placeholder `----------------` (mismo contenido para los 56). pc_08..15 tienen cola HW real (-32..-48 -> -73..-81 dBFS; ~-18..-25 dB/s; sin ceros exactos) y el resto de pc_08..63 tambien muestra cola real HW decreciente; el render SW uso el patch init (AMP_REL=0, REV=0, DLY=0) y corta a -240. Hace falta el dump PRM real de esos bancos para medir paridad. La afirmacion previa de que la cola HW era ruido de fondo queda corregida por este triaje.
- pc_03 y pc_04 comparten el mismo PRM (PATCH04, md5 bac7306a).

