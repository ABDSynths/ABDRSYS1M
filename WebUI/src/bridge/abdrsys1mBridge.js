import { createUniversalSynthBridge } from '@abdsynths/shared/standalone-host';
import { PARAMETERS_SPEC } from '../contracts/registry.gen.js';
import { parseSys1mPrmText, serializeSys1mPrmState } from './sys1mPrmCodec.js';
import { parseSys1mKoaBin } from './sys1mBinCodec.js';

const PRESET_NAMES = [
  'Init ACB Saw', 'SuperSaw Anthem', 'SH Sub Bass', 'Dual Chorus Pad',
  'Acid 303 Squelch', 'Hard Sync Screamer', 'Cross-Mod Lead', 'Ring Mod Bell',
  'Logic Op Pluck', 'Vowel Formant Choir', 'FM Keys', 'ACB Cowbell',
  'Noise Saw Hoover', 'Crusher Industrial', 'Mono Filter FM', 'Pre-VCF Feedback',
  'Post-VCA Overdrive', 'Audio-Rate VCA Chop', 'Chaos S&H Matrix', 'Unison Reese Bass',
  'Warm Analog Brass', 'Lush Plate Strings', 'Stereo Delay Pluck', 'Sub-2 Oct Dub',
];

export function createSys1mBridge() {
  const defaultState = Object.fromEntries(PARAMETERS_SPEC.parameters.map((p) => [p.id, p.default]));
  const paramIndexMap = Object.fromEntries(PARAMETERS_SPEC.parameters.map((p, i) => [p.id, i]));
  let activeBankPresets = [];

  return createUniversalSynthBridge({
    descriptor: {
      typeId: 'sys1m_synth',
      displayName: 'ABDRSYS1M',
      supportsDrumMode: false,
      supportsBankArchives: true,
    },
    defaultState,
    paramIndexMap,
    factoryPresets: PRESET_NAMES,
    wasmUrls: ['/wasm/abdrsys1m_dsp.wasm'],
    bankFetchUrls: ['/banks/Roland_System1m.abdbank'],
    customMethods: ({ baseBridge, rpc, wasm }) => ({
      importPrmText: async (text) => {
        const parsed = parseSys1mPrmText(text);
        if (!parsed.ok || !parsed.state) return { ok: false, error: 'Invalid .PRM patch' };
        await baseBridge.setStateJson(JSON.stringify({
          params: parsed.state,
          presetName: parsed.patchName || 'Imported PRM',
        }));
        return { ok: true, patchName: parsed.patchName, state: parsed.state };
      },
      importKoaBinBytes: async (bytes, fileName = '') => {
        const parsed = parseSys1mKoaBin(bytes, { bankName: fileName });
        if (!parsed.ok || parsed.presets.length === 0) return { ok: false, error: 'Invalid Roland .bin bank' };
        activeBankPresets = parsed.presets;
        const first = parsed.presets[0];
        await baseBridge.setStateJson(JSON.stringify({ params: first.params, presetName: first.name }));
        return { ok: true, bankName: parsed.bankName, count: parsed.presets.length, presets: parsed.presets };
      },
      exportPrmText: async () => {
        const st = baseBridge.getState();
        const params = st?.params && typeof st.params === 'object' ? st.params : (st || defaultState);
        const text = serializeSys1mPrmState(params, st?.presetName || 'SYS1M Patch');
        return { ok: true, text };
      },
      mountBankBytes: async (bytes) => {
        const buf = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || 0);
        if (buf.byteLength === 0) return false;
        if (wasm?.post) {
          wasm.post({ type: 'MOUNT_BANK', binary: buf });
          return true;
        }
        return rpc('mountBankMemory', { size: buf.byteLength }).catch(() => false);
      },
      setActiveBankPresets: (presets) => {
        activeBankPresets = Array.isArray(presets) ? presets : [];
      },
      getActiveBankPresets: () => activeBankPresets,
      applyBankPreset: async (preset) => {
        if (!preset?.params) return false;
        await baseBridge.setStateJson(JSON.stringify({ params: preset.params, presetName: preset.name || 'Preset' }));
        return true;
      },
    }),
  });
}
