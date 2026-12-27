#!/usr/bin/env python3
"""Render audit_fixups2_20261226 takes with the live binaries (RenderCli + VST3, no compensation)."""
from __future__ import annotations
import argparse, json, math, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUD = ROOT / "hw_captures" / "audit_fixups2_20261226"
SRC = ROOT.parent / "ABDShared" / "Code" / "SynthEngines" / "Sys1m"
CLI = Path(r"D:\desarrollos\ABDSynths\ABDAudioLab\build\ABDAudioLab_Cli_artefacts\Release\ABDAudioLab_Cli.exe")
RCLI = ROOT / "build-dsp" / "Release" / "Sys1mRenderCli.exe"
VST = ROOT / "build-dry" / "Release" / "ABDRSYS1M.vst3"
OUT_R = AUD / "_renders_rcli"
OUT_V = AUD / "_renders_vst3"


def pf(s: str) -> float:
    return float(s.strip().rstrip("fF"))


def load_registry():
    txt = (SRC / "Sys1mRegistry.gen.h").read_text(encoding="utf-8")
    m = re.search(r"kParameters \{\{(.*?)\}\};", txt, re.S)
    params = []
    for row in re.finditer(r"\{\s*(\d+)u,\s*\"([^\"]+)\",\s*\"([^\"]+)\",\s*\"([^\"]+)\",\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*(-?\d+),\s*(-?\d+),\s*(\d+)u,\s*(true|false)\s*\}", m.group(1)):
        idx, pid, name, grp, mn, mx, dv, cc, syx, vt, disc = row.groups()
        params.append({"index": int(idx), "id": pid, "name": name, "group": grp,
                       "min": pf(mn), "max": pf(mx), "default": pf(dv), "cc": int(cc),
                       "valueType": int(vt), "isDiscrete": disc == "true"})
    m2 = re.search(r"kParamLaws \{\{(.*?)\}\};", txt, re.S)
    laws = []
    for row in re.finditer(r"\{\s*([^{}]+)\}", m2.group(1)):
        f = [x.strip() for x in row.group(1).split(",")]
        if len(f) < 15:
            continue
        laws.append({"wireMin": pf(f[0]), "wireMax": pf(f[1]), "wireZeroCenter": pf(f[2]),
                     "domainMin": pf(f[6]), "domainMax": pf(f[7]), "curveP0": pf(f[8]), "curveP1": pf(f[9]),
                     "curveType": int(f[13].strip().rstrip("uU")), "hasWireZeroCenter": f[14].strip() == "true"})
    assert len(params) == 71 and len(laws) == 71
    lt = (SRC / "Sys1mLutTables.gen.h").read_text(encoding="utf-8")
    def arr(name):
        mm = re.search(name + r" \{\{(.*?)\}\};", lt, re.S)
        return [pf(x) for x in re.findall(r"[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?f?", mm.group(1))]
    luts = {"lpf_cutoff": arr("kSys1mLpfCutoffLut"), "lfo_rate": arr("kSys1mLfoRateLut")}
    return params, laws, luts


PARAMS, LAWS, LUTS = load_registry()
BY_ID = {p["id"]: p for p in PARAMS}
BY_CC = {}
for p in PARAMS:
    if p["cc"] >= 0 and p["cc"] not in BY_CC:
        BY_CC[p["cc"]] = p


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lut_eval(lut, t):
    t = clamp(t, 0, 1)
    pos = t * (len(lut) - 1)
    i = int(pos)
    if i + 1 >= len(lut):
        return lut[-1]
    return lut[i] + (pos - i) * (lut[i + 1] - lut[i])


def norm_to_domain(idx, t, lut=None):
    law = LAWS[idx]
    t = clamp(t, 0.0, 1.0)
    if law["curveType"] == 5 and lut:
        return lut_eval(lut, t)
    dmin, dmax = law["domainMin"], law["domainMax"]
    p0 = law["curveP0"] if law["curveP0"] > 0 else (dmin if dmin > 0 else 1.0)
    p1 = law["curveP1"] if law["curveP1"] != 0 else (math.log(dmax / dmin) if dmin > 0 and dmax > dmin else 1.0)
    phys = dmin + t * (dmax - dmin)
    ct = law["curveType"]
    if ct == 1:
        exp1 = p0 * math.exp(p1)
        if abs(p0 - dmin) <= 1e-4 and abs(exp1 - dmax) / max(1.0, abs(dmax)) <= 0.02:
            phys = p0 * math.exp(p1 * t)
        else:
            den = math.exp(p1) - 1.0
            phys = dmin + (((math.exp(p1 * t) - 1.0) / den) if abs(den) > 1e-9 else t) * (dmax - dmin)
    elif ct == 2:
        phys = dmin + (t ** p1) * (dmax - dmin)
    elif ct == 3 and dmin < 0 < dmax:
        if abs(t - 0.5) < 1e-7:
            return 0.0
        phys = dmin * ((0.5 - t) / 0.5) if t < 0.5 else dmax * ((t - 0.5) / 0.5)
    return clamp(phys, min(dmin, dmax), max(dmin, dmax))


def dom_to_host_norm(idx, d):
    p = PARAMS[idx]
    span = p["max"] - p["min"]
    return clamp((d - p["min"]) / span if abs(span) > 1e-12 else 0.0, 0.0, 1.0)


