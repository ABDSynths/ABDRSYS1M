#!/usr/bin/env node
/**
 * @file build_factory_abdbank.mjs
 * @brief Clean-room .abdbank v2 generator for ABDRSYS1M (0 fake WAVs) + EmbeddedFactoryBank.gen.h.
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { packZipStored } from '../../ABDShared/Scripts/banks/generate_micro_fixture.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..');
const SUITE = path.resolve(REPO, '..');

const PRESETS = [
  ['Init ACB Saw', 'Init', 0, { lpf_cutoff: 21000 }],
  ['SuperSaw Anthem', 'Lead', 1, { osc1_wave: 3, osc1_color: 72, osc2_wave: 3, osc2_color: 65, osc2_fine: 14, mix_osc1: 85, mix_osc2: 80, lpf_cutoff: 7400, lpf_res: 22, filter_env_depth: 35, filter_decay: 0.55, filter_sustain: 45, amp_release: 0.42, delay_level: 28, reverb_level: 35 }],
  ['SH Sub Bass', 'Bass', 2, { voice_mode: 1, osc1_wave: 1, osc1_color: 25, osc1_range: 2, mix_osc1: 82, mix_sub: 85, sub_type: 1, lpf_cutoff: 330, lpf_res: 35, filter_env_depth: 55, filter_decay: 0.25, filter_sustain: 15, amp_release: 0.14 }],
  ['Dual Chorus Pad', 'Pad', 3, { osc1_wave: 3, osc1_color: 55, osc2_wave: 2, osc2_fine: -11, mix_osc1: 72, mix_osc2: 70, lpf_cutoff: 1320, lpf_type: 1, filter_attack: 0.55, filter_decay: 0.85, filter_sustain: 55, amp_attack: 0.48, amp_release: 0.95, lfo_rate: 0.42, lfo_pitch_depth: 8, reverb_level: 52, reverb_type: 3 }],
  ['Acid 303 Squelch', 'Bass', 2, { voice_mode: 1, legato: 1, portamento: 0.12, osc1_range: 2, lpf_cutoff: 190, lpf_res: 82, filter_env_depth: 78, filter_decay: 0.24, filter_sustain: 0, amp_crusher: 18, amp_tone: 25 }],
  ['Hard Sync Screamer', 'Lead', 1, { osc2_range: 4, osc2_sync: 1, osc2_coarse: 7, mix_osc1: 35, mix_osc2: 88, pitch_env_depth: 12, pitch_env_decay: 0.35, lpf_cutoff: 5274, lpf_res: 30, delay_level: 25 }],
  ['Cross-Mod Lead', 'Lead', 1, { osc1_cross_mod: 48, osc2_range: 4, osc2_fine: 5, mix_osc1: 85, mix_osc2: 35, lpf_cutoff: 3600, filter_env_depth: 42, filter_decay: 0.32, amp_release: 0.28, delay_level: 30, reverb_level: 24 }],
  ['Ring Mod Bell', 'Pluck', 4, { osc1_wave: 2, osc2_wave: 2, osc2_range: 4, osc2_coarse: 7, osc2_ring: 1, mix_osc1: 20, mix_osc2: 90, lpf_cutoff: 5900, amp_decay: 0.65, amp_sustain: 0, amp_release: 0.60, reverb_level: 48, reverb_type: 4 }],
  ['Logic Op Pluck', 'Pluck', 4, { osc1_variant: 1, osc1_wave: 1, osc1_color: 62, osc1_color_mod: 3, mix_osc1: 88, lpf_cutoff: 1860, filter_env_depth: 52, filter_decay: 0.22, filter_sustain: 8, amp_decay: 0.32, amp_sustain: 0, amp_release: 0.25, delay_level: 36 }],
  ['Vowel Formant Choir', 'Pad', 3, { osc1_variant: 1, osc1_wave: 4, osc1_color: 35, osc1_color_mod: 1, lfo_wave: 1, lfo_rate: 0.52, mix_osc1: 82, lpf_cutoff: 2350, lpf_type: 1, amp_attack: 0.38, amp_release: 0.72, reverb_level: 50 }],
  ['FM Keys', 'Keys', 4, { osc1_variant: 1, osc1_wave: 2, osc1_color: 58, osc1_color_mod: 4, mix_osc1: 85, lpf_cutoff: 4690, amp_decay: 0.55, amp_sustain: 18, amp_release: 0.34, reverb_level: 32 }],
  ['ACB Cowbell', 'FX', 5, { osc1_variant: 1, osc1_wave: 5, osc1_color: 45, mix_osc1: 90, hpf_cutoff: 120, lpf_cutoff: 4180, amp_decay: 0.20, amp_sustain: 0, amp_release: 0.18 }],
  ['Noise Saw Hoover', 'Lead', 1, { voice_mode: 2, osc1_variant: 1, osc1_wave: 0, osc1_color: 65, osc2_wave: 3, osc2_range: 2, mix_osc1: 78, mix_osc2: 68, pitch_env_depth: -5, pitch_env_attack: 0.22, pitch_env_decay: 0.45, lpf_cutoff: 2960, reverb_level: 40 }],
  ['Crusher Industrial', 'FX', 5, { osc1_wave: 1, osc2_fine: 25, mix_osc1: 80, mix_osc2: 75, mix_noise: 35, amp_crusher: 58, amp_tone: 40, lpf_cutoff: 4180, lpf_res: 45 }],
  ['Mono Filter FM', 'Modular', 6, { voice_mode: 1, jack_filter_lfo_in: 2, osc1_wave: 2, osc2_range: 2, mix_osc1: 86, lpf_cutoff: 1320, lpf_res: 52, lfo_filter_depth: 65 }],
  ['Pre-VCF Feedback', 'Modular', 6, { voice_mode: 1, jack_ext_in: 3, mix_osc1: 78, mix_sub: 72, lpf_cutoff: 740, lpf_res: 62, filter_env_depth: 45, filter_decay: 0.30, amp_tone: -15 }],
  ['Post-VCA Overdrive', 'Modular', 6, { voice_mode: 1, jack_ext_in: 8, osc1_wave: 1, osc1_color: 30, mix_osc1: 74, mix_sub: 82, lpf_cutoff: 520, lpf_res: 55, filter_env_depth: 50 }],
  ['Audio-Rate VCA Chop', 'Modular', 6, { voice_mode: 1, jack_amp_env_in: 2, osc2_wave: 1, osc2_range: 1, mix_osc1: 85, lpf_cutoff: 5274 }],
  ['Chaos S&H Matrix', 'Modular', 6, { voice_mode: 1, lfo_wave: 5, lfo_rate: 12.0, lfo_filter_depth: 55, lfo_pitch_depth: 14, osc1_color_mod: 1, osc1_wave: 1, mix_osc1: 80, lpf_cutoff: 830.28125, lpf_res: 68, delay_level: 45 }],
  ['Unison Reese Bass', 'Bass', 2, { voice_mode: 2, osc1_range: 2, osc2_range: 2, osc2_fine: 18, mix_osc1: 82, mix_osc2: 82, lpf_cutoff: 415, lpf_res: 28, filter_env_depth: 35 }],
  ['Warm Analog Brass', 'Brass', 3, { osc2_fine: 7, mix_osc1: 78, mix_osc2: 78, lpf_cutoff: 466, filter_env_depth: 62, filter_attack: 0.14, filter_decay: 0.45, filter_sustain: 45, amp_attack: 0.10, amp_release: 0.34, reverb_level: 28 }],
  ['Lush Plate Strings', 'Pad', 3, { osc1_wave: 3, osc1_color: 45, osc2_wave: 4, osc2_color: 50, osc2_fine: -9, mix_osc1: 75, mix_osc2: 72, lpf_cutoff: 2640, lpf_type: 1, amp_attack: 0.58, amp_release: 0.98, reverb_type: 4, reverb_level: 56 }],
  ['Stereo Delay Pluck', 'Pluck', 4, { osc1_wave: 2, osc1_color: 45, osc2_wave: 1, osc2_range: 4, mix_osc1: 82, mix_osc2: 42, lpf_cutoff: 588, filter_env_depth: 65, filter_decay: 0.20, filter_sustain: 0, amp_decay: 0.25, amp_sustain: 0, amp_release: 0.22, delay_type: 2, delay_time: 180, delay_level: 48 }],
  ['Sub-2 Oct Dub', 'Bass', 2, { voice_mode: 1, osc1_wave: 2, mix_osc1: 55, mix_sub: 95, sub_type: 0, lpf_cutoff: 233, lpf_res: 18, delay_type: 1, delay_time: 250, delay_level: 42, reverb_level: 30 }],
];

const coverPath = path.join(SUITE, 'ABDShared', 'Assets', 'models', 'thumbs', 'roland-system1m.webp');
const coverBytes = fs.existsSync(coverPath) ? fs.readFileSync(coverPath) : null;

const bankManifest = {
  schemaVersion: 2,
  formatId: 'abdbank_v2',
  packaging: 'portable',
  modelId: 'roland_system1m',
  bankName: 'Roland SYSTEM-1m Clean-Room Factory',
  author: 'ABDSynths',
  compatibleEngines: ['sys1m_synth'],
  presetCount: PRESETS.length,
  presetNames: PRESETS.map(([name]) => name),
  hasCover: Boolean(coverBytes),
};

const bankPatches = {
  schemaVersion: 2,
  modelId: 'roland_system1m',
  presets: PRESETS.map(([name, category, categoryId, params], i) => ({
    id: `sys1m_${String(i + 1).padStart(3, '0')}`,
    index: i,
    name,
    category,
    categoryId,
    params,
  })),
};

const entries = [
  ['manifest.json', JSON.stringify(bankManifest, null, 2)],
  ['patches/bank.json', JSON.stringify(bankPatches, null, 2)],
];
if (coverBytes) entries.push(['cover.webp', coverBytes]);

const bytes = packZipStored(entries);
const sha256 = crypto.createHash('sha256').update(bytes).digest('hex');

for (const dst of [
  path.join(REPO, 'Tests', 'fixtures', 'Roland_System1m.abdbank'),
  path.join(SUITE, 'ABDFactoryBanks', 'light', 'ABDRSYS1M', 'Roland_System1m.abdbank'),
]) {
  fs.mkdirSync(path.dirname(dst), { recursive: true });
  fs.writeFileSync(dst, bytes);
}

const catPath = path.join(SUITE, 'ABDFactoryBanks', 'factory_banks_catalog.json');
if (fs.existsSync(catPath)) {
  const cat = JSON.parse(fs.readFileSync(catPath, 'utf8'));
  cat.seeds = [...(cat.seeds || []).filter((s) => s.productId !== 'abdrsys1m'), {
    productId: 'abdrsys1m', modelFolder: 'ABDRSYS1M', fileName: 'Roland_System1m.abdbank',
    tier: 'light', sizeBytes: bytes.length, sha256, seedRelPath: 'light/ABDRSYS1M/Roland_System1m.abdbank',
  }];
  fs.writeFileSync(catPath, JSON.stringify(cat, null, 2) + '\n', 'utf8');
}

const hexRows = [];
for (let i = 0; i < bytes.length; i += 16) {
  hexRows.push('    ' + Array.from(bytes.subarray(i, i + 16), (b) => `0x${b.toString(16).padStart(2, '0')}u`).join(', ') + (i + 16 < bytes.length ? ',' : ''));
}
const genH = [
  '// AUTO-GENERATED FILE — DO NOT EDIT MANUALLY.',
  '// Source: Scripts/build_factory_abdbank.mjs',
  '#pragma once',
  '#include <array>',
  '#include <cstdint>',
  'namespace ABDRSYS1M::Registry {',
  `inline constexpr std::array<std::uint8_t, ${bytes.length}> kRolandSystem1mAbdbank {{`,
  ...hexRows,
  '}};',
  '} // namespace ABDRSYS1M::Registry',
  '',
].join('\n');
fs.writeFileSync(path.join(REPO, 'Source', 'Generated', 'EmbeddedFactoryBank.gen.h'), genH, 'utf8');
console.log(`Built Roland_System1m.abdbank v2 (${bytes.length} bytes, sha256=${sha256.slice(0, 12)}) + EmbeddedFactoryBank.gen.h`);
