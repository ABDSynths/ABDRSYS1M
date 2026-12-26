#!/usr/bin/env python3
"""Capture 14 pure 96 kHz Farina log-sweeps through OUTPUT L/MONO -> EXT IN and export 14 VCF/Tone IRs."""

import json
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

CLI_EXE = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\Release\ABDAudioLab_Cli.exe")
ROOT_DIR = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
OUT_DIR = ROOT_DIR / "hw_captures" / "patchbay_96k" / "out_to_ext_farina_irs"
IR_DIR = OUT_DIR / "irs"
REPORT_PATH = ROOT_DIR / "hw_captures" / "reports" / "patchbay_farina_transfer_report.json"

BASE_FARINA_CCS: dict[int, int] = {
    7: 108, 11: 127, 16: 0, 17: 0, 18: 84, 19: 0, 113: 0,
    46: 0, 105: 0, 47: 76, 50: 0, 52: 0, 60: 0,
    61: 0, 106: 0, 62: 76, 55: 0, 56: 64, 63: 0, 111: 0, 112: 0,
    3: 127, 9: 0, 79: 0, 115: 0, 81: 64, 82: 64,
    22: 64, 26: 64, 28: 64, 30: 64, 27: 0, 29: 0, 35: 0, 117: 0,
    89: 0, 90: 64, 96: 127, 97: 20, 69: 64, 12: 0, 91: 0, 94: 0,
    116: 0, 5: 0,
}

TAKES: list[tuple[str, dict[int, int], str]] = [
    ("farina_bypass_open", {}, "lowPass"),
    ("farina_lpf24_c48_r0", {3: 48, 9: 0}, "lowPass"),
    ("farina_lpf24_c72_r0", {3: 72, 9: 0}, "lowPass"),
    ("farina_lpf24_c96_r0", {3: 96, 9: 0}, "lowPass"),
    ("farina_lpf24_c72_r48", {3: 72, 9: 48}, "lowPass"),
    ("farina_lpf24_c72_r84", {3: 72, 9: 84}, "lowPass"),
    ("farina_lpf12_c48_r0", {115: 127, 3: 48, 9: 0}, "lowPass"),
    ("farina_lpf12_c72_r0", {115: 127, 3: 72, 9: 0}, "lowPass"),
    ("farina_lpf12_c72_r64", {115: 127, 3: 72, 9: 64}, "lowPass"),
    ("farina_hpf_48", {79: 48}, "highPass"),
    ("farina_hpf_84", {79: 84}, "highPass"),
    ("farina_tone_dark0", {69: 0}, "lowPass"),
    ("farina_tone_bright127", {69: 127}, "highPass"),
    ("farina_crusher_64", {12: 64}, "lowPass"),
]


def run_cli(args: list[str]) -> dict[str, Any]:
    proc = subprocess.run([str(CLI_EXE), *args], capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"CLI failed ({proc.returncode}): {proc.stderr}\n{proc.stdout}")
    return json.loads(proc.stdout) if proc.stdout.strip() else {}


def read_wav_f32(path: Path) -> tuple[int, int, tuple[float, ...]]:
    b = path.read_bytes()
    fmt_idx = b.find(b"fmt ")
    data_idx = b.find(b"data")
    ch = struct.unpack_from("<H", b, fmt_idx + 10)[0]
    dlen = struct.unpack_from("<I", b, data_idx + 4)[0]
    n = dlen // (4 * ch)
    fl = struct.unpack_from(f"<{n * ch}f", b, data_idx + 8)
    return ch, n, fl


