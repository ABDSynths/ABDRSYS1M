#!/usr/bin/env python3
"""Deterministic Mono-mode take recipes for SYSTEM-1m semi-modular 3.5mm patchbay sessions."""

from typing import Any
from system1m_recipes import BASE_CCS


def make_mono_take(
    take_id: str,
    overrides: dict[int, int],
    mode: str = "osc_character",
    midi_note: int = 36,
    dur_sec: float = 0.85,
    note_off_sec: float = 0.70,
    start_sec: float = 0.08,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ccs = dict(BASE_CCS)
    ccs.pop(119, None)  # Omit CC119 so physical [MONO] panel button & jack LEDs remain active!
    ccs[17] = 0         # OSC2 silent in mixer unless overridden
    ccs[29] = 0    # Slowest internal LFO unless overridden
    ccs.update(overrides)
    take: dict[str, Any] = {
        "id": take_id,
        "mode": mode,
        "midiNote": midi_note,
        "velocity": 100,
        "durSec": dur_sec,
        "noteOffSec": note_off_sec,
        "startSec": start_sec,
        "midiCc": [{"cc": k, "value": v} for k, v in sorted(ccs.items())],
    }
    if extra:
        take.update(extra)
    return take


def build_osc2_to_amp_env_takes() -> list[dict[str, Any]]:
    takes: list[dict[str, Any]] = []
    for w_name, w_cc in [("saw", 0), ("square", 25), ("tri", 51)]:
        for r_name, r_cc in [("32", 25), ("16", 51), ("8", 76), ("4", 102)]:
            takes.append(make_mono_take(
                f"ampenv_{w_name}_{r_name}_sus0",
                {46: 51, 16: 84, 61: w_cc, 62: r_cc, 89: 0, 90: 0, 96: 0, 97: 0},
                mode="osc_character",
                extra={"includeCurves": True},
            ))
    for sus in (0, 64, 127):
        takes.append(make_mono_take(
            f"ampenv_tri_16_sus{sus}",
            {46: 51, 16: 84, 61: 51, 62: 51, 89: 0, 90: 0, 96: sus, 97: 0},
            mode="modulation",
        ))
    takes.append(make_mono_take(
        "ampenv_drone_no_note",
        {46: 51, 16: 84, 61: 51, 62: 51, 89: 0, 90: 0, 96: 0, 97: 0},
        midi_note=-1,
        dur_sec=0.8,
        note_off_sec=-1.0,
    ))
    takes.append(make_mono_take(
        "ampenv_westcoast_bell",
        {46: 0, 16: 84, 3: 84, 9: 64, 61: 51, 62: 102, 56: 82, 89: 0, 90: 0, 96: 0, 97: 0},
        dur_sec=1.1,
        note_off_sec=0.85,
    ))
    takes.append(make_mono_take(
        "ampenv_westcoast_pwm_chop",
        {46: 0, 16: 84, 61: 25, 55: 92, 62: 51, 89: 0, 90: 0, 96: 0, 97: 0},
        dur_sec=1.1,
        note_off_sec=0.85,
    ))
    return takes


def build_amp_env_loopback_takes() -> list[dict[str, Any]]:
    takes: list[dict[str, Any]] = []
    for sus in (0, 32, 64, 96, 127):
        takes.append(make_mono_take(
            f"ampenv_loop_sus_{sus}",
            {46: 0, 16: 84, 89: 0, 90: 10, 96: sus, 97: 10},
            mode="gain_snr",
            start_sec=0.30,
            dur_sec=0.80,
            note_off_sec=0.65,
        ))
    for atk in (0, 42, 85, 127):
        takes.append(make_mono_take(
            f"ampenv_loop_atk_{atk}",
            {46: 0, 16: 84, 89: atk, 90: 0, 96: 127, 97: 10},
            mode="envelope",
            start_sec=0.02,
            dur_sec=2.20,
            note_off_sec=2.00,
        ))
    for rel in (0, 51, 102):
        takes.append(make_mono_take(
            f"ampenv_loop_rel_{rel}",
            {46: 0, 16: 84, 89: 0, 90: 0, 96: 127, 97: rel},
            mode="envelope",
            start_sec=0.02,
            dur_sec=1.80,
            note_off_sec=0.25,
        ))
    return takes


def build_mix_to_ext_takes() -> list[dict[str, Any]]:
    takes: list[dict[str, Any]] = []
    for cc18 in (0, 21, 42, 64, 85, 106, 127):
        takes.append(make_mono_take(
            f"mixfb_24db_sub{cc18}",
            {16: 80, 18: cc18, 115: 0, 3: 56, 9: 72},
            mode="osc_character",
            extra={"includeCurves": True},
        ))
        takes.append(make_mono_take(
            f"mixfb_12db_sub{cc18}",
            {16: 80, 18: cc18, 115: 127, 3: 56, 9: 72},
            mode="osc_character",
        ))
    for cc9 in (96, 112, 127):
        for cc3 in (48, 80):
            takes.append(make_mono_take(
                f"mixfb_selffb_c{cc3}_r{cc9}",
                {16: 0, 18: 127, 115: 0, 3: cc3, 9: cc9},
                mode="pitch",
            ))
    return takes


def build_out_to_ext_takes() -> list[dict[str, Any]]:
    takes: list[dict[str, Any]] = []
    for cc18 in (0, 21, 42, 64, 85, 106, 127):
        takes.append(make_mono_take(
            f"outfb_24db_sub{cc18}",
            {7: 112, 16: 80, 18: cc18, 115: 0, 3: 56, 9: 72},
            mode="osc_character",
            extra={"includeCurves": True},
        ))
        takes.append(make_mono_take(
            f"outfb_12db_sub{cc18}",
            {7: 112, 16: 80, 18: cc18, 115: 127, 3: 56, 9: 72},
            mode="osc_character",
        ))
    for cc9 in (96, 112, 127):
        for cc3 in (48, 80):
            takes.append(make_mono_take(
                f"outfb_selffb_c{cc3}_r{cc9}",
                {7: 122, 16: 0, 18: 127, 115: 0, 3: cc3, 9: cc9},
                mode="pitch",
            ))
    return takes


def build_lfo_to_ext_takes() -> list[dict[str, Any]]:
    takes: list[dict[str, Any]] = []
    for w in (0, 25, 51, 76, 102, 127):
        for r in (96, 112, 127):
            takes.append(make_mono_take(
                f"lfo_raw_w{w}_r{r}",
                {16: 0, 17: 0, 18: 108, 19: 0, 3: 127, 9: 0, 79: 0, 69: 64, 35: w, 29: r, 117: 127},
                mode="osc_character",
                dur_sec=1.2,
                note_off_sec=1.05,
                extra={"includeCurves": True},
            ))
    takes.append(make_mono_take(
        "lfo_raw_fade64_r112",
        {16: 0, 17: 0, 18: 108, 19: 0, 3: 127, 9: 0, 79: 0, 69: 64, 35: 0, 29: 112, 27: 64, 117: 127},
        mode="envelope",
        dur_sec=2.0,
        note_off_sec=1.85,
    ))
    return takes
