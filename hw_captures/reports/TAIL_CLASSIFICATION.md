# Clasificacion de colas: G09/G10/G14/G15/G16 y pc_08..63

Solo lectura sobre capturas, renders y .PRM existentes; **no se toco el motor**.

Piso de ruido HW (idle `_hw_reset_init.wav`): **-114.17 dBFS RMS por canal** (L -113.96 / R -114.39, pico -100.52 dBFS); en mono: **-116.93 dBFS**.
Piso local por toma = bloque de 100 ms mas silencioso (mono), acotado al piso idle mono (-116.93 dBFS). Criterio de cola medible: primer bloque de cola (noteOff+0.15..) >= piso local + 6 dB. Cola = 4 bloques iguales en noteOff+0.15..noteOff+2.0 s.

## 1. Clasificacion de cola HW (sustain vs piso vs cola)

| Toma | noteOff s | Sustain dBFS | Sustain - piso dB | Pre-off dBFS | Pend. pre-off dB/s | Cola HW (4 bloques) dBFS | Margen bloque 1 dB | Pend. cola dB/s | Zeros exactos en cola | Ultimo no nulo (fichero) s | Pico cola Hz (prom.) | RCLI cola dBFS | Clasificacion |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|---|
| G09_CrossMod_FM_Pluck_long | 2.2 | -82.7 | +34.2 | -106.0 | -35.5 | -129.1, -240.0, -240.0, -240.0 | -12.2 | -59.9 | 0.768 | 2.79 | 1006.0 (64.1) | -240.0 | decaimiento real ya bajo el piso; termina en silencio digital (sin cola post-noteOff) |
| G10_SuperSquare_Rave_Stab_long | 2.2 | -93.9 | +23.0 | -120.5 | -40.2 | -154.1, -240.0, -240.0, -240.0 | -37.2 | -46.4 | 0.924 | 2.497 | 262.0 (61.8) | -240.0 | decaimiento real ya bajo el piso; termina en silencio digital (sin cola post-noteOff) |
| G14_Ext_Perc_Logic_long | 2.2 | -100.1 | +16.8 | -135.3 | -48.1 | -174.8, -240.0, -240.0, -240.0 | -57.9 | -35.2 | 0.986 | 2.38 | — | -240.0 | decaimiento real ya bajo el piso; termina en silencio digital (sin cola post-noteOff) |
| G15_SelfOsc_808_Kick_long | 2.2 | -81.3 | +35.6 | -106.1 | -37.2 | -129.5, -240.0, -240.0, -240.0 | -12.6 | -59.7 | 0.801 | 2.723 | 234.0 (90.7) | -240.0 | decaimiento real ya bajo el piso; termina en silencio digital (sin cola post-noteOff) |
| G16_Crusher_Industrial_Bass_long | 2.2 | -19.8 | +97.1 | -20.1 | -0.0 | -40.2, -68.1, -95.7, -158.7 | +76.7 | -64.1 | 0.000 | 7.0 | 264.0 (49.4) | -40.7 | cola real (senal en decaimiento) |
| pc_08_long | 1.8 | -25.0 | +85.0 | -23.8 | 7.5 | -32.0, -58.8, -68.7, -78.8 | +78.0 | -25.3 | 0.000 | 5.0 | 13970.0 (24.0) | -240.0 | cola real (senal en decaimiento) |
| pc_09_long | 1.8 | -21.9 | +85.5 | -16.4 | 1.2 | -39.2, -57.2, -66.7, -76.6 | +68.1 | -20.2 | 0.000 | 5.0 | 7138.0 (33.9) | -240.0 | cola real (senal en decaimiento) |
| pc_10_long | 1.8 | -24.6 | +80.4 | -12.7 | 9.5 | -39.1, -55.0, -65.0, -74.5 | +65.9 | -19.1 | 0.000 | 5.0 | 154.0 (25.3) | -240.0 | cola real (senal en decaimiento) |
| pc_11_long | 1.8 | -16.8 | +94.2 | -33.3 | -16.1 | -47.8, -61.1, -71.4, -80.7 | +63.2 | -17.8 | 0.000 | 5.0 | 10086.0 (22.0) | -240.0 | cola real (senal en decaimiento) |
| pc_12_long | 1.8 | -19.6 | +87.6 | -18.6 | -7.5 | -36.9, -57.2, -67.2, -76.7 | +70.3 | -21.5 | 0.000 | 5.0 | 4172.0 (20.2) | -240.0 | cola real (senal en decaimiento) |
| pc_13_long | 1.8 | -16.4 | +90.6 | -24.1 | -7.0 | -42.9, -58.1, -68.3, -77.5 | +64.1 | -18.7 | 0.000 | 5.0 | 10888.0 (28.4) | -240.0 | cola real (senal en decaimiento) |
| pc_14_long | 1.8 | -24.6 | +77.9 | -13.9 | 8.3 | -35.5, -53.1, -62.8, -72.9 | +67.1 | -20.2 | 0.000 | 5.0 | 7026.0 (34.1) | -240.0 | cola real (senal en decaimiento) |
| pc_15_long | 1.8 | -16.8 | +92.0 | -23.8 | -6.0 | -42.8, -59.2, -68.8, -78.6 | +66.1 | -19.4 | 0.000 | 5.0 | 10828.0 (27.3) | -240.0 | cola real (senal en decaimiento) |

