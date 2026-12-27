# ABDRSYS1M

Roland SYSTEM-1m clean-room ACB Virtual Analog & Semi-Modular Synthesizer (`0% JUCE`, `CLAP` / `VST3` / `VST2` / `AUv2` / `Standalone` / `WASM AudioWorklet`).

## Features
- 4-voice Poly / Mono / Unison ACB engine (`Sys1mEngine`) calibrated against 96 kHz hardware captures.
- Dual 6+6 waveform oscillators (Standard + Extended banks), Sub-Oscillator (`-2 Oct` / `-1 Oct`), Pink/White Noise, 2x oversampled ZDF LPF (`-24/-12 dB`) + HPF, 3 envelopes, 6-wave LFO (`0.05..196 Hz`), Tone, Crusher, 3-mode Delay, and 5-mode Reverb.
- Semi-modular Mono-mode 3.5 mm Patchbay (`PatchCables` + `JackSource` matrix) and clean-room `.PRM` import/export.
- 71-parameter CDD v2.0 contract (`ABDShared/Contracts/roland_system1m_parameter_spec.json`), Disk-First `UnifiedBankModal`, and `UnitKit` WebUI.

## Build
```bat
build.bat
```

## Paso 0 — SDKs y Bancos (`WORKING FOLDER`)

1. En un clon limpio de `ABDShared`, poblar los 7 SDKs fijados:
   ```bash
   node ../ABDShared/Scripts/ci/bootstrap_ci_workspace.mjs --skip-workspace
   ```
2. Hidratar bancos en `WORKING FOLDER`:
   ```bash
   node ../ABDShared/Scripts/abd-tools.mjs banks:hydrate --product abdrsys1m
   ```
