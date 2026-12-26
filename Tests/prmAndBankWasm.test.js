import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { createSys1mBridge } from '../WebUI/src/bridge/abdrsys1mBridge.js';
import { readSys1mBankArchive } from '../WebUI/src/bridge/sys1mBankReader.js';
import { parseSys1mPrmText, serializeSys1mPrmState } from '../WebUI/src/bridge/sys1mPrmCodec.js';
import { EN_LOCALE } from '../WebUI/src/i18n/locales/en.js';
import { ES_LOCALE } from '../WebUI/src/i18n/locales/es.js';

const ROOT = path.resolve(import.meta.dirname, '..');

function collectLocaleKeys(obj, prefix = '') {
  const keys = [];
  for (const [k, v] of Object.entries(obj)) {
    const full = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...collectLocaleKeys(v, full));
    } else {
      keys.push(full);
    }
  }
  return keys.sort();
}

describe('ABDRSYS1M Isomorphic .PRM, .abdbank & i18n', () => {
  it('round-trips .PRM text in JS without Native host (WASM path)', async () => {
    const bridge = createSys1mBridge();
    const samplePrm = [
      'LFO_WAVE(2)',
      'LFO_RATE(128)',
      'OSC1_WAVE(3)',
      'OSC1_COLOR(200)',
      'MIX_OSC1(255)',
      'FLT_LPF(128)',
      'FLT_RESO(180)',
      'AMP_SUS(255)',
      'MONO(1)',
      'TEMPO_SYNC(1)',
      'PATCH_NAME(WASM PRM TEST)',
    ].join('\n');

    const imported = await bridge.importPrmText(samplePrm);
    expect(imported.ok).toBe(true);
    expect(imported.patchName).toBe('WASM PRM TEST');
    expect(imported.state.voice_mode).toBe(1);
    expect(imported.state.tempo_sync).toBe(1);
    expect(imported.state.lpf_cutoff).toBeGreaterThan(700);

    const exported = await bridge.exportPrmText();
    expect(exported.ok).toBe(true);
    expect(exported.text).toContain('LFO_WAVE(2)');
    expect(exported.text).toContain('MONO(1)');

    const reparsed = parseSys1mPrmText(serializeSys1mPrmState(imported.state, imported.patchName));
    expect(reparsed.ok).toBe(true);
    expect(reparsed.state.osc1_wave).toBe(3);
  });

  it('parses Tests/fixtures/Roland_System1m.abdbank v2 into 24 presets and rejects garbage', () => {
    const bankBytes = fs.readFileSync(path.join(ROOT, 'Tests', 'fixtures', 'Roland_System1m.abdbank'));
    const parsed = readSys1mBankArchive(new Uint8Array(bankBytes));
    expect(parsed.ok).toBe(true);
    expect(parsed.presets).toHaveLength(24);
    expect(parsed.presets[0].name).toBe('Init ACB Saw');
    expect(parsed.presets[0].params.lpf_cutoff).toBeGreaterThan(1000);

    const invalid = readSys1mBankArchive(new Uint8Array([0, 1, 2, 3, 4, 5]));
    expect(invalid.ok).toBe(false);
  });

  it('enforces 100% key parity between EN and ES locales', () => {
    expect(collectLocaleKeys(EN_LOCALE)).toEqual(collectLocaleKeys(ES_LOCALE));
  });
});
