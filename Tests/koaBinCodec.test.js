import { describe, expect, it } from 'vitest';
import { isSys1mKoaBin, parseSys1mKoaBin } from '../WebUI/src/bridge/sys1mBinCodec.js';
import { readSys1mBankArchive } from '../WebUI/src/bridge/sys1mBankReader.js';
import { createSys1mBridge } from '../WebUI/src/bridge/abdrsys1mBridge.js';

function makeKoaBin(slots) {
  const header = 'KoaBankFile00002PG-SYSTEM1';
  const recSize = 683;
  const buf = new Uint8Array(header.length + 64 * recSize);
  for (let i = 0; i < header.length; i += 1) buf[i] = header.charCodeAt(i);

  const writeNibbleByte = (rec, slot, val) => {
    rec[43 + 2 * slot] = (val >> 4) & 0x0f;
    rec[43 + 2 * slot + 1] = val & 0x0f;
  };

  for (let i = 0; i < 64; i += 1) {
    const rec = buf.subarray(header.length + i * recSize, header.length + (i + 1) * recSize);
    const cfg = slots[i];
    const title = (cfg?.name || '----------------').padEnd(16, ' ').slice(0, 16);
    for (let j = 0; j < 16; j += 1) rec[j] = title.charCodeAt(j);
    writeNibbleByte(rec, 19, 11); // OSC2_COARSE = 0 st
    writeNibbleByte(rec, 51, 1);  // BEND_RANGE = 2 st
    writeNibbleByte(rec, 60, 128);
    writeNibbleByte(rec, 61, 1);
    if (cfg?.overrides) {
      for (const [k, v] of Object.entries(cfg.overrides)) writeNibbleByte(rec, Number(k), v);
    }
  }
  return buf;
}

describe('Roland KoaBankFile00002 (.bin) codec', () => {
  it('detects valid KoaBankFile00002 header and skips empty slots', () => {
    expect(isSys1mKoaBin(new Uint8Array(16))).toBe(false);
    const bin = makeKoaBin({
      0: { name: 'BS Fifth Bass', overrides: { 7: 2, 19: 18, 51: 11, 62: 1, 63: 1 } },
      1: { name: 'LD Sync Lead', overrides: { 18: 1, 29: 255, 50: 1 } },
    });
    expect(isSys1mKoaBin(bin)).toBe(true);
    const parsed = parseSys1mKoaBin(bin);
    expect(parsed.ok).toBe(true);
    expect(parsed.presets).toHaveLength(2);
    expect(parsed.presets[0].category).toBe('Bass');
    expect(parsed.presets[0].params.osc1_wave).toBe(2);
    expect(parsed.presets[0].params.osc2_coarse).toBe(7);
    expect(parsed.presets[0].params.bend_range).toBe(12);
    expect(parsed.presets[0].params.osc1_variant).toBe(1);
    expect(parsed.presets[0].params.osc2_variant).toBe(1);
    expect(parsed.presets[1].category).toBe('Lead');
    expect(parsed.presets[1].params.osc2_sync).toBe(1);
    expect(parsed.presets[1].params.voice_mode).toBe(1);
  });

  it('readSys1mBankArchive and createSys1mBridge().importKoaBinBytes load .bin banks', async () => {
    const bin = makeKoaBin({
      0: { name: 'SQ Test Seq', overrides: { 0: 3, 29: 128 } },
      1: { name: 'PD Choir', overrides: { 30: 1 } },
    });
    const archived = readSys1mBankArchive(bin);
    expect(archived.ok).toBe(true);
    expect(archived.presets).toHaveLength(2);

    const bridge = createSys1mBridge();
    const res = await bridge.importKoaBinBytes(bin, '7 Preset.bin');
    expect(res.ok).toBe(true);
    expect(res.count).toBe(2);
    expect(bridge.getActiveBankPresets()).toHaveLength(2);
    expect(bridge.getState().presetName).toBe('SQ Test Seq');
  });
});
