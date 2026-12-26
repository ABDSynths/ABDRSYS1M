# Roland SYSTEM-1m Hardware Reference (Clean-Room Measurements)

## 1. Hardware Identity & Firmware
- **USB VID/PID**: `USB\VID_0582&PID_01AD`
- **Firmware**: **Ver. 1.30** (already latest official Roland firmware — confirmed via live SysEx Identity Reply `F0 7E 10 06 02 41 7E 02 00 00 00 03 01 00 F7`). No firmware update required.
- **Audio Interface**: Native `96000 Hz` Stereo (`IN (SYSTEM-1m)` / `OUT (SYSTEM-1m)`), `-144.0 dBFS` noise floor, `0.0` DC offset.
- **MIDI Ports**: `SYSTEM-1m` / `SYSTEM-1m CTRL` (Channel 1 default).
- **Baseline Patch Transpose Note**: The live hardware unit's active patch at capture time carried a `+24 semitone` (`+2 Oct`) transpose/octave offset (`8'` / `CC47=76` at MIDI note `36` = `261.63 Hz`). All offline Golden renders use `--hw-transpose-24` for 1:1 pitch alignment.

## 2. Front-Panel Patchbay (19 CV / Gate / Audio Jacks)
Per the official manual (`SYSTEM-1m_s04_W.pdf` p. 1–2), the 19 3.5mm jacks provide Eurorack-compatible analog/CV patching (`OSC SYNC OUT`, `OSC 1/2 CV IN`, `RING IN`, `OSC 1/2 OUT`, `EXT IN`, `MIX OUT`, `PITCH ENV IN`, `FILTER ENV IN`, `FILTER LFO IN`, `GATE IN`, `CV IN`, `M-OUT`, `AMP ENV IN`, `AMP LFO IN`, `AUDIO OUT`):
- **Normalled Internal Routing**: When unplugged, the SYSTEM-1m routes its internal ACB DSP oscillators, envelopes, LFO, and mix buses digitally without external cable attenuation.
- **Mono-Only Patching**: Per Roland's specification, external CV/Gate patching operates in **Mono mode** (`CC119=0`).
- **Why 96 kHz USB Audio Was Used**: USB Audio taps the internal ACB DSP engine digitally at native `96 kHz / 32-bit float` stereo, isolating pure oscillator/filter/envelope/FX math without analog DAC/ADC cable noise or ground-loop coloration. Analog jack measurements are only needed if calibrating external Eurorack CV voltage scaling (`1V/Oct`) or `EXT IN` analog preamp saturation.
- **Measured Semi-Modular Patch (`OSC 2 OUT -> FILTER LFO IN`, 32 takes)**:
  - Verified in `hw_captures/patchbay_96k/osc2_to_filter_lfo_in/` (`patchbay_osc2_filter_lfo_report.json`): plugging `OSC 2 OUT -> FILTER LFO IN` disconnects the internal LFO (`5.45 Hz`) on `CC28` while `CC30` (`AMP LFO`) remains normalled.
  - `CC28 = 64` produces zero FM (`carrier -30.64 dB`, `sideband1 -66.35 dB`); `CC28 = 48 / 80` hits the Bessel $J_0(\beta) \approx 0$ null ($\beta \approx 2.4$ at $f_m = 130.8\text{ Hz}$ on $2093\text{ Hz}$ carrier, i.e. $\sim \pm 0.8$–$1.0\text{ oct}$ peak excursion at full depth); audio-rate CV passes cleanly past `2093 Hz` (`n60_r102` sideband `-66.95 dB` vs carrier `-96.9 dB`).
  - **Important**: Sending a MIDI `Program Change` resets stored `INPUT_JACK_SW` from flash and disables the physical jack until replugged; always use CC-only updates in `MONO` mode (`CC119=0`).
- **Additional Completed Patchbay Corpora (`hw_captures/patchbay_96k/`, 149 WAVs total including Farina ref & IRs)**:
  - `amp_env_out_to_in/` (`12 WAVs`): analog CV envelope loop (`Sustain 0..127` scaling `-78.12` to `-29.79 dBFS`, attack `2.3..1892 ms` / release `158..1580 ms` slew).
  - `osc2_to_amp_env_in/` (`17 WAVs`, 18 recipe takes): audio-rate VCA AM modulation in `MONO` mode — bypasses internal `AMP ADSR` (`sus0` `-35.96 dBFS`), sustains continuous drone (`-35.84 dBFS`) with no MIDI note, and half-wave rectifies negative half-cycles to digital silence (`48%` silent fraction on Saw).
  - `mix_to_ext_feedback/` (`20 WAVs`): `MIX OUT ▲ -> EXT IN ▼` mixer feedback loop (`65.41 Hz` `SUB OSC` verified muted at `-142.07 dB`; soft feedback compression from `121.0%` -> `67.4%` THD up to `CC18=85`, then `MIX OUT` saturation rising to `117.9%` THD at `CC18=106..127`).
  - `lfo_to_ext_raw_waves/` (`19 WAVs`): direct 96 kHz capture of all 6 raw LFO waveforms (`CC35 = 0..127`) — verified rising Sawtooth (`w=51`), stepped `S&H` (`w=102`), piecewise-linear smoothed `RND` (`w=127`), and `196.00 Hz` max LFO rate at `CC29=127`.
  - `out_to_ext_feedback/` (`20 WAVs`): `OUTPUT L/MONO (6.35 mm) -> EXT IN ▼ (3.5 mm)` post-filter/post-VCA Minimoog-style feedback (`0` clipping, `SUB OSC` muted at `-211.89 dB`, smooth THD compression `195.1% -> 93.3%` in `-12 dB` mode, clean `-11.55 dBFS` self-oscillation at `CC9=127`).
  - `out_to_ext_farina_irs/` (`14` Farina log-sweeps + `1` reference + `14` Kirkeby deconvolved 96 kHz IRs in `irs/`): isolated VCF (`-24/-12 dB`, resonance `+7.19..+18.83 dB`), `HPF`, `AMP TONE`, and `CRUSHER` transfer functions (`patchbay_farina_transfer_report.json`).

## 3. Empirically Verified MIDI CC Polarity & Discrete Maps
- **Bipolar (`64 = 0`)**: `CC22` (Pitch Env), `CC26` (LFO Pitch), `CC28` (LFO Filter), `CC30` (LFO Amp), `CC56` (OSC 2 Fine), `CC69` (Amp Tone), `CC81` (Filter Env), `CC82` (Filter Key Follow).
- **6-Position Selectors (`0, 25, 51, 76, 102, 127`)**: `CC35` (LFO Wave), `CC46`/`CC61` (OSC 1/2 Wave), `CC47`/`CC62` (OSC 1/2 Range, `76 = 8'`), `CC60`/`CC63` (OSC 1/2 Color Mod).
- **Ver. 1.2/1.3 6-Slot Extended Waveforms (`CC105/106 >= 1`)**: `0: Noise Saw`, `1: Logic Operation`, `2: FM`, `3: FM + Sync`, `4: Vowel`, `5: CB` (Cowbell).
- **Sub-Oscillator Shapes (`CC113`)**: `-2 Oct` (`0`) outputs a rounded triangle (`H3 = -17.3 dB`, `H5 = -19.9 dB`); `-1 Oct` (`127`) outputs a bandlimited odd-harmonic rounded pulse (`H3 = -8.9 dB`, `H5 = -34.2 dB`).
- **Toggles & 3-Way**: `CC105`/`CC106` (OSC 1/2 Bank `0=Std, >=1=Ext`), `CC111` (Ring), `CC112` (Sync), `CC113` (Sub `-2/-1 Oct`), `CC114` (Pink/White Noise), `CC115` (LPF `-24/-12 dB`), `CC116` (Legato), `CC117` (LFO Key Trig), `CC118` (Tempo Sync), `CC119` (Voice Mode `0=Poly [MONO LED off], 64=Mono [MONO LED solid, enables 19 jacks], 127=Unison [MONO LED blinking]`).

