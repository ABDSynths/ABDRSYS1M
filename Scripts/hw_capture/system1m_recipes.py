#!/usr/bin/env python3
"""Deterministic recipe generator for Roland SYSTEM-1m full 7-domain hardware reverse engineering."""

from typing import Any

# Empirically verified baseline CC state (Native SYSTEM-1m, clean headroom, bipolar=64, 8'=76)
BASE_CCS: dict[int, int] = {
    7: 100,    # Master Volume
    11: 127,   # Expression Pedal
    16: 84,    # Mixer OSC 1 Level (-13.66 dBFS peak, 0 clipping)
    17: 0,     # Mixer OSC 2 Level
    18: 0,     # Mixer Sub Osc Level
    19: 0,     # Mixer Noise Level
    113: 0,    # Sub Osc Type (-2 Oct)
    114: 127,  # Noise Type (White)
    46: 0,     # OSC 1 Wave (Saw)
    105: 0,    # OSC 1 Variant (Standard)
    47: 76,    # OSC 1 Range (8' = 76)
    50: 0,     # OSC 1 Color
    52: 0,     # OSC 1 Cross Mod
    60: 0,     # OSC 1 Color Mod (MAN)
    61: 0,     # OSC 2 Wave (Saw)
    106: 0,    # OSC 2 Variant (Standard)
    62: 76,    # OSC 2 Range (8' = 76)
    55: 0,     # OSC 2 Color
    56: 64,    # OSC 2 Fine Tune (center = 64)
    63: 0,     # OSC 2 Color Mod (MAN)
    111: 0,    # OSC 2 Ring Mod (Off)
    112: 0,    # OSC 2 Hard Sync (Off)
    3: 127,    # LPF Cutoff (Fully open)
    9: 0,      # LPF Resonance
    79: 0,     # HPF Cutoff
    115: 0,    # LPF Type (-24 dB)
    81: 64,    # Filter Env Depth (center = 64)
    82: 64,    # Filter Key Follow (center = 64)
    83: 0,     # Filter Attack
    84: 64,    # Filter Decay
    85: 127,   # Filter Sustain
    86: 20,    # Filter Release
    22: 64,    # Pitch Env Depth (center = 64)
    23: 0,     # Pitch Attack
    24: 64,    # Pitch Decay
    26: 64,    # LFO Pitch (center = 64)
    28: 64,    # LFO Filter (center = 64)
    30: 64,    # LFO Amp (center = 64)
    27: 0,     # LFO Fade Time
    29: 64,    # LFO Rate
    35: 0,     # LFO Wave (Sine)
    117: 0,    # LFO Key Trig (Off)
    89: 0,     # Amp Attack
    90: 64,    # Amp Decay
    96: 127,   # Amp Sustain
    97: 20,    # Amp Release
    69: 64,    # Amp Tone (center = 64)
    12: 0,     # Amp Crusher
    91: 0,     # Reverb Level
    94: 0,     # Delay Level
    13: 64,    # Delay Time
    118: 0,    # Tempo Sync (Off)
    116: 0,    # Legato (Off)
    5: 0,      # Portamento
    119: 0,    # Voice Mode (0=Poly, 64=Mono, 127=Unison)
}

SIX_STOPS = (0, 25, 51, 76, 102, 127)
PTS_5 = (0, 32, 64, 96, 127)
PTS_7 = (0, 21, 42, 64, 85, 106, 127)
PTS_9 = (0, 16, 32, 48, 64, 80, 96, 112, 127)
PTS_13 = (0, 10, 21, 32, 42, 53, 64, 74, 85, 96, 106, 117, 127)


def cc_list(overrides: dict[int, int] | None = None) -> list[dict[str, int]]:
    merged = dict(BASE_CCS)
    if overrides:
        merged.update(overrides)
    return [{"cc": k, "value": v} for k, v in sorted(merged.items())]


