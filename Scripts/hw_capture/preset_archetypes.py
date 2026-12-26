#!/usr/bin/env python3
"""Golden known-state preset archetypes for offline Roland SYSTEM-1m hardware capture."""

from __future__ import annotations


def build_golden_archetypes() -> list[tuple[str, str, dict[int, int]]]:
    return [
        ("G01_PureSaw_Init", "Pure Saw Init (8', -24dB open, dry)", {}),
        ("G02_SuperSaw_Trance_Lead", "SuperSaw Trance Lead with detune & reverb", {46: 76, 50: 96, 91: 64, 16: 80}),
        ("G03_PWM_Lush_Pad", "PWM Lush Pad with LFO color mod & slow envelope", {46: 25, 50: 72, 60: 25, 29: 48, 89: 68, 97: 72, 91: 76, 16: 76}),
        ("G04_Acid303_24dB_Squelch", "Acid -24dB Squelch (Mono + Legato + Portamento)", {46: 0, 115: 0, 3: 36, 9: 104, 81: 108, 83: 0, 84: 52, 85: 0, 119: 0, 116: 127, 5: 48, 16: 80}),
        ("G05_Acid_12dB_Screamer", "Acid -12dB Square Screamer (Mono)", {46: 25, 115: 127, 3: 44, 9: 110, 81: 116, 83: 0, 84: 48, 85: 0, 119: 0, 16: 80}),
        ("G06_Sub_Bass_2Oct", "Deep Sub Bass -2 Oct (Mono)", {16: 48, 18: 80, 113: 0, 3: 54, 9: 24, 119: 0}),
        ("G07_HardSync_Lead", "Hard Sync Pitch-Env Lead", {16: 0, 17: 84, 62: 102, 112: 127, 22: 96, 24: 44}),
        ("G08_RingMod_Metallic_Bell", "Ring Mod Metallic Bell", {16: 72, 17: 72, 62: 89, 56: 92, 111: 127, 90: 72, 96: 0, 97: 76}),
        ("G09_CrossMod_FM_Pluck", "Cross-Mod FM Pluck", {52: 88, 17: 0, 62: 102, 90: 58, 96: 0, 84: 48, 85: 0, 81: 96, 16: 80}),
        ("G10_SuperSquare_Rave_Stab", "SuperSquare Rave Stab", {46: 102, 50: 84, 84: 36, 85: 0, 81: 104, 90: 44, 96: 0, 16: 80}),
        ("G11_SuperTri_Warm_Organ", "SuperTri Warm Organ", {46: 127, 50: 64, 3: 82, 91: 48, 16: 80}),
        ("G12_Ext_Saw2_Formant_Lead", "Extended Bank Saw2 Formant Lead", {105: 127, 46: 0, 50: 72, 3: 96, 9: 36, 16: 80}),
        ("G13_Ext_Square2_Vowel_Bass", "Extended Bank Square2 Vowel Bass (Mono)", {105: 127, 46: 25, 50: 80, 3: 68, 9: 48, 119: 0, 16: 80}),
        ("G14_Ext_Perc_Logic", "Extended Bank Logic/Cowbell Percussive", {105: 127, 46: 76, 50: 64, 90: 38, 96: 0, 16: 80}),
        ("G15_SelfOsc_808_Kick", "Self-Oscillating LPF 808 Kick/Zap (Mono)", {16: 0, 19: 0, 115: 0, 3: 42, 9: 127, 81: 112, 84: 32, 85: 0, 90: 56, 96: 0, 119: 0}),
        ("G16_Crusher_Industrial_Bass", "Amp Crusher Industrial Bass (Mono)", {12: 72, 69: 88, 3: 76, 9: 40, 119: 0, 16: 78}),
        ("G17_LFO_SH_SciFi", "LFO S&H Key-Trig Sci-Fi Mod", {35: 102, 29: 76, 28: 112, 26: 84, 3: 58, 9: 84, 117: 127, 16: 80}),
        ("G18_Unison_4Voice_Monster", "Unison 4-Voice Monster", {119: 64, 46: 76, 50: 64, 16: 72, 18: 48, 3: 86}),
        ("G19_PinkNoise_Wind_Sweep", "Pink Noise Wind Sweep with Reverb", {16: 0, 19: 78, 114: 0, 3: 32, 9: 96, 28: 96, 29: 32, 91: 90}),
        ("G20_Poly_4Voice_Brass", "Poly 4-Voice Dual-Osc Brass", {119: 127, 16: 64, 17: 64, 56: 70, 3: 48, 81: 100, 83: 24, 84: 64, 85: 76, 89: 20, 97: 44, 91: 52}),
    ]