def write_wav_f32(path: Path, ch: int, sr: int, samples: list[float]) -> None:
    data_bytes = struct.pack(f"<{len(samples)}f", *samples)
    riff = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + len(data_bytes), b"WAVE", b"fmt ", 16, 3,
        ch, sr, sr * ch * 4, ch * 4, 32, b"data", len(data_bytes),
    )
    path.write_bytes(riff + data_bytes)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    IR_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    ref_wav = OUT_DIR / "farina_ref_96k.wav"
    run_cli([
        "stimulus", "--type", "farina_sweep", "--out", str(ref_wav),
        "--sr", "96000", "--dur-sec", "1.6", "--min-f", "20", "--max-f", "20000",
        "--amp", "0.85", "--bits", "32f",
    ])
    _, n_ref, _ = read_wav_f32(ref_wav)

    records: dict[str, dict[str, Any]] = {}
    for tid, ov, _ in TAKES:
        ccs = dict(BASE_FARINA_CCS)
        ccs.update(ov)
        cc_args = [x for k, v in sorted(ccs.items()) for x in ("--midi-cc", f"{k}={v}")]
        out_wav = OUT_DIR / f"{tid}.wav"
        res = run_cli([
            "record", "--device", "IN (SYSTEM-1m)", "--out-device", "OUT (SYSTEM-1m)",
            "--stimulus", str(ref_wav), "--midi-out", "SYSTEM-1m", "--midi-ch", "1",
            "--midi-note", "36", "--velocity", "100", "--note-off-sec", "1.80", "--dur-sec", "1.90",
            "--sr", "96000", "--channels", "2", "--bits", "32f", "--settle-ms", "100", "--skip-preflight",
            *cc_args, "--out", str(out_wav), "--format", "json",
        ])
        records[tid] = res.get("hw", {})

    # Detect sweep onset lag from bypass capture
    ch_b, n_b, fl_b = read_wav_f32(OUT_DIR / "farina_bypass_open.wav")
    onset = next((i for i in range(n_b) if abs(fl_b[i * ch_b]) > 0.0015), 0)
    lag = max(0, onset - 64)

    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for tid, _, topo in TAKES:
            raw_wav = OUT_DIR / f"{tid}.wav"
            ch_d, n_d, fl_d = read_wav_f32(raw_wav)
            rem = max(0, min(n_ref, n_d - lag))
            aligned_samples = list(fl_d[lag * ch_d : (lag + rem) * ch_d]) + [0.0] * ((n_ref - rem) * ch_d)
            aligned_wav = tmp_dir / f"{tid}_aligned.wav"
            write_wav_f32(aligned_wav, ch_d, 96000, aligned_samples)

            psd = run_cli([
                "--mode", "filter", "--wav", str(aligned_wav), "--ref-wav", str(ref_wav),
                "--submode", "psd", "--topology", topo, "--min-f", "30", "--max-f", "19500", "--format", "json",
            ]).get("hw", {})
            ir_wav = IR_DIR / f"{tid}_ir.wav"
            kirk = run_cli([
                "--mode", "filter", "--wav", str(aligned_wav), "--ref-wav", str(ref_wav),
                "--submode", "kirkeby", "--topology", topo, "--min-f", "20", "--max-f", "20000",
                "--export-ir", str(ir_wav), "--format", "json",
            ]).get("hw", {})

            rec = records[tid]
            entry = {
                "id": tid,
                "topology": topo,
                "rmsDbfs": round(float(rec.get("rmsDbfs", -144.0)), 2),
                "peakDbfs": round(float(rec.get("peakDbfs", -144.0)), 2),
                "hasClipping": bool(rec.get("hasClipping", False)),
                "psdCutoffHz": round(float(psd.get("cutoffFrequencyHz", {}).get("value", 0.0)), 2),
                "psdResPeakHz": round(float(psd.get("resonancePeakHz", {}).get("value", 0.0)), 2),
                "psdResGainDb": round(float(psd.get("resonanceGainDb", {}).get("value", 0.0)), 2),
                "psdSlopeDbPerOct": round(float(psd.get("rollOffSlopeDbPerOct", {}).get("value", 0.0)), 2),
                "irPath": str(ir_wav),
                "kirkCutoffHz": round(float(kirk.get("cutoffFrequencyHz", {}).get("value", 0.0)), 2),
            }
            results.append(entry)
            print(
                f"{tid:22s} pk={entry['peakDbfs']:6.2f} clip={entry['hasClipping']} "
                f"fc={entry['psdCutoffHz']:8.1f}Hz res={entry['psdResGainDb']:5.2f}dB slope={entry['psdSlopeDbPerOct']:6.2f}dB/oct"
            )

    report = {
        "mode": "out_to_ext_farina",
        "takeCount": len(results),
        "onsetSample": onset,
        "alignedLagSamples": lag,
        "clippingCount": sum(1 for r in results if r["hasClipping"]),
        "takes": results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