### 1.1 pc_16..63 (48 tomas)

Resumen: **48/48 con cola real** (primer bloque de cola >= piso local + 6 dB), **0/48 bajo el piso** en el primer bloque de cola y **0/48 con ceros exactos** en la cola. PRM: **48/48 placeholder** (md5 79495195).

- Sustain: -25.7..-16.2 dBFS (+82.5..+93.8 dB sobre el piso local).
- Primer bloque de cola: -47.0..-31.2 dBFS (margen +60.3..+78.4 dB).
- Pendiente de cola: -25.7..-16.9 dB/s.
- RCLI/VST en cola: -240.0..-240.0 dBFS (silencio digital por PRM placeholder).

| pc | Sustain dBFS | Margen sustain dB | Cola HW (4 bloques) dBFS | Margen bloque 1 dB | Pend. cola dB/s | Zeros exactos | RCLI cola dBFS | Clasificacion |
|---|---:|---:|---|---:|---:|---:|---:|---|
| pc_16 | -22.3 | +84.2 | -37.7, -56.4, -66.5, -76.2 | +68.8 | -20.8 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_17 | -17.7 | +85.8 | -38.5, -53.9, -64.3, -74.0 | +64.9 | -19.2 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_18 | -19.2 | +85.9 | -41.5, -55.3, -65.3, -74.8 | +63.7 | -18.0 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_19 | -22.5 | +83.0 | -39.1, -55.5, -65.1, -74.7 | +66.5 | -19.2 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_20 | -17.5 | +89.2 | -42.1, -59.6, -69.9, -78.6 | +64.6 | -19.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_21 | -16.4 | +90.1 | -42.9, -56.8, -66.4, -75.9 | +63.6 | -17.8 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_22 | -17.9 | +87.4 | -41.5, -55.2, -65.0, -74.6 | +63.8 | -17.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_23 | -19.4 | +93.8 | -41.5, -63.6, -73.5, -82.8 | +71.7 | -22.3 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_24 | -16.9 | +91.2 | -43.8, -58.6, -68.5, -77.6 | +64.2 | -18.3 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_25 | -17.7 | +88.4 | -40.9, -56.2, -66.1, -75.7 | +65.2 | -18.8 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_26 | -16.5 | +87.7 | -43.9, -56.4, -66.3, -75.7 | +60.3 | -17.2 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_27 | -18.2 | +89.1 | -32.1, -57.0, -66.9, -76.7 | +75.3 | -24.1 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_28 | -20.4 | +86.6 | -33.8, -56.7, -66.4, -76.4 | +73.2 | -23.0 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_29 | -21.7 | +85.3 | -39.9, -57.1, -66.5, -76.4 | +67.1 | -19.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_30 | -18.5 | +84.9 | -41.3, -53.6, -63.7, -73.4 | +62.1 | -17.4 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_31 | -16.9 | +92.5 | -35.6, -59.3, -69.3, -78.9 | +73.7 | -23.4 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_32 | -21.0 | +89.6 | -36.2, -60.9, -70.8, -80.4 | +74.4 | -23.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_33 | -22.6 | +82.5 | -38.6, -55.1, -65.0, -74.7 | +66.5 | -19.5 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_34 | -22.9 | +84.3 | -33.6, -56.9, -67.0, -76.6 | +73.6 | -23.2 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_35 | -16.9 | +92.5 | -44.4, -59.9, -69.8, -79.3 | +65.0 | -18.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_36 | -19.6 | +84.2 | -41.9, -53.7, -63.3, -73.2 | +62.0 | -16.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_37 | -18.0 | +91.7 | -39.2, -60.4, -69.9, -79.4 | +70.5 | -21.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_38 | -23.1 | +82.8 | -39.2, -55.8, -66.0, -75.5 | +66.7 | -19.6 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_39 | -16.2 | +89.6 | -43.5, -56.9, -66.2, -76.0 | +62.3 | -17.6 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_40 | -18.1 | +88.7 | -38.0, -56.8, -66.8, -76.3 | +68.8 | -20.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_41 | -17.3 | +91.0 | -42.2, -59.5, -69.5, -79.1 | +66.1 | -19.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_42 | -17.4 | +86.8 | -39.8, -54.5, -64.5, -74.0 | +64.4 | -18.5 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_43 | -16.6 | +88.9 | -40.4, -56.0, -66.1, -75.5 | +65.1 | -19.0 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_44 | -20.4 | +88.2 | -38.7, -58.3, -68.4, -78.1 | +69.9 | -21.3 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_45 | -22.5 | +84.4 | -34.1, -56.6, -66.7, -76.3 | +72.7 | -22.8 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_46 | -17.0 | +89.1 | -40.4, -56.6, -66.7, -75.9 | +65.7 | -19.2 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_47 | -17.1 | +93.2 | -39.9, -60.6, -70.7, -80.1 | +70.4 | -21.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_48 | -19.3 | +86.6 | -36.2, -54.9, -64.9, -74.1 | +69.7 | -20.5 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_49 | -25.7 | +84.0 | -31.2, -58.9, -69.0, -78.7 | +78.4 | -25.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_50 | -23.4 | +86.7 | -33.5, -60.0, -69.9, -79.8 | +76.6 | -25.0 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_51 | -18.4 | +86.1 | -40.8, -54.8, -64.8, -74.3 | +63.7 | -18.1 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_52 | -16.6 | +92.8 | -47.0, -60.6, -70.5, -80.1 | +62.4 | -17.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_53 | -16.6 | +92.7 | -43.3, -59.8, -69.8, -79.3 | +65.9 | -19.5 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_54 | -24.0 | +86.1 | -32.1, -59.3, -69.2, -79.0 | +78.1 | -25.4 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_55 | -20.4 | +82.8 | -39.3, -53.3, -63.4, -72.9 | +63.8 | -18.2 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_56 | -19.2 | +86.7 | -34.1, -55.7, -65.7, -75.4 | +71.8 | -22.3 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_57 | -20.3 | +85.6 | -36.7, -56.1, -66.0, -75.5 | +69.1 | -21.0 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_58 | -17.5 | +91.9 | -39.3, -60.1, -70.0, -79.4 | +70.1 | -21.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_59 | -18.2 | +85.4 | -40.4, -53.8, -63.7, -73.2 | +63.2 | -17.7 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_60 | -17.5 | +90.3 | -41.3, -58.2, -68.2, -77.5 | +66.4 | -19.6 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_61 | -16.3 | +91.7 | -41.5, -58.8, -68.6, -78.4 | +66.5 | -19.9 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_62 | -17.0 | +90.3 | -40.6, -57.7, -67.6, -76.9 | +66.7 | -19.6 | 0.000 | -240.0 | cola real (senal en decaimiento) |
| pc_63 | -22.5 | +83.7 | -32.8, -56.6, -66.3, -76.2 | +73.5 | -23.5 | 0.000 | -240.0 | cola real (senal en decaimiento) |

