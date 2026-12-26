import { MidiTranslationEngine } from '@abdsynths/shared/contracts/MidiTranslationEngine.ts';
import { PARAMETERS_SPEC } from '../contracts/registry.gen.js';

const PARAM_META = new Map(PARAMETERS_SPEC.parameters.map((p) => [p.id, p]));

const PRM_MAP = [
  ['LFO_WAVE', 'lfo_wave', 2], ['LFO_FADE', 'lfo_fade_time', 0], ['LFO_RATE', 'lfo_rate', 0],
  ['LFO_PITCH', 'lfo_pitch_depth', 1], ['LFO_FLT', 'lfo_filter_depth', 1], ['LFO_AMP', 'lfo_amp_depth', 1],
  ['LFO_TRIG', 'lfo_key_trig', 3],
  ['OSC1_WAVE', 'osc1_wave', 2], ['OSC1_COLOR', 'osc1_color', 0], ['OSC1_MOD', 'osc1_color_mod', 2],
  ['OSC1_RANGE', 'osc1_range', 2], ['OSC1_CRS_MOD', 'osc1_cross_mod', 0], ['OSC1_EX', 'osc1_variant', 3],
  ['OSC2_WAVE', 'osc2_wave', 2], ['OSC2_COLOR', 'osc2_color', 0], ['OSC2_MOD', 'osc2_color_mod', 2],
  ['OSC2_RANGE', 'osc2_range', 2], ['OSC2_TUNE', 'osc2_fine', 1], ['OSC2_COARSE', 'osc2_coarse', 2],
  ['OSC2_RING', 'osc2_ring', 3], ['OSC2_SYNC', 'osc2_sync', 3], ['OSC2_EX', 'osc2_variant', 3],
  ['MIX_OSC1', 'mix_osc1', 0], ['MIX_OSC2', 'mix_osc2', 0], ['MIX_SUB_OSC', 'mix_sub', 0],
  ['MIX_NOISE', 'mix_noise', 0], ['MIX_OSC_TYPE', 'sub_type', 3], ['MIX_NOISE_TYPE', 'noise_type', 3],
  ['PIT_ENV', 'pitch_env_depth', 1], ['PIT_ATK', 'pitch_env_attack', 0], ['PIT_DCY', 'pitch_env_decay', 0],
  ['FLT_LPF', 'lpf_cutoff', 0], ['FLT_TYPE', 'lpf_type', 3], ['FLT_RESO', 'lpf_res', 0],
  ['FLT_HPF', 'hpf_cutoff', 0], ['FLT_ENV', 'filter_env_depth', 1], ['FLT_ATK', 'filter_attack', 0],
  ['FLT_DCY', 'filter_decay', 0], ['FLT_SUS', 'filter_sustain', 0], ['FLT_REL', 'filter_release', 0],
  ['FLT_KEY', 'filter_key_follow', 1],
  ['AMP_ATK', 'amp_attack', 0], ['AMP_DCY', 'amp_decay', 0], ['AMP_SUS', 'amp_sustain', 0],
  ['AMP_REL', 'amp_release', 0], ['AMP_TONE', 'amp_tone', 1], ['CRUSHER', 'amp_crusher', 0],
  ['REVERB', 'reverb_level', 0], ['DELAY', 'delay_level', 0], ['DELAY_TM', 'delay_time', 0],
  ['PORTAMENTO', 'portamento', 0], ['LEGATO', 'legato', 3], ['MONO', 'voice_mode', 2],
  ['BEND_RANGE', 'bend_range', 2], ['MOD_ASGN', 'mod_assign', 2], ['TEMPO_SYNC', 'tempo_sync', 3],
];

const PRM_BY_KEY = new Map(PRM_MAP.map(([k, id, kind]) => [k, { id, kind }]));
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

export function buildDefaultSys1mState() {
  return Object.fromEntries(PARAMETERS_SPEC.parameters.map((p) => [p.id, p.default]));
}

export function parseSys1mPrmText(text) {
  if (typeof text !== 'string' || !text.trim()) return { ok: false, patchName: '', state: null };
  const state = buildDefaultSys1mState();
  let patchName = '';
  let parsedCount = 0;

  for (const rawLine of text.split(/\r?\n/)) {
    const lp = rawLine.indexOf('(');
    const rp = rawLine.lastIndexOf(')');
    if (lp <= 0 || rp <= lp) continue;
    const key = rawLine.slice(0, lp).trim();
    const valStr = rawLine.slice(lp + 1, rp).trim();
    if (key === 'PATCH_NAME') {
      patchName = valStr.slice(0, 31);
      continue;
    }
    const v = Number.parseInt(valStr, 10);
    if (!Number.isFinite(v)) continue;
    if (key === 'CTRL_OCT') {
      state.transpose_st = clamp((state.transpose_st ?? 0) + clamp(v, -4, 4) * 12, -24, 24);
      parsedCount += 1;
      continue;
    }
    const entry = PRM_BY_KEY.get(key);
    if (!entry) continue;
    const meta = PARAM_META.get(entry.id);
    if (!meta) continue;
    if (entry.kind === 0) {
      state[entry.id] = MidiTranslationEngine.evalNormalizedToDomain(meta, clamp(v / 255, 0, 1));
    } else if (entry.kind === 1) {
      const t = v === 128 ? 0.5 : v < 128 ? (0.5 * v) / 128 : 0.5 + (0.5 * (v - 128)) / 127;
      state[entry.id] = MidiTranslationEngine.evalNormalizedToDomain(meta, clamp(t, 0, 1));
    } else if (entry.kind === 2) {
      state[entry.id] = clamp(v, meta.domainMin, meta.domainMax);
    } else {
      state[entry.id] = v !== 0 ? 1 : 0;
    }
    parsedCount += 1;
  }

  return { ok: parsedCount >= 10, patchName, state: parsedCount >= 10 ? state : null };
}

export function serializeSys1mPrmState(state = {}, patchName = 'SYS1M Patch') {
  const lines = [];
  for (const [key, id, kind] of PRM_MAP) {
    const meta = PARAM_META.get(id);
    if (!meta) continue;
    const val = Number.isFinite(Number(state[id])) ? Number(state[id]) : meta.default;
    let outVal = 0;
    if (kind === 0) {
      outVal = Math.round(clamp(MidiTranslationEngine.evalDomainToNormalized(meta, val), 0, 1) * 255);
    } else if (kind === 1) {
      const t = clamp(MidiTranslationEngine.evalDomainToNormalized(meta, val), 0, 1);
      outVal = t <= 0.5 ? Math.round((t / 0.5) * 128) : Math.round(128 + ((t - 0.5) / 0.5) * 127);
    } else if (kind === 2) {
      outVal = Math.round(clamp(val, meta.domainMin, meta.domainMax));
    } else {
      outVal = val >= 0.5 ? 1 : 0;
    }
    lines.push(`${key}(${outVal})`);
  }
  const oct = Math.round(clamp((Number(state.transpose_st) || 0) / 12, -2, 2));
  lines.push(`CTRL_OCT(${oct})`);
  lines.push(`PATCH_NAME(${String(patchName || 'SYS1M Patch').slice(0, 31)})`);
  return `${lines.join('\n')}\n`;
}
