# ABDRSYS1M — C++20 DSP Verification Report

- **Engine**: `abd::sys1m::dsp::Sys1mEngine` (`Source/Dsp/`)
- **Standards**: Pure C++20, `0% JUCE`, `0` heap allocations / `0` locks / `0` OS-entropy RNG in audio thread, all files `<= 252` lines (`< 300` limit).
- **ABDShared LEGO Reuse**: `DspCore/DspMath.h`, `DspCore/LegoConcepts.h`, `DspCore/MinimalWavCodec.h`, `SynthCore/MultiWavePolyBlepOsc.h`, `SynthCore/DualCurveAdsr.h`, `DspEffects/DspOnePoleShelf.h`.

## 1. Architecture & Modules
- `Source/Dsp/Sys1mPatch.h` (204 lines): 53 canonical parameters + extended firmware params, `bipolarCc` (`64 -> 0.0f`), `quantize6Dual` (`Ver. 1.0 + Ver. 1.3`), `CC119` (`0=Poly, 64=Mono, 127=Unison`), and `JackSource` semi-modular patchbay.
- `Source/Dsp/Sys1mCurves.h` (129 lines): Empirical control laws (`lpfCutoffHz`, `hpfCutoffHz`, `pulseDutyFromColor`, `superDetuneCents`, `envAttackSec`/`Decay`/`Release`, `portamentoSec`, `lfoRateHz` up to `196 Hz`, `mixerLinearGain`).
- `Source/Dsp/Sys1mOscillator.h` (234 lines): 12 waveforms (6 Standard + exact Ver. 1.2/1.3 6 Extended: `Noise Saw`, `Logic Operation`, `FM`, `FM + Sync`, `Vowel`, `CB` Cowbell) + measured Sub-oscillator shapes (`-2 Oct` rounded triangle, `-1 Oct` `H1 - 0.35*H3` harmonic pulse) + sub-sample Hard Sync wrap reporting.
- `Source/Dsp/Sys1mFilter.h` (118 lines): 2-pole TPT SVF HPF + 2x-oversampled 4-pole ZDF/TPT OTA Ladder LPF (`-24 / -12 dB/oct`, `SampleFilterNode`).
- `Source/Dsp/Sys1mModulators.h` (99 lines): 6-wave LFO (`Sys1mLfo` with rising Sawtooth, stepped `S&H`, piecewise-linear `RND`, Fade Time & Key Trig) + `DualCurveAdsr` wrappers.
- `Source/Dsp/Sys1mAmpFx.h` (111 lines) & `Sys1mDelayReverb.h` (173 lines): Dual-pivot `700/800 Hz` Amp Tone, Crusher, 3-mode Delay + `400..3000 Hz` LPF, 5-mode Reverb + Pre-Delay.
- `Source/Dsp/Sys1mVoice.h` (76 lines) & `Sys1mVoice.cpp` (250 lines): Per-voice modulation matrix, Color Mod mux, Pink/White noise, Portamento, Filter Key Follow, and Mono-only `JackSource` routing (half-wave rectified `ampEnvIn`, `MixOut -> ExtIn` feedback, audio-rate `filterLfoIn`).
- `Source/Dsp/Sys1mEngine.h` (64 lines) & `Sys1mEngine.cpp` (252 lines): 4-voice Poly / Unison / Mono-Legato allocator & MIDI parser.

## 2. Quantitative Metrology (`ABDAudioLab_Cli` at 96000 Hz)
- **Unit & Metrology Gate (`Sys1mDspTests`)**: `1/1 PASSED` (`0.25 s`).
- **LPF Self-Oscillation (`CC3 = 64..116`, `CC9 = 127`)**: `-0.10` to `-0.41` cents error vs. Roland SYSTEM-1m hardware (`830.23 Hz` vs `830.28 Hz`, `2093.10 Hz` vs `2093.27 Hz`, `5273.13 Hz` vs `5273.93 Hz`, `16729.34 Hz` vs `16732.87 Hz`).
- **Square PWM Duty Cycle (`CC50`)**: `50.41%` vs `50.34%` (`CC0`), `67.76%` vs `68.31%` (`CC48`), `73.53%` vs `74.83%` (`CC64`), `96.18%` vs `96.19%` (`CC127`).
- **SuperSaw Cluster (`CC50 = 127`)**: `5` sub-voices detected, `122.89` cents spread (vs. hardware `4` sub-voices, `120.01` cents).
- **Amp Tone Tilt (`CC69` over White Noise)**: `4012 Hz` vs `3827 Hz` (`CC0`), `7478 Hz` vs `7336 Hz` (`CC85`), `7932 Hz` vs `8148 Hz` (`CC127`).
- **Offline Golden Preset Parity**: `hw_captures/reports/offline_preset_parity.json` (20 Golden base presets compared via `compare_offline_presets.py --render-cli`).