def cc_to_host_norm(idx, cc):
    p = PARAMS[idx]
    law = LAWS[idx]
    if p["valueType"] == 2:
        mx = int(p["max"])
        opt = (1 if cc < 42 else (2 if cc < 85 else 0)) if p["id"] == "voice_mode" else (cc * mx + 63) // 127
        return dom_to_host_norm(idx, float(clamp(opt, 0, mx)))
    if p["valueType"] == 3:
        thr = 1 if cc in (105, 106) else 64
        return dom_to_host_norm(idx, 1.0 if cc >= thr else 0.0)
    if law["hasWireZeroCenter"] and law["domainMin"] < 0 < law["domainMax"]:
        zc = law["wireZeroCenter"]
        if abs(cc - zc) < 1e-6:
            d = 0.0
        elif cc > zc:
            d = min(law["domainMax"], law["domainMax"] * ((cc - zc) / max(1.0, law["wireMax"] - zc)))
        else:
            eff_min = 1.0 if (law["wireMin"] == 0.0 and zc == 64.0) else law["wireMin"]
            d = max(law["domainMin"], law["domainMin"] * ((zc - max(eff_min, cc)) / max(1.0, zc - eff_min)))
        return dom_to_host_norm(idx, d)
    return dom_to_host_norm(idx, norm_to_domain(idx, cc / 127.0, LUTS.get(p["id"])))


def load_takes():
    takes = []
    for f in sorted(AUD.glob("recipe_p*.json")):
        takes.extend(json.loads(f.read_text(encoding="utf-8")).get("takes", []))
    return takes


def take_ccs(take):
    return {int(x["cc"]): int(x["value"]) for x in take.get("midiCc", []) if "cc" in x and "value" in x}


def events_for(take, transpose=0):
    ev = take.get("midiEvents")
    if ev:
        out = []
        for e in ev:
            e2 = dict(e)
            if e2.get("type") in ("noteOn", "noteOff") and "note" in e2:
                e2["note"] = int(e2["note"]) + transpose
            out.append(e2)
        return out
    out = []
    note = int(take.get("midiNote", 36)) + transpose
    vel = int(take.get("velocity", 100))
    dur = float(take.get("durSec", 1.0))
    on = float(take.get("startSec", 0.02))
    off = float(take.get("noteOffSec", 0.6))
    out.append({"tSec": on, "type": "noteOn", "note": note, "velocity": vel})
    if 0 < off < dur - 0.01:
        out.append({"tSec": off, "type": "noteOff", "note": note, "velocity": 0})
    return out


def render_rcli(take, out: Path) -> None:
    if out.exists() and out.stat().st_size > 1000:
        return
    cmd = [str(RCLI), "--sr", "96000", "--dur-sec", str(take.get("durSec", 1.0)),
           "--midi-note", str(take.get("midiNote", 36)), "--note-off-sec", str(take.get("noteOffSec", 0.6)),
           "--velocity", str(take.get("velocity", 100)), "--transpose-st", "24", "--out", str(out)]
    for cc, val in sorted(take_ccs(take).items()):
        cmd += ["--midi-cc", f"{cc}={val}"]
    if take.get("midiEvents"):
        cmd += ["--midi-events-json", json.dumps(take["midiEvents"])]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError(f"RenderCli failed {take['id']}: {proc.returncode} {proc.stderr[:300]}")


def vst_params_for_take(take):
    vals = {p["index"]: dom_to_host_norm(p["index"], p["default"]) for p in PARAMS}
    if take["id"].startswith("f2_amp_"):
        pass
    for cc, val in sorted(take_ccs(take).items()):
        if cc in (1, 11, 64):
            continue
        p = BY_CC.get(cc)
        if p:
            vals[p["index"]] = cc_to_host_norm(p["index"], val)
    return sorted(vals.items())


def render_vst(take, out: Path) -> None:
    if out.exists() and out.stat().st_size > 1000:
        return
    cmd = [str(CLI), "vst3", "render", "--plugin", str(VST), "--sr", "96000",
           "--dur-sec", str(take.get("durSec", 1.0)),
           "--midi-note", str(int(take.get("midiNote", 36)) + 24),
           "--note-off-sec", str(take.get("noteOffSec", 0.6)),
           "--velocity", str(int(take.get("velocity", 100))),
           "--out", str(out), "--format", "json"]
    for idx, t in vst_params_for_take(take):
        cmd += ["--param", f"#{idx}={t:.6f}"]
    if take.get("midiEvents"):
        cmd += ["--midi-events-json", json.dumps(events_for(take, 24))]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError(f"VST3 render failed {take['id']}: {proc.returncode} {proc.stderr[:300]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--skip-vst", action="store_true")
    ap.add_argument("--skip-rcli", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.force:
        for d in (OUT_R, OUT_V):
            d.mkdir(parents=True, exist_ok=True)
            for f in d.glob("*.wav"):
                f.unlink()
    OUT_R.mkdir(parents=True, exist_ok=True)
    OUT_V.mkdir(parents=True, exist_ok=True)
    takes = load_takes()
    if args.only:
        takes = [t for t in takes if any(o in t["id"] for o in args.only)]
    okr = okv = fr = fv = 0
    for i, t in enumerate(takes):
        tid = t["id"]
        if not args.skip_rcli:
            try:
                render_rcli(t, OUT_R / f"{tid}.wav"); okr += 1
            except Exception as e:
                fr += 1; print("RCLI FAIL", tid, e, flush=True)
        if not args.skip_vst:
            try:
                render_vst(t, OUT_V / f"{tid}.wav"); okv += 1
            except Exception as e:
                fv += 1; print("VST FAIL", tid, e, flush=True)
        if (i + 1) % 20 == 0:
            print(f"progress {i+1}/{len(takes)} rcli ok={okr} fail={fr} vst ok={okv} fail={fv}", flush=True)
    print(f"DONE takes={len(takes)} rcli ok={okr} fail={fr} vst ok={okv} fail={fv}", flush=True)


if __name__ == "__main__":
    main()