Notas de medida:
- Las capturas son WAV float32 de 96 kHz, pero cuantizadas a multiplos de 2^-31 (-186.6 dBFS). Por eso los decaimientos que caen bajo el piso de idle siguen siendo exponenciales limpios hasta ese LSB y luego pasan a cero exacto.
- `Pre-off` = RMS en noteOff-0.10..noteOff-0.02 s. `Pend. pre-off` = pendiente de la envolvente 20 ms entre 1.0 s y noteOff-0.05 s. `Pend. cola` = (bloque 4 - bloque 1)/(duracion de la cola); en G09/G10/G14/G15 incluye el silencio exacto y por eso no representa la pendiente real. `Pico cola` = pico espectral en noteOff+0.2..+0.7 s y su prominencia sobre la mediana del espectro (dB).
- RCLI/VST de estas tomas rinden -240 dBFS en cola (silencio digital): en pc_08..63 por usar el PRM placeholder (init) y en G16 por corte de release/cola del render.

## 2. Revision de .PRM (pc_08..63)

Los 64 .PRM de backup se agrupan en **8 contenidos unicos**. Los ficheros SYSTEM1_PATCH9..64.PRM (pc_08..63) son **56 copias identicas** del mismo placeholder (md5 79495195, 1956 bytes). Los .PRM reales (PATCH1..8) ocupan 1970 bytes y tienen nombre/valores propios.

