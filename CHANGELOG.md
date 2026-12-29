# Changelog

## [0.1.1] - 2026-12-29
- Hardware DSP calibration against Roland SYSTEM-1m / SYSTEM-1: Crusher, LFO->Amp, White/Pink Noise, Sub Osc, SuperSaw/Square/Triangle detune & gain, Cross Mod, Keytrack clamp, and S&H/Chaos clock ratios, plus `ScopedNoDenormals` (FTZ/DAZ) in `Sys1mSoundEngine::renderBlock()` and refreshed `golden_audio.json` / `audio_baseline.json`.
- UI/Modular upgrades: canonical `aira` skeuomorphic skin with vertical envelope sliders, `ABDRD50`-style 4-band tabbed suprablocks (`OSCILLATORS & NOISE` with unified 2x6 12-wave matrix, `ENVELOPES`), cross-zone `PatchCables` bridging synth blocks and the 8-slot `ModularBay`, `Roland_System1m.abdbank` cover art (`cover.webp`), and canonical `getFactoryPresets` caching in `bankSetup.js`.

## [0.1.0] - 2026-12-26
- Initial Gold Tier-1 Synth Factory v3 release of `ABDRSYS1M` (C++20 Zero-JUCE `CLAP` / `VST3` / `VST2` / `Standalone`, WASM AudioWorklet, `UnitKit` WebUI, Mono semi-modular `PatchCables` patchbay, 24 clean-room factory presets, and `.PRM` import/export).