## 4. Offline Corpus & Travel Workflow (`704` Total 96 kHz Stereo WAVs)
- **CC Probe Corpus (`hw_captures/probe_ccs/`)**: `56` takes.
- **7-Domain Sweep Corpus (`hw_captures/campaign_96k/`)**: `271` 96 kHz stereo takes (`0` clipping).
- **Golden Known-State Presets (`hw_captures/presets_corpus/golden_known_state/`)**: `100` takes (`20` complete 55-CC archetypes x `5` variations, indexed in `golden_presets_catalog.json`).
- **Onboard Hardware Presets (`hw_captures/presets_corpus/onboard_pc_00_63/` + `onboard_backup_prm/`)**: `128` WAVs (`64/64` non-silent `PC 0..63` + `64` variations across `16` presets) paired 1:1 with the unit's `64` ASCII `.PRM` files (`SYSTEM1_PATCH1..64.PRM`) in `onboard_presets_catalog.json` (plus full `128`-file unit backup including `64` Roland `PROMARS` Plug-Out `.PRM` files in `_RESOURCES/roland/system-1m/BACKUP/`).
- **Semi-Modular Patchbay & Farina IRs (`hw_captures/patchbay_96k/`)**: `149` WAVs (`32` `osc2_to_filter_lfo_in` + `20` `mix_to_ext_feedback` + `19` `lfo_to_ext_raw_waves` + `17` `osc2_to_amp_env_in` + `12` `amp_env_out_to_in` + `20` `out_to_ext_feedback` + `15` `out_to_ext_farina_irs` + `14` `irs/*_ir.wav`).
- **Offline Parity Comparison**:
  ```powershell
  python Scripts\hw_capture\compare_offline_presets.py --render-cli build-dsp\Release\Sys1mRenderCli.exe --base-only
  python Scripts\hw_capture\compare_offline_presets.py --render-cli build-dsp\Release\Sys1mRenderCli.exe --subset onboard --base-only --limit 16
  python Scripts\hw_capture\compare_offline_presets.py --vst3 path\to\ABDRSYS1M.vst3
  ```