pc_16..63: **48/48 son placeholder** (md5 79495195; bytes 1956), con el mismo contenido init que pc_08..15.

| pc | Fichero | md5 | Bytes | PATCH_NAME | Placeholder | AMP ATK/DCY/SUS/REL | REV / DLY / CRUSH | OSC1_WAVE / MIX_OSC1 | LFO_AMP / LFO_FLT | FLT_LPF / RESO / ENV | PORT / MONO |
|---|---|---|---:|---|---|---|---|---|---|---|---|
| 08 | SYSTEM1_PATCH9.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 09 | SYSTEM1_PATCH10.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 10 | SYSTEM1_PATCH11.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 11 | SYSTEM1_PATCH12.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 12 | SYSTEM1_PATCH13.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 13 | SYSTEM1_PATCH14.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 14 | SYSTEM1_PATCH15.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |
| 15 | SYSTEM1_PATCH16.PRM | 79495195 | 1956 | `----------------` | si | 0/0/255/0 | 0 / 0 / 0 | 0 / 128 | 128 / 128 | 255 / 0 / 128 | 0 / 0 |

Contenido del placeholder = **patch init**: `AMP_SUS=255` (sustain a tope), `AMP_REL=0`, `REVERB=0`, `DELAY=0`, `CRUSHER=0`, `OSC1_WAVE=0` (sierra), `MIX_OSC1=128`, `MIX_OSC2/SUB/NOISE=0`, `LFO_AMP=128` y `LFO_FLT=128` (centro), `FLT_LPF=255`, `FLT_RESO=0`, `FLT_ENV=128`, `PORTAMENTO=0`, `MONO=0`.

Consecuencia: el render SW de pc_08..63 se hizo con el patch init (sin release, sin reverb, sin delay) y por eso corta a -240 dBFS. Ese PRM **no describe el preset real que sono en la HW**; no permite decidir paridad de DSP. Hace falta el dump real de la memoria del dispositivo (pc_08..63) para poder juzgar las colas contra SW.

## 3. Receta CC de los golden (G09/G10/G14/G15/G16)

Los golden no tienen .PRM: su patch es la receta de CCs. Valores relevantes:

| Toma | AMP_DCY (CC90) | AMP_SUS (CC96) | AMP_REL (CC97) | REVERB (CC91) | DELAY (CC94) | CRUSHER (CC12) | Otros |
|---|---:|---:|---:|---:|---:|---:|---|
| G09_CrossMod_FM_Pluck_long | 58 | 0 | 20 | 0 | 0 | 0 | CC16=80, CC46=0, CC52=88, CC105=0, CC106=0 |
| G10_SuperSquare_Rave_Stab_long | 44 | 0 | 20 | 0 | 0 | 0 | CC16=80, CC46=102, CC52=0, CC105=0, CC106=0 |
| G14_Ext_Perc_Logic_long | 38 | 0 | 20 | 0 | 0 | 0 | CC16=80, CC46=76, CC52=0, CC105=127, CC106=0 |
| G15_SelfOsc_808_Kick_long | 56 | 0 | 20 | 0 | 0 | 0 | CC16=0, CC46=0, CC52=0, CC105=0, CC106=0 |
| G16_Crusher_Industrial_Bass_long | 64 | 127 | 20 | 0 | 0 | 72 | CC16=78, CC46=0, CC52=0, CC105=0, CC106=0 |