def make_take(
    take_id: str,
    domain: str,
    overrides: dict[int, int] | None = None,
    mode: str = "osc_character",
    midi_note: int = 36,
    dur_sec: float = 0.75,
    note_off_sec: float = 0.60,
    start_sec: float = 0.08,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    take: dict[str, Any] = {
        "id": take_id,
        "domain": domain,
        "mode": mode,
        "midiNote": midi_note,
        "velocity": 100,
        "durSec": dur_sec,
        "noteOffSec": note_off_sec,
        "startSec": start_sec,
        "midiCc": cc_list(overrides),
    }
    eff_r1 = (overrides or {}).get(47, BASE_CCS[47])
    if midi_note == 36 and eff_r1 == 76 and "nominalHz" not in (extra or {}):
        take["nominalHz"] = 261.625565
    if extra:
        take.update(extra)
    return take


def build_domain_takes(domains: list[str] | None = None) -> list[dict[str, Any]]:
    selected = set(domains or ["osc", "mixer", "filter", "envelopes", "lfo", "amp_fx", "voice_perf"])
    takes: list[dict[str, Any]] = []

    if "osc" in selected:
        # 6-stop Range (CC47) at MIDI note 60
        for v in SIX_STOPS:
            takes.append(make_take(f"osc1_range_{v}", "osc", {47: v}, mode="pitch", midi_note=60))
        # OSC 1 Standard vs Extended waveforms (CC46 x CC105) at 261.63 Hz (note 36 @ 8')
        for v in SIX_STOPS:
            takes.append(make_take(f"osc1_std_wave_{v}", "osc", {46: v, 105: 0}, mode="osc_character", extra={"includeCurves": True}))
            takes.append(make_take(f"osc1_ext_wave_{v}", "osc", {46: v, 105: 127}, mode="osc_character", extra={"includeCurves": True}))
        # OSC 1 Color sweeps on Saw (0), Square (25), Triangle (51), SuperSaw (76)
        for w_name, w_cc in [("saw", 0), ("square", 25), ("tri", 51), ("supersaw", 76)]:
            pts = PTS_5 if w_name == "tri" else PTS_9
            for c in pts:
                takes.append(make_take(f"osc1_color_{w_name}_{c}", "osc", {46: w_cc, 50: c}, mode="osc_character"))
        # OSC 1 Cross Mod (CC52) with OSC 2 silent vs audible
        for x in PTS_5:
            takes.append(make_take(f"osc1_xmod_{x}", "osc", {52: x, 17: 0, 62: 102}, mode="osc_character"))
        # OSC 2 Fine Tune (CC56) & Ring/Sync
        for f in PTS_7:
            takes.append(make_take(f"osc2_fine_{f}", "osc", {16: 0, 17: 84, 56: f}, mode="pitch"))
        takes.append(make_take("osc2_sync_off", "osc", {16: 0, 17: 84, 62: 102, 112: 0}, mode="osc_character"))
        takes.append(make_take("osc2_sync_on", "osc", {16: 0, 17: 84, 62: 102, 112: 127}, mode="osc_character"))
        takes.append(make_take("osc2_ring_off", "osc", {16: 84, 17: 84, 62: 102, 111: 0}, mode="osc_character"))
        takes.append(make_take("osc2_ring_on", "osc", {16: 84, 17: 84, 62: 102, 111: 127}, mode="osc_character"))

    if "mixer" in selected:
        for v in PTS_7:
            takes.append(make_take(f"mix_osc1_{v}", "mixer", {16: v}, mode="gain_snr"))
            takes.append(make_take(f"mix_osc2_{v}", "mixer", {16: 0, 17: v}, mode="gain_snr"))
            takes.append(make_take(f"mix_sub_{v}", "mixer", {16: 0, 18: v, 113: 0}, mode="gain_snr"))
        for v in PTS_5:
            takes.append(make_take(f"mix_noise_white_{v}", "mixer", {16: 0, 19: v, 114: 127}, mode="gain_snr"))
        takes.append(make_take("mix_sub_1oct", "mixer", {16: 0, 18: 84, 113: 127}, mode="pitch"))
        takes.append(make_take("mix_noise_pink", "mixer", {16: 0, 19: 84, 114: 0}, mode="spectral_envelope"))

    if "filter" in selected:
        # LPF -24 dB Cutoff over White Noise
        for c in PTS_13:
            takes.append(make_take(f"lpf24_cutoff_{c}", "filter", {16: 0, 19: 84, 114: 127, 115: 0, 3: c, 9: 0}, mode="spectral_envelope", extra={"includeCurves": True}))
        # LPF -12 dB Cutoff over White Noise
        for c in PTS_9:
            takes.append(make_take(f"lpf12_cutoff_{c}", "filter", {16: 0, 19: 84, 114: 127, 115: 127, 3: c, 9: 0}, mode="spectral_envelope", extra={"includeCurves": True}))
        # HPF Cutoff over White Noise
        for c in PTS_9:
            takes.append(make_take(f"hpf_cutoff_{c}", "filter", {16: 0, 19: 84, 114: 127, 3: 127, 79: c}, mode="spectral_envelope", extra={"includeCurves": True}))
        # LPF Resonance sweep at Cutoff=64 + Self-oscillation pitch check
        for r in PTS_9:
            takes.append(make_take(f"lpf_res_{r}", "filter", {16: 0, 19: 84, 114: 127, 115: 0, 3: 64, 9: r}, mode="spectral_envelope"))
        for c in (16, 24, 32, 48, 64, 80, 96, 108, 116):
            takes.append(make_take(f"lpf_selfosc_{c}", "filter", {16: 0, 19: 0, 115: 0, 3: c, 9: 127}, mode="pitch"))
        # 5x5 2D Grid: LPF Cutoff x Resonance
        for c in (16, 40, 64, 88, 112):
            for r in PTS_5:
                takes.append(make_take(f"lpf_2d_c{c}_r{r}", "filter", {16: 0, 19: 84, 114: 127, 115: 0, 3: c, 9: r}, mode="spectral_envelope"))
        # Filter Key Follow
        for kf in PTS_5:
            takes.append(make_take(f"fkey_{kf}_n36", "filter", {16: 0, 19: 84, 114: 127, 3: 48, 82: kf}, midi_note=36, mode="spectral_envelope"))
            takes.append(make_take(f"fkey_{kf}_n72", "filter", {16: 0, 19: 84, 114: 127, 3: 48, 82: kf}, midi_note=72, mode="spectral_envelope"))

    if "envelopes" in selected:
        for a in PTS_7:
            takes.append(make_take(f"amp_attack_{a}", "envelopes", {89: a, 90: 0, 96: 127, 97: 10}, dur_sec=2.4, note_off_sec=2.2, start_sec=0.02, mode="envelope"))
        for d in SIX_STOPS:
            takes.append(make_take(f"amp_decay_{d}", "envelopes", {89: 0, 90: d, 96: 0, 97: 10}, dur_sec=2.2, note_off_sec=2.0, start_sec=0.02, mode="envelope"))
        for s in PTS_5:
            takes.append(make_take(f"amp_sustain_{s}", "envelopes", {89: 0, 90: 10, 96: s, 97: 10}, dur_sec=0.8, note_off_sec=0.65, start_sec=0.35, mode="gain_snr"))
        for rel in SIX_STOPS:
            takes.append(make_take(f"amp_release_{rel}", "envelopes", {89: 0, 90: 0, 96: 127, 97: rel}, dur_sec=2.2, note_off_sec=0.25, start_sec=0.02, mode="envelope"))
        for fe in PTS_5:
            takes.append(make_take(f"fenv_depth_{fe}", "envelopes", {81: fe, 3: 64, 83: 0, 84: 60, 85: 0}, dur_sec=0.9, note_off_sec=0.7, mode="spectral_envelope"))
        for pe in PTS_5:
            takes.append(make_take(f"penv_depth_{pe}", "envelopes", {22: pe, 23: 0, 24: 50}, dur_sec=0.8, note_off_sec=0.65, mode="pitch"))

    if "lfo" in selected:
        for r in PTS_9:
            takes.append(make_take(f"lfo_rate_{r}", "lfo", {29: r, 30: 127, 35: 0, 117: 127}, dur_sec=2.4, note_off_sec=2.2, start_sec=0.10, mode="modulation"))
        for w in SIX_STOPS:
            takes.append(make_take(f"lfo_wave_{w}", "lfo", {35: w, 29: 70, 30: 127, 117: 127}, dur_sec=1.8, note_off_sec=1.6, start_sec=0.10, mode="modulation"))
        for fd in (0, 42, 85, 127):
            takes.append(make_take(f"lfo_fade_{fd}", "lfo", {27: fd, 29: 80, 30: 127, 117: 127}, dur_sec=2.4, note_off_sec=2.2, start_sec=0.05, mode="modulation"))
        for p in (0, 64, 127):
            takes.append(make_take(f"lfo_pitch_{p}", "lfo", {26: p, 29: 80}, dur_sec=1.2, note_off_sec=1.0, mode="modulation"))
        for f in (0, 64, 127):
            takes.append(make_take(f"lfo_filter_{f}", "lfo", {28: f, 29: 80, 3: 64}, dur_sec=1.2, note_off_sec=1.0, mode="modulation"))

    if "amp_fx" in selected:
        for t in PTS_7:
            takes.append(make_take(f"amp_tone_{t}", "amp_fx", {16: 0, 19: 84, 114: 127, 69: t}, mode="spectral_envelope"))
        for cr in PTS_7:
            takes.append(make_take(f"amp_crusher_{cr}", "amp_fx", {12: cr}, mode="osc_character"))
        for dl in (0, 42, 85, 127):
            takes.append(make_take(f"delay_level_{dl}", "amp_fx", {94: dl, 13: 55}, dur_sec=2.0, note_off_sec=0.25, start_sec=0.05, mode="gain_snr"))
        for rv in (0, 42, 85, 127):
            takes.append(make_take(f"reverb_level_{rv}", "amp_fx", {91: rv}, dur_sec=2.2, note_off_sec=0.25, start_sec=0.05, mode="reverb"))

    if "voice_perf" in selected:
        for mv in PTS_5:
            takes.append(make_take(f"master_vol_{mv}", "voice_perf", {7: mv}, mode="gain_snr"))
        for vm, lbl in [(0, "poly"), (64, "mono"), (127, "unison")]:
            takes.append(make_take(f"voice_mode_{lbl}", "voice_perf", {119: vm}, mode="osc_character"))
        for pt in (0, 42, 85, 127):
            takes.append(make_take(
                f"portamento_{pt}",
                "voice_perf",
                {119: 64, 116: 127, 5: pt},
                midi_note=36,
                dur_sec=1.6,
                note_off_sec=1.5,
                start_sec=0.05,
                mode="glide_tracking",
                extra={
                    "midiEvents": [
                        {"tSec": 0.02, "type": "noteOn", "note": 36, "velocity": 100},
                        {"tSec": 0.40, "type": "noteOn", "note": 48, "velocity": 100},
                        {"tSec": 0.46, "type": "noteOff", "note": 36, "velocity": 0},
                        {"tSec": 1.45, "type": "noteOff", "note": 48, "velocity": 0},
                    ]
                },
            ))

    return takes
