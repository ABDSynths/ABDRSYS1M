#!/usr/bin/env python3
"""Shared path, CLI, and spectral analysis helpers for SYSTEM-1m hardware capture scripts."""

from __future__ import annotations

import json
import math
import struct
import subprocess
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
SUITE_ROOT = ROOT_DIR.parent
CAPTURES_DIR = SUITE_ROOT / "_captures" / "roland-system1m"
REPORTS_DIR = CAPTURES_DIR / "reports"
LUTS_DIR = CAPTURES_DIR / "exported_luts"
DOCS_DIR = ROOT_DIR / "DOCS"


def resolve_cli_exe() -> Path:
    for cand in (
        SUITE_ROOT / "ABDAudioLab" / "build" / "ABDAudioLab_Cli_artefacts" / "Release" / "ABDAudioLab_Cli.exe",
        SUITE_ROOT / "ABDAudioLab" / "build" / "Release" / "ABDAudioLab_Cli.exe",
    ):
        if cand.is_file():
            return cand
    return SUITE_ROOT / "ABDAudioLab" / "build" / "ABDAudioLab_Cli_artefacts" / "Release" / "ABDAudioLab_Cli.exe"


def resolve_render_exe() -> Path:
    for cand in (
        ROOT_DIR / "build-headless" / "Release" / "Sys1mRenderCli.exe",
        ROOT_DIR / "build-dsp" / "Release" / "Sys1mRenderCli.exe",
    ):
        if cand.is_file():
            return cand
    return ROOT_DIR / "build-headless" / "Release" / "Sys1mRenderCli.exe"


def run_cli(args: list[str]) -> dict[str, Any]:
    proc = subprocess.run([str(resolve_cli_exe()), *args], capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"CLI failed ({proc.returncode}): {proc.stderr}\n{proc.stdout}")
    return json.loads(proc.stdout) if proc.stdout.strip() else {}


def read_wav_mono_slice(wav_path: Path, start_samp: int = 12000, count: int = 32768) -> list[float]:
    b = wav_path.read_bytes()
    idx = b.find(b"data")
    if idx < 0:
        return []
    dlen = struct.unpack_from("<I", b, idx + 4)[0]
    n = dlen // 8
    floats = struct.unpack_from(f"<{n * 2}f", b, idx + 8)
    end = min(n, start_samp + count)
    return [0.5 * (floats[2 * i] + floats[2 * i + 1]) for i in range(start_samp, end)]


def goertzel_db(samples: list[float], freq_hz: float, sr: float = 96000.0) -> float:
    n = len(samples)
    if n == 0 or freq_hz <= 0.0 or freq_hz >= 0.49 * sr:
        return -120.0
    w = 2.0 * math.pi * freq_hz / sr
    coeff = 2.0 * math.cos(w)
    s0 = s1 = s2 = 0.0
    for x in samples:
        s0 = x + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = max(1e-24, s1 * s1 + s2 * s2 - coeff * s1 * s2)
    amp = 2.0 * math.sqrt(power) / n
    return round(20.0 * math.log10(max(amp, 1e-12)), 2)


def analyze_fm_spectrum(wav_path: Path, fc_hz: float, fm_hz: float) -> dict[str, Any]:
    s = read_wav_mono_slice(wav_path)
    if not s:
        return {"error": "empty_wav"}
    j0_db = goertzel_db(s, fc_hz)
    j1_max = max(goertzel_db(s, fc_hz - fm_hz), goertzel_db(s, fc_hz + fm_hz))
    j2_max = max(goertzel_db(s, fc_hz - 2.0 * fm_hz), goertzel_db(s, fc_hz + 2.0 * fm_hz))
    ratio = 10.0 ** ((j1_max - j0_db) / 20.0)
    beta_est = min(4.0, 2.0 * ratio)
    delta_f_hz = beta_est * fm_hz
    oct_excursion = math.log2(max(1.01, (fc_hz + delta_f_hz) / fc_hz))
    return {
        "fcHz": fc_hz,
        "fmHz": fm_hz,
        "carrierDb": j0_db,
        "sideband1Db": j1_max,
        "sideband2Db": j2_max,
        "j1MinusJ0Db": round(j1_max - j0_db, 2),
        "betaEst": round(beta_est, 4),
        "deltaFHz": round(delta_f_hz, 2),
        "excursionOctaves": round(oct_excursion, 4),
    }


def resolve_capture_wav(raw_path: str | Path) -> Path:
    p = Path(raw_path)
    if p.is_file():
        return p
    parts = p.parts
    for marker in ("hw_captures", "roland-system1m"):
        if marker in parts:
            idx = parts.index(marker)
            cand = CAPTURES_DIR.joinpath(*parts[idx + 1 :])
            if cand.is_file():
                return cand
    return p
