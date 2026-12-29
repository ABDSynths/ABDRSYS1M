#!/usr/bin/env python3
"""Auditoria forense del gap de PRM reales pc_08..63 (solo lectura, sin tocar el motor).

Modos:
  python Scripts/hw_capture/audit_prm_real_dump_gap.py
      Analiza corpus/hw_captures, backup del dispositivo y firmware v1.30.
      Escribe hw_captures/reports/prm_real_capture_gap.json.
  python Scripts/hw_capture/audit_prm_real_dump_gap.py --check-dir <carpeta> [--json out]
      Valida un dump nuevo con SYSTEM1_PATCH1..64.PRM; exit 0 solo si pc_08..63 son 56/56 reales.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(r"D:\desarrollos\ABDSynths\ABDRSYS1M")
SUITE = ROOT.parent
CORPUS = ROOT / "hw_captures" / "presets_corpus" / "onboard_backup_prm"
RES_BACKUP = SUITE / "_RESOURCES" / "roland" / "system-1m" / "BACKUP"
FW_BIN = SUITE / "_RESOURCES" / "roland" / "system-1m" / "sys1m_sys_v130" / "sys1m_sys_v130" / "SYSTEM1M_UPD.BIN"
REPORTS = ROOT / "hw_captures" / "reports"
OUT_JSON = REPORTS / "prm_real_capture_gap.json"

PLACEHOLDER_MD5 = "f298e6ef740d0da8d4cbf0261d85e3f1"
PLACEHOLDER_NAME = "----------------"
PRM_RE = re.compile(r"^([A-Z0-9_]+)\(([^)]*)\);?$")
FILE_RE = re.compile(r"^SYSTEM1_PATCH(\d+)\.PRM$", re.I)

# Firmware v1.30: region "SYSTEM-1:Appli" (master) at 0x30000 y tabla de fabrica.
FW_REGION_OFF = 0x30000
FW_TABLE_OFF = 0x87A7C
FW_REC_SIZE = 512
FW_RECORDS = 64


def parse_prm(path: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for line in path.read_text(encoding="latin-1").splitlines():
        m = PRM_RE.match(line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def read_info(path: Path, init_vals: dict[str, str] | None) -> dict:
    b = path.read_bytes()
    vals = parse_prm(path)
    d = dict(vals)
    name = d.get("PATCH_NAME", "")
    md5 = hashlib.md5(b).hexdigest()
    placeholder = md5 == PLACEHOLDER_MD5 or name == PLACEHOLDER_NAME
    diff = []
    if init_vals is not None:
        diff = [k for k, v in d.items() if k != "PATCH_NAME" and init_vals.get(k) != v]
    return {
        "file": path.name,
        "bytes": len(b),
        "md5": md5,
        "fields": len(vals),
        "name": name,
        "placeholder": placeholder,
        "changedVsInit": len(diff),
        "changedSample": diff[:12],
        "vals": d,
    }


def scan_dir(directory: Path) -> dict:
    files: dict[int, Path] = {}
    if directory.is_dir():
        for p in directory.glob("SYSTEM1_PATCH*.PRM"):
            m = FILE_RE.match(p.name)
            if m:
                files[int(m.group(1))] = p
    init_p = directory / "SYSTEM1_PATCH9.PRM"
    init_vals = dict(parse_prm(init_p)) if init_p.exists() else None
    if init_vals and dict(parse_prm(init_p)).get("PATCH_NAME") != PLACEHOLDER_NAME:
        init_vals = None
    rows = []
    for n in range(1, 65):
        p = files.get(n)
        if not p:
            rows.append({"patchIndex": n, "pc": n - 1, "status": "missing"})
            continue
        info = read_info(p, init_vals)
        r = {k: v for k, v in info.items() if k != "vals"}
        if info["placeholder"]:
            status = "placeholder"
        elif info["fields"] != 113 or not 1500 <= info["bytes"] <= 2500:
            status = "invalid"
        else:
            status = "real"
        r.update({"patchIndex": n, "pc": n - 1, "status": status})
        rows.append(r)
    return {
        "dir": str(directory),
        "files": len(files),
        "realAll": sum(1 for r in rows if r["status"] == "real"),
        "placeholderAll": sum(1 for r in rows if r["status"] == "placeholder"),
        "missingAll": sum(1 for r in rows if r["status"] == "missing"),
        "invalidAll": sum(1 for r in rows if r["status"] == "invalid"),
        "realPc08_63": sum(1 for r in rows if r["pc"] >= 8 and r["status"] == "real"),
        "statusPc08_63": {
            "real": [r["pc"] for r in rows if r["pc"] >= 8 and r["status"] == "real"],
            "placeholder": [r["pc"] for r in rows if r["pc"] >= 8 and r["status"] == "placeholder"],
            "missing": [r["pc"] for r in rows if r["pc"] >= 8 and r["status"] == "missing"],
            "invalid": [r["pc"] for r in rows if r["pc"] >= 8 and r["status"] == "invalid"],
        },
        "rows": rows,
    }


def scan_plugout(directory: Path) -> dict:
    real = placeholder = 0
    names = []
    for n in range(1, 65):
        p = directory / f"PLUGOUT_PATCH{n}.PRM"
        if not p.exists():
            continue
        d = dict(parse_prm(p))
        if d.get("PATCH_NAME", "") == PLACEHOLDER_NAME:
            placeholder += 1
        else:
            real += 1
            if len(names) < 4:
                names.append(d.get("PATCH_NAME", "").strip())
    return {"files": real + placeholder, "real": real, "placeholder": placeholder, "realNameSample": names,
            "note": "Banco PLUGOUT/PROMARS del backup; no es la memoria SYSTEM-1 de pc_08..63."}


def lzss_decode(src: bytes, size: int) -> bytes:
    nring, f, thresh = 4096, 18, 2
    ring = bytearray(nring)
    r = nring - f
    out = bytearray()
    i, n = 0, len(src)
    while i < n and len(out) < size:
        flags = src[i]
        i += 1
        for bit in range(8):
            if i >= n or len(out) >= size:
                break
            if (flags >> bit) & 1:
                c = src[i]
                i += 1
                out.append(c)
                ring[r] = c
                r = (r + 1) & (nring - 1)
            else:
                if i + 1 >= n:
                    i = n
                    break
                b0, b1 = src[i], src[i + 1]
                i += 2
                pos = b0 | ((b1 & 0xF0) << 4)
                for k in range((b1 & 0x0F) + thresh + 1):
                    c = ring[(pos + k) & (nring - 1)]
                    out.append(c)
                    ring[r] = c
                    r = (r + 1) & (nring - 1)
    return bytes(out[:size])


def scan_firmware(real_prm: dict[int, dict]) -> dict:
    if not FW_BIN.is_file():
        return {"found": False, "file": str(FW_BIN)}
    fw = FW_BIN.read_bytes()
    h = fw[FW_REGION_OFF:FW_REGION_OFF + 0x40]
    if h[:0x10] != b"SYSTEM-1:Appli  ":
        return {"found": False, "file": str(FW_BIN), "error": "region header mismatch"}
    _, _, csize, csum, _, dsize = struct.unpack_from("<6I", h, 0x28)
    comp = fw[FW_REGION_OFF + 0x40:FW_REGION_OFF + 0x40 + csize]
    app = lzss_decode(comp, dsize)
    records = []
    for k in range(FW_RECORDS):
        o = FW_TABLE_OFF + k * FW_REC_SIZE
        if o + FW_REC_SIZE > len(app):
            break
        words = struct.unpack_from("<128I", app, o)
        panel = list(words[:64])
        name = b"".join(struct.pack("<I", x)[::-1] for x in words[64:68]).decode("latin-1")
        ext = list(words[80:128])
        placeholder = name == PLACEHOLDER_NAME
        match = None
        if not placeholder and (k + 1) in real_prm:
            rp = real_prm[k + 1]
            keys = [key for key in rp["vals"] if key != "PATCH_NAME"]
            match = (panel == [int(rp["vals"][key]) for key in keys[:64]]
                     and name.ljust(16)[:16] == rp["name"].ljust(16)[:16]
                     and ext == [int(rp["vals"][key]) for key in keys[64:112]])
        records.append({"index": k, "pc": k, "name": name.rstrip(), "placeholder": placeholder,
                        "matchesCorpusPrm": match})
    real_records = [r for r in records if not r["placeholder"]]
    return {
        "found": True,
        "file": str(FW_BIN),
        "regionOffset": hex(FW_REGION_OFF),
        "regionCompressedBytes": csize,
        "regionDecodedBytes": len(app),
        "checksumOk": (sum(comp) & 0xFFFFFFFF) == csum,
        "factoryTableOffset": hex(FW_TABLE_OFF),
        "recordBytes": FW_REC_SIZE,
        "records": len(records),
        "realRecords": len(real_records),
        "placeholderRecords": len(records) - len(real_records),
        "realNames": [r["name"] for r in real_records],
        "firstEightMatchCorpus": [r["matchesCorpusPrm"] for r in real_records],
        "note": "La tabla de fabrica v1.30 solo trae 8 SYSTEM-1 reales (PATCH01..08); pc_08..63 son init placeholder.",
    }


def check_dir(directory: Path, json_out: Path | None) -> int:
    s = scan_dir(directory)
    rows = {r["pc"]: r for r in s["rows"]}
    bad = [r for r in s["rows"] if r["pc"] >= 8 and r["status"] != "real"]
    print(f"dir={directory} files={s['files']} realPc08_63={s['realPc08_63']}/56")
    for pc in range(8, 64):
        r = rows[pc]
        if r["status"] == "real":
            print(f"  pc_{pc:02d}: REAL     {r['name'].strip():16s} {r['bytes']}B md5={r['md5'][:12]} diff={r['changedVsInit']}")
        else:
            print(f"  pc_{pc:02d}: {r['status'].upper():8s} {r.get('name', '')!r}")
    if json_out:
        json_out.write_text(json.dumps(s, indent=2), encoding="utf-8")
    if bad:
        print(f"FAIL: {len(bad)}/56 pc_08..63 no son PRM reales validos")
        return 1
    print("OK: 56/56 pc_08..63 con PRM real (no placeholder)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check-dir", type=Path, default=None, help="valida SYSTEM1_PATCH1..64.PRM en esta carpeta")
    ap.add_argument("--json", type=Path, default=None, help="salida JSON de --check-dir")
    args = ap.parse_args()
    if args.check_dir:
        return check_dir(args.check_dir, args.json)

    corpus = scan_dir(CORPUS)
    real_prm = {}
    for r in corpus["rows"]:
        if r["status"] == "real":
            p = CORPUS / r["file"]
            real_prm[r["patchIndex"]] = read_info(p, None)
    res = scan_dir(RES_BACKUP)
    same = 0
    if CORPUS.is_dir() and RES_BACKUP.is_dir():
        for n in range(1, 65):
            a, b = CORPUS / f"SYSTEM1_PATCH{n}.PRM", RES_BACKUP / f"SYSTEM1_PATCH{n}.PRM"
            if a.exists() and b.exists() and a.read_bytes() == b.read_bytes():
                same += 1
    fw = scan_firmware(real_prm)
    data = {
        "id": "prm_real_capture_gap",
        "engineTouched": False,
        "placeholder": {"md5": PLACEHOLDER_MD5, "bytes": 1956, "name": PLACEHOLDER_NAME},
        "corpus": corpus,
        "resourcesBackup": {k: v for k, v in res.items() if k != "rows"},
        "corpusVsResourcesIdentical": same,
        "plugoutBank": scan_plugout(RES_BACKUP),
        "firmware": fw,
        "conclusion": "No hay dump real de pc_08..63 en disco ni en firmware v1.30; capturar del SYSTEM-1m.",
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"corpus: {corpus['realAll']}/64 real, pc_08..63 real={corpus['realPc08_63']}/56")
    print(f"resources BACKUP: {res['realAll']}/64 real, identical files vs corpus={same}/64")
    print(f"plugout bank: {data['plugoutBank']}")
    print(f"firmware: found={fw.get('found')} realRecords={fw.get('realRecords')} placeholderRecords={fw.get('placeholderRecords')} "
          f"matchesCorpus={fw.get('firstEightMatchCorpus')}")
    print(f"wrote {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