## 4. Veredicto

**G09, G10, G14, G15 — NO es ruido de fondo; es decaimiento real que ya cae bajo el piso y muere en silencio digital (sin cola post-noteOff).**
- Sustain: -82.7 (G09), -93.9 (G10), -100.1 (G14), -81.3 (G15) dBFS, entre +17 y +36 dB sobre el piso local: es senal real todavia audible (resonancia/cola del decaimiento de amplitud).
- Ya antes de noteOff el amp env esta practicamente agotado (CC96=0, CC90=38..58): en noteOff-0.10..-0.02 s estan en -106..-135 dBFS.
- Al inicio de la ventana de cola (noteOff+0.15 s) estan en -129..-175 dBFS, por debajo del piso de idle (-114.2 por canal / -116.9 mono), y siguen un decaimiento exponencial limpio (pendiente pre-off -35..-50 dB/s, tono dominante 234-1006 Hz) hasta el LSB de captura (~-180 dBFS) y luego dan **ceros exactos** (77-99% de la cola). No hay piso plano de ruido.
- No hay reverb ni delay en la receta (CC91=0, CC94=0): no hay cola post-noteOff que evaluar. La cola SW -240 dBFS es consistente con el silencio, pero la diferencia no es medible contra HW.

**G16 — SI es cola real y medible (release de la nota), no ruido.**
- Sustain -19.8 dBFS (+97 dB sobre el piso local); en noteOff sigue en -20.6 dBFS y luego decae -40.2 -> -68.1 -> -95.7 -> -158.7 dBFS (pendiente ~-64 dB/s), continuando hasta -186.6 dBFS (~LSB) a los 4.2 s. Pico espectral 264 Hz con 49 dB de prominencia: senal tonal real.
- La receta lo confirma: AMP_SUS=127 (CC96) y AMP_REL=20 (CC97), CRUSHER=72, sin reverb/delay. El SW corta a -240 dBFS: aqui si hay residual real de DSP (cola/release del SW demasiado corta), no invalidez de entrada.

**pc_08..15 — SI son colas reales (senal en decaimiento), no ruido de fondo; el .PRM no es valido para juzgar SW.**
- Sustain -16.4..-25.0 dBFS (+78..+94 dB sobre el piso local); tras noteOff la cola arranca en -32..-48 dBFS (margen +63..+78 dB sobre el piso) y decae suave y sostenidamente ~-18..-25 dB/s durante >2 s: -32..-48 -> -73..-81 dBFS en el cuarto bloque, y aun en -98..-107 dBFS a 4.85 s (4..10 dB sobre el piso local). Sin ceros exactos; el ultimo sample no nulo es el final del fichero (5.0 s); espectro con pico prominente 20-34 dB (154 Hz..14 kHz), flatness 0.04-0.41 (cola resonante/reverb, no ruido blanco).
- El .PRM de pc_08..15 es el placeholder init (md5 79495195, 8 copias identicas): dice AMP_REL=0, REVERB=0, DELAY=0, pero eso es el patch init usado por error en el render SW, no el patch real de la HW. Por tanto la cola HW es senal real del preset onboard, y el corte a -240 del SW es **entrada invalida**, no un residual de DSP.
- Para cerrar pc_08..15 (y pc_16..63) hace falta el dump PRM real del dispositivo; mientras tanto quedan como 'cola HW real, no evaluable contra SW'.


**pc_16..63 — 48/48 con cola real (senal en decaimiento), 0/48 bajo el piso, PRM placeholder.**
- Las 48 tomas tienen cola HW real medible: primer bloque de cola -47.0..-31.2 dBFS (margen +60.3..+78.4 dB sobre el piso local), pendiente -25.7..-16.9 dB/s y 0/48 con ceros exactos.
- El PRM de las 48 tomas es el mismo placeholder init (md5 79495195): el corte a -240 dBFS del SW es **entrada invalida**, no un residual de DSP. Quedan como 'cola HW real, no evaluable contra SW'.

Resumen global: de las 61 tomas, **57 tienen cola real medible en HW (G16, pc_08..63)** y **4 son decaimiento real ya bajo el piso que termina en silencio digital (G09, G10, G14, G15)**, sin cola post-noteOff. Ninguna es ruido de fondo de idle.
