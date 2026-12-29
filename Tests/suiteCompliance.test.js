import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { runStandaloneSynthCertification } from '@abdsynths/shared/standalone-host/certification';
import manifest from '../synth.manifest.json';
import { createSys1mBridge } from '../WebUI/src/bridge/abdrsys1mBridge.js';
import { mountStandaloneSys1m } from '../WebUI/src/main.js';
import { SYS1M_BLOCK_ROWS, SYS1M_FX_PARAM_KEYS } from '../WebUI/src/panel/sys1mBlocks.js';
import { PARAMETERS_SPEC } from '../WebUI/src/contracts/registry.gen.js';

const ROOT = path.resolve(import.meta.dirname, '..');

runStandaloneSynthCertification({
  synthRoot: ROOT,
  manifest,
  createBridge: createSys1mBridge,
  mountApp: mountStandaloneSys1m,
  sampleParamKey: 'lpf_cutoff',
  sampleParamValue: 1234,
  expectedMinParams: 73,
  requireWasmBinary: true,
});

describe('ABDRSYS1M Domain Compliance', () => {
  it('covers 100% of 73 CDD v2.0 parameters in UnitKit blocks + FX Rack (0 orphans)', () => {
    const uiKeys = new Set(SYS1M_FX_PARAM_KEYS);
    for (const row of SYS1M_BLOCK_ROWS) {
      for (const sec of row.sections) {
        for (const p of [...(sec.basic || []), ...(sec.expanded || [])]) {
          uiKeys.add(p.key);
          if (p.bankKey) uiKeys.add(p.bankKey);
        }
      }
    }
    const specKeys = PARAMETERS_SPEC.parameters.map((p) => p.id);
    const missing = specKeys.filter((k) => !uiKeys.has(k));
    expect(missing).toEqual([]);
  });

  it('includes boot splash and 0 color literals in WebUI/src CSS', () => {
    expect(fs.readFileSync(path.join(ROOT, 'WebUI', 'index.html'), 'utf8')).toContain('abd-boot-splash');
    const css = fs.readFileSync(path.join(ROOT, 'WebUI', 'src', 'styles', 'abdrsys1m-standalone.css'), 'utf8');
    expect(css).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/);
  });
});
