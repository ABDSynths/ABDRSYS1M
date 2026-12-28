#!/usr/bin/env node
/**
 * @file convert_roland_bin_to_abdbank.mjs
 * @brief Converts Roland SYSTEM-1 KoaBankFile00002 (.bin) banks into local .abdbank v2 archives.
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { lutValueAt } from '../../ABDShared/Contracts/lutRegistry.js';
import { packZipStored } from '../../ABDShared/Scripts/banks/generate_micro_fixture.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SUITE = path.resolve(HERE, '..', '..');
const HEADER = 'KoaBankFile00002PG-SYSTEM1';
const RECORD_SIZE = 683;

const KOA_SLOTS = [
  ['lfo_wave', 'enum'], ['lfo_fade_time', 'u8'], ['lfo_rate', 'u8'],
  ['lfo_pitch_depth', 'bipolar'], ['lfo_filter_depth', 'bipolar'], ['lfo_amp_depth', 'bipolar'], ['lfo_key_trig', 'bool'],
  ['osc1_wave', 'enum'], ['osc1_color', 'u8'], ['osc1_color_mod', 'enum'], ['osc1_range', 'enum'], ['osc1_cross_mod', 'u8'],
  ['osc2_wave', 'enum'], ['osc2_color', 'u8'], ['osc2_color_mod', 'enum'], ['osc2_range', 'enum'],
  ['osc2_fine', 'bipolar'], ['osc2_ring', 'bool'], ['osc2_sync', 'bool'], ['osc2_coarse', 'coarse11'],
  ['mix_osc1', 'u8'], ['mix_osc2', 'u8'], ['mix_sub', 'u8'], ['mix_noise', 'u8'],
  ['sub_type', 'bool'], ['noise_type', 'bool'],
  ['pitch_env_depth', 'bipolar'], ['pitch_env_attack', 'u8'], ['pitch_env_decay', 'u8'],
  ['lpf_cutoff', 'u8'], ['lpf_type', 'bool'], ['lpf_res', 'u8'], ['hpf_cutoff', 'u8'],
  ['filter_env_depth', 'bipolar'], ['filter_attack', 'u8'], ['filter_decay', 'u8'],
  ['filter_sustain', 'u8'], ['filter_release', 'u8'], ['filter_key_follow', 'bipolar'],
  ['amp_attack', 'u8'], ['amp_decay', 'u8'], ['amp_sustain', 'u8'], ['amp_release', 'u8'],
  ['amp_tone', 'bipolar'], ['amp_crusher', 'u8'],
  ['reverb_level', 'u8'], ['delay_level', 'u8'], ['delay_time', 'u8'],
  ['portamento', 'u8'], ['legato', 'bool'], ['voice_mode', 'enum'],
  ['bend_range', 'bend1'], ['mod_assign', 'enum'], ['tempo_sync', 'bool'],
  [null, 'skip'], [null, 'skip'], [null, 'skip'], [null, 'skip'], [null, 'skip'], [null, 'skip'],
  ['patch_level_db', 'patlev'], [null, 'patlevsw'], ['osc1_variant', 'bool'], ['osc2_variant', 'bool'],
];

const BANK_NAMES = {
  '1 Preset.bin': ['Roland_System1_Bank1_Mix.abdbank', 'Roland SYSTEM-1 Bank 1 (Mix)'],
  '2 Preset.bin': ['Roland_System1_Bank2_Bass.abdbank', 'Roland SYSTEM-1 Bank 2 (Bass)'],
  '3 Preset.bin': ['Roland_System1_Bank3_Lead.abdbank', 'Roland SYSTEM-1 Bank 3 (Lead)'],
  '4 Preset.bin': ['Roland_System1_Bank4_Pad.abdbank', 'Roland SYSTEM-1 Bank 4 (Pad)'],
  '5 Preset.bin': ['Roland_System1_Bank5_Synth.abdbank', 'Roland SYSTEM-1 Bank 5 (Synth)'],
  '6 Preset.bin': ['Roland_System1_Bank6_DrumsFX.abdbank', 'Roland SYSTEM-1 Bank 6 (Drums & FX)'],
  '7 Preset.bin': ['Roland_System1_Bank7_Seq.abdbank', 'Roland SYSTEM-1 Bank 7 (Seq)'],
};

const PREFIX_CAT = { LD: ['Lead', 1], BS: ['Bass', 2], PD: ['Pad', 3], BR: ['Brass', 3], SY: ['Synth', 4], DR: ['Drums', 5], FX: ['FX', 5], SQ: ['Seq', 6] };
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function evalDomain(meta, tRaw) {
  const t = clamp(Number.isFinite(tRaw) ? tRaw : 0, 0, 1);
  const { curve = 'Linear', domainMin = 0, domainMax = 1, curveP0, curveP1, lutId } = meta;
  if (curve === 'Lut' && lutId) return clamp(lutValueAt(lutId, t), domainMin, domainMax);
  const p0 = curveP0 > 0 ? curveP0 : (domainMin > 0 ? domainMin : 1);
  const p1 = curveP1 && curveP1 !== 0 ? curveP1 : (domainMin > 0 && domainMax > domainMin ? Math.log(domainMax / domainMin) : 1);
  if (curve === 'Exp') {
    const expOne = p0 * Math.exp(p1);
    if (Math.abs(p0 - domainMin) <= 1e-4 && Math.abs(expOne - domainMax) / Math.max(1, Math.abs(domainMax)) <= 0.02) {
      return clamp(p0 * Math.exp(p1 * t), domainMin, domainMax);
    }
    const d = Math.exp(p1) - 1;
    return clamp(domainMin + (Math.abs(d) > 1e-9 ? (Math.exp(p1 * t) - 1) / d : t) * (domainMax - domainMin), domainMin, domainMax);
  }
  if (curve === 'Pow') return clamp(domainMin + Math.pow(t, p1) * (domainMax - domainMin), domainMin, domainMax);
  if (curve === 'SymBipolar' && domainMin < 0 && domainMax > 0) {
    if (Math.abs(t - 0.5) < 1e-7) return 0;
    return clamp(t < 0.5 ? domainMin * ((0.5 - t) / 0.5) : domainMax * ((t - 0.5) / 0.5), domainMin, domainMax);
  }
  return clamp(domainMin + t * (domainMax - domainMin), domainMin, domainMax);
}

function decodeBin(bytes, spec) {
  if (bytes.subarray(0, HEADER.length).toString('ascii') !== HEADER) return [];
  const metaMap = new Map(spec.parameters.map((p) => [p.id, p]));
  const defaults = Object.fromEntries(spec.parameters.map((p) => [p.id, p.default]));
  const presets = [];
  for (let i = 0; i < 64 && HEADER.length + (i + 1) * RECORD_SIZE <= bytes.length; i += 1) {
    const rec = bytes.subarray(HEADER.length + i * RECORD_SIZE, HEADER.length + (i + 1) * RECORD_SIZE);
    const name = rec.subarray(0, 16).toString('ascii').trim();
    if (!name || /^-{3,}$/.test(name)) continue;
    const params = { ...defaults };
    const rb = (k) => ((rec[43 + 2 * k] & 0x0f) << 4) | (rec[43 + 2 * k + 1] & 0x0f);
    const patSw = rb(61);
    for (let k = 0; k < KOA_SLOTS.length; k += 1) {
      const [id, kind] = KOA_SLOTS[k];
      if (!id || kind === 'skip' || kind === 'patlevsw') continue;
      const meta = metaMap.get(id);
      if (!meta) continue;
      const v = rb(k);
      const bi = v === 128 ? 0.5 : v < 128 ? (0.5 * v) / 128 : 0.5 + (0.5 * (v - 128)) / 127;
      if (kind === 'u8') params[id] = evalDomain(meta, v / 255);
      else if (kind === 'bipolar' || (kind === 'patlev' && patSw !== 0)) params[id] = evalDomain(meta, bi);
      else if (kind === 'enum') params[id] = clamp(v, meta.domainMin, meta.domainMax);
      else if (kind === 'bool') params[id] = v !== 0 ? 1 : 0;
      else if (kind === 'coarse11') params[id] = clamp(v - 11, meta.domainMin, meta.domainMax);
      else if (kind === 'bend1') params[id] = clamp(v + 1, meta.domainMin, meta.domainMax);
    }
    const m = /^([A-Z]{2})\s+/.exec(name);
    const [category, categoryId] = (m && PREFIX_CAT[m[1]]) || ['Preset', 0];
    presets.push({ id: `sys1m_bin_${String(presets.length + 1).padStart(3, '0')}`, index: presets.length, name, category, categoryId, params });
  }
  return presets;
}

const args = process.argv.slice(2);
const arg = (flag, fallback) => { const idx = args.indexOf(flag); return idx >= 0 && args[idx + 1] ? args[idx + 1] : fallback; };
const inDir = arg('--in', 'C:\\Program Files\\Roland\\SYSTEM-1\\Patch');
const outDir = arg('--out', path.join(SUITE, 'WORKING FOLDER', 'ABDSynths', 'ABDRSYS1M', 'Banks', 'User'));
const spec = JSON.parse(fs.readFileSync(path.join(SUITE, 'ABDShared', 'Contracts', 'roland_system1m_parameter_spec.json'), 'utf8'));
const coverPath = path.join(SUITE, 'ABDShared', 'Assets', 'models', 'thumbs', 'roland-system1m.webp');
const coverBytes = fs.existsSync(coverPath) ? fs.readFileSync(coverPath) : null;

const sources = fs.statSync(inDir).isDirectory()
  ? fs.readdirSync(inDir).filter((f) => /\.bin$/i.test(f)).sort().map((f) => path.join(inDir, f))
  : [inDir];
fs.mkdirSync(outDir, { recursive: true });
let total = 0;
for (const src of sources) {
  const base = path.basename(src);
  const presets = decodeBin(fs.readFileSync(src), spec);
  if (presets.length === 0) continue;
  const [outName, bankName] = BANK_NAMES[base] || [`${path.parse(base).name.replace(/[^A-Za-z0-9_-]/g, '_')}.abdbank`, `Roland ${path.parse(base).name}`];
  const manifest = {
    schemaVersion: 2, formatId: 'abdbank_v2', packaging: 'portable', modelId: 'roland_system1m',
    bankName, author: 'Roland', compatibleEngines: ['sys1m_synth'],
    presetCount: presets.length, presetNames: presets.map((p) => p.name), hasCover: Boolean(coverBytes),
  };
  const entries = [
    ['manifest.json', JSON.stringify(manifest, null, 2)],
    ['patches/bank.json', JSON.stringify({ schemaVersion: 2, modelId: 'roland_system1m', presets }, null, 2)],
  ];
  if (coverBytes) entries.push(['cover.webp', coverBytes]);
  fs.writeFileSync(path.join(outDir, outName), packZipStored(entries));
  total += presets.length;
  console.log(`${base} -> ${outName} (${presets.length} presets)`);
}
console.log(`Total converted: ${total} presets across ${sources.length} banks -> ${outDir}`);
