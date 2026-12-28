import { MidiTranslationEngine } from '@abdsynths/shared/contracts/MidiTranslationEngine.ts';
import { PARAMETERS_SPEC } from '../contracts/registry.gen.js';
import { buildDefaultSys1mState } from './sys1mPrmCodec.js';

const HEADER = 'KoaBankFile00002PG-SYSTEM1';
const RECORD_SIZE = 683;
const SLOT_COUNT = 64;
const PARAM_OFFSET = 43;

const PARAM_META = new Map(PARAMETERS_SPEC.parameters.map((p) => [p.id, p]));
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

// Exact 64-slot nibble order at record offset 43 + 2 * k (verified against SYSTEM1_PATCH*.PRM)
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

const PREFIX_CATEGORIES = {
  LD: ['Lead', 1], BS: ['Bass', 2], PD: ['Pad', 3], BR: ['Brass', 3],
  SY: ['Synth', 4], DR: ['Drums', 5], FX: ['FX', 5], SQ: ['Seq', 6],
};

function toBytes(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  return new Uint8Array(0);
}

function classifyName(name) {
  const m = /^([A-Z]{2})\s+/.exec(name);
  return (m && PREFIX_CATEGORIES[m[1]]) || ['Preset', 0];
}

function decodeBipolarNorm(v) {
  return v === 128 ? 0.5 : v < 128 ? (0.5 * v) / 128 : 0.5 + (0.5 * (v - 128)) / 127;
}

export function isSys1mKoaBin(input) {
  const bytes = toBytes(input);
  if (bytes.length < HEADER.length + RECORD_SIZE) return false;
  for (let i = 0; i < HEADER.length; i += 1) {
    if (bytes[i] !== HEADER.charCodeAt(i)) return false;
  }
  return true;
}

function decodeRecord(rec, slotIdx) {
  const name = new TextDecoder('ascii').decode(rec.subarray(0, 16)).trim();
  const isEmpty = !name || /^-{3,}$/.test(name);
  const state = buildDefaultSys1mState();
  const readNibbleByte = (k) => ((rec[PARAM_OFFSET + 2 * k] & 0x0f) << 4) | (rec[PARAM_OFFSET + 2 * k + 1] & 0x0f);
  const patLevSw = readNibbleByte(61);

  for (let k = 0; k < KOA_SLOTS.length; k += 1) {
    const [id, kind] = KOA_SLOTS[k];
    if (!id || kind === 'skip' || kind === 'patlevsw') continue;
    const meta = PARAM_META.get(id);
    if (!meta) continue;
    const v = readNibbleByte(k);
    if (kind === 'u8') {
      state[id] = MidiTranslationEngine.evalNormalizedToDomain(meta, clamp(v / 255, 0, 1));
    } else if (kind === 'bipolar') {
      state[id] = MidiTranslationEngine.evalNormalizedToDomain(meta, clamp(decodeBipolarNorm(v), 0, 1));
    } else if (kind === 'enum') {
      state[id] = clamp(v, meta.domainMin, meta.domainMax);
    } else if (kind === 'bool') {
      state[id] = v !== 0 ? 1 : 0;
    } else if (kind === 'coarse11') {
      state[id] = clamp(v - 11, meta.domainMin, meta.domainMax);
    } else if (kind === 'bend1') {
      state[id] = clamp(v + 1, meta.domainMin, meta.domainMax);
    } else if (kind === 'patlev' && patLevSw !== 0) {
      state[id] = MidiTranslationEngine.evalNormalizedToDomain(meta, clamp(decodeBipolarNorm(v), 0, 1));
    }
  }

  const [category, categoryId] = classifyName(name);
  return {
    isEmpty,
    preset: {
      id: `sys1m_bin_${String(slotIdx + 1).padStart(2, '0')}`,
      index: slotIdx,
      name: name || `Slot ${slotIdx + 1}`,
      category,
      categoryId,
      params: state,
    },
  };
}

export function parseSys1mKoaBin(input, { includeEmpty = false, bankName = '' } = {}) {
  const bytes = toBytes(input);
  if (!isSys1mKoaBin(bytes)) return { ok: false, bankName: '', presets: [] };
  const presets = [];
  const maxSlots = Math.min(SLOT_COUNT, Math.floor((bytes.length - HEADER.length) / RECORD_SIZE));
  for (let i = 0; i < maxSlots; i += 1) {
    const start = HEADER.length + i * RECORD_SIZE;
    const { isEmpty, preset } = decodeRecord(bytes.subarray(start, start + RECORD_SIZE), i);
    if (isEmpty && !includeEmpty) continue;
    preset.index = presets.length;
    presets.push(preset);
  }
  return {
    ok: presets.length > 0,
    bankName: bankName || 'Roland SYSTEM-1 Bank',
    presets,
  };
}
